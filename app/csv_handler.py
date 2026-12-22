"""CSV ingestion, auditable deduplication, batched inference and export."""
from dataclasses import dataclass
from pathlib import Path
import tempfile
import unicodedata
import pandas as pd
from app.constants import LABELS, MAX_TEXT_CHARS, UNKNOWN, BATCH_SIZE
from app.importer import RawTable, detect_mapping, normalize_frame, read_table, source_from_name
from app.review_flags import add_columns

def _norm(text):
    return unicodedata.normalize("NFC", str(text)).strip()


@dataclass
class ImportStats:
    total: int
    empty: int
    duplicate: int
    kept: int
    dedupe_note: str
    notes: tuple = ()          # các điều chỉnh khi chuẩn hóa (điền sàn, bỏ số sao không đọc được...)


@dataclass
class ImportResult:
    df: pd.DataFrame
    stats: ImportStats
    table: RawTable
    mapping: dict              # trường -> cột trong file đã dùng
    how: dict                  # trường -> "name" | "content" | "manual"
    report: dict


def _dedupe(df):
    """Loại trùng có thể kiểm chứng: ID + sàn; nếu thiếu ID thì sàn + sản phẩm + nội dung khi đủ metadata."""
    seen_ids, seen_content, keep = set(), set(), []
    for _, row in df.iterrows():
        rid = _norm(row.get("review_id", ""))
        product = _norm(row.get("product", ""))
        if rid:
            key = (row["source"], rid)
            duplicate = key in seen_ids
            seen_ids.add(key)
        elif row["source"] != UNKNOWN and product:
            key = (row["source"], product.casefold(), row["text"])
            duplicate = key in seen_content
            seen_content.add(key)
        else:
            duplicate = False
        keep.append(not duplicate)
    return keep


def prepare_import(file, mapping=None, default_source="", infer_source=False):
    """Đọc file, ghép cột (tự nhận; `mapping` chỉ dùng khi gọi từ code), chuẩn hóa giá trị, loại dòng rỗng và dòng trùng.

    Dòng chưa có nguồn được điền bằng `default_source`; nếu không có và `infer_source` bật thì đoán sàn từ tên file."""
    table = read_table(file)
    source_origin = "theo sàn đã chọn"
    if infer_source and not default_source:
        default_source = source_from_name(Path(str(getattr(file, "name", file))).name)
        source_origin = "theo tên file"
    detection = detect_mapping(table)
    if mapping is None:
        used, how = dict(detection.mapping), dict(detection.how)
    else:
        used = {k: v for k, v in mapping.items() if v}
        how = {k: ("name" if detection.mapping.get(k) == v and detection.how.get(k) == "name" else
                   "content" if detection.mapping.get(k) == v else "manual") for k, v in used.items()}
    df, report = normalize_frame(table, used, default_source)
    total = len(df)
    empty = int(df["text"].eq("").sum())
    df = df.loc[df["text"].ne("")].copy()
    if df["text"].str.len().gt(MAX_TEXT_CHARS).any():
        raise ValueError(f"Một hoặc nhiều review dài quá {MAX_TEXT_CHARS:,} ký tự.")
    if df.empty:
        raise ValueError("Không có review hợp lệ sau khi bỏ dòng trống.")
    keep = _dedupe(df)
    duplicate = keep.count(False)
    df = df.loc[keep].reset_index(drop=True)
    notes = list(report["notes"])
    if how.get("text") == "content":
        notes.append(f'Cột nội dung review ("{used["text"]}") được đoán theo nội dung, không theo tên cột. Hãy kiểm tra.')
    if report["source_filled"]:
        notes.append(f'{report["source_filled"]:,}'.replace(",", ".") + f' dòng không có nguồn, đã điền "{default_source}" {source_origin}.')
    if report["rating_bad"]:
        notes.append(f'{report["rating_bad"]:,}'.replace(",", ".") + " dòng có số sao không đọc được (cần số từ 0 đến 5), phần số sao của các dòng này để trống.")
    stats = ImportStats(total, empty, duplicate, len(df),
                        "ID + sàn; nếu thiếu ID: sàn + sản phẩm + nội dung khi đủ metadata.", tuple(notes))
    return ImportResult(df, stats, table, used, how, report)


def load_csv(file, mapping=None, default_source=""):
    """Tương thích bản cũ: trả (khung dữ liệu, thống kê). Nhận .csv, .xlsx, .json, .jsonl."""
    result = prepare_import(file, mapping, default_source)
    return result.df, result.stats


def record_imports(history, df, when):
    """Cập nhật 'lần nhập gần nhất' của từng sàn có trong khung dữ liệu vừa nhập (chỉ 4 sàn có ô chọn). Không sửa `history` cũ."""
    from app.constants import SOURCES
    new = dict(history or {})
    counts = df["source"].value_counts()
    for name in SOURCES.values():
        if name in counts.index:
            new[name] = {"n": int(counts[name]), "when": when}
    return new


def predict_frame(df, service, model, threshold, batch_size=BATCH_SIZE, progress=None):
    if batch_size < 1:
        raise ValueError("batch_size phải lớn hơn 0.")
    selected = service.resolve(model)
    all_results = []
    for start in range(0, len(df), batch_size):
        texts = df["text"].iloc[start:start + batch_size].tolist()
        all_results.extend(service.predict(texts, selected, threshold))
        if progress:
            progress(min(start + len(texts), len(df)), len(df))
    out = df.copy()
    for label in LABELS:
        out["prob_" + label] = [round(r["probs"][label], 6) for r in all_results]
        out["pred_" + label] = [int(label in r["labels"]) for r in all_results]
    out["chu_de_du_doan"] = [" | ".join(LABELS[k] for k in r["labels"]) for r in all_results]
    out["fallback"] = [int(r["fallback"]) for r in all_results]
    out["model_used"] = selected
    out["threshold"] = float(threshold)
    out["prediction_mode"] = "mock" if service.is_mock else "research"
    # bo_phan_lien_quan, can_xem_lai, ly_do_xem_lai: gợi ý cho người xem, không đổi nhãn đã chọn
    return add_columns(out)

def export_csv(df, directory=None, filename="locknlock_ket_qua.csv"):
    """Ghi CSV UTF-8 BOM. Có directory thì ghi đè file cùng tên ở đó (dùng cho bản xuất danh sách đang lọc)."""
    out = df.copy()
    # Mitigate spreadsheet formula execution when opening user-provided strings.
    for col in out.select_dtypes(include=["object", "string"]).columns:
        out[col] = out[col].map(lambda x: "'" + x if isinstance(x, str) and
                              x.lstrip().startswith(("=", "+", "-", "@")) else x)
    directory = Path(directory) if directory else Path(tempfile.mkdtemp(prefix="locknlock_"))
    path = directory / filename
    out.to_csv(path, index=False, encoding="utf-8-sig")
    return str(path)

