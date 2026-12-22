"""Chuẩn hóa dữ liệu nhập: đọc nhiều định dạng file, nhận cột theo tên đồng nghĩa, ghép tay và chuẩn hóa giá trị.

Không dùng AI và không gửi dữ liệu ra ngoài: mọi bước đều là quy tắc xác định (bảng tên đồng nghĩa, so khớp không dấu,
đoán theo nội dung cho cột review) để kết quả lặp lại được và kiểm thử được.

Bốn bước:
1. read_table: đọc .csv, .xlsx, .json, .jsonl (kể cả file xuất từ Label Studio, review nằm trong "data") thành bảng chuỗi.
2. detect_mapping: ghép cột của file với 6 trường của app (text, category, source, product, rating, review_id).
3. normalize_frame: đổi tên cột theo trường, chuẩn hóa số sao / tên sàn / nhóm sản phẩm, điền sàn khi thiếu.
4. Người dùng sửa phép ghép ở giao diện nếu nhận sai; các bước 2-3 chạy lại với phép ghép mới.
"""
from __future__ import annotations

import csv
import json
import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import pandas as pd

from app.constants import CATEGORIES, MAX_FILE_BYTES, MAX_ROWS, SOURCES, UNKNOWN

SUPPORTED = (".csv", ".xlsx", ".json", ".jsonl")
SUPPORTED_TEXT = "CSV, XLSX, JSON hoặc JSONL"

FIELDS = ("text", "category", "source", "product", "rating", "review_id")
FIELD_LABELS = {"text": "Nội dung review", "category": "Nhóm sản phẩm", "source": "Nguồn (sàn)",
                "product": "Tên sản phẩm", "rating": "Số sao", "review_id": "Mã review"}
REQUIRED = ("text",)

# Tên cột được nhận cho từng trường (đã bỏ dấu, chữ thường, ký tự lạ thành "_"). Thứ tự = ưu tiên.
ALIASES = {
    "text": ("text", "review_text", "review_content", "reviewcontent", "review_body", "review", "content", "comment",
             "comments", "body", "feedback", "noi_dung", "noi_dung_danh_gia", "noi_dung_review", "binh_luan",
             "nhan_xet", "danh_gia", "y_kien"),
    "category": ("category", "product_category", "category_name", "nhom_san_pham", "nhom_hang", "danh_muc",
                 "nganh_hang", "loai_san_pham", "phan_loai"),
    "source": ("source", "platform", "marketplace", "channel", "source_platform", "nguon", "nguon_du_lieu",
               "san", "san_tmdt", "nen_tang", "kenh"),
    "product": ("product", "product_name", "item_name", "item_title", "product_title", "sku_name", "ten_san_pham",
                "san_pham", "ten_hang"),
    "rating": ("rating", "rating_star", "star", "stars", "star_rating", "product_rating", "so_sao", "sao", "diem",
               "diem_danh_gia", "score"),
    "review_id": ("review_id", "id", "rating_id", "comment_id", "cmtid", "review_no", "feedback_id", "ma_danh_gia",
                  "ma_review", "ma"),
}
GUESS_MIN_LEN = 25          # cột chữ dài trung bình từ ngưỡng này mới được đoán là nội dung review
WRAPPER_KEYS = ("data", "reviews", "items", "results", "records", "rows")


@dataclass
class RawTable:
    df: pd.DataFrame
    columns: list
    kind: str
    notes: list = field(default_factory=list)


@dataclass
class Detection:
    mapping: dict                      # trường -> tên cột trong file
    how: dict                          # trường -> "name" (khớp tên cột) | "content" (đoán theo nội dung)


# ------------------------------------------------------------------ tên cột
def normalize_name(value) -> str:
    """'Mã đánh giá', 'ma_danh_gia', 'MaDanhGia' đều về 'ma_danh_gia'."""
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", str(value).strip())
    text = text.lower().translate(str.maketrans({"đ": "d"}))
    text = "".join(ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", "_", text).strip("_")


def _fold(value) -> str:
    return normalize_name(value).replace("_", "")


def _nfc(value) -> str:
    return unicodedata.normalize("NFC", str(value)).strip()


# ------------------------------------------------------------------ đọc file
def _cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        if value != value:                                  # NaN
            return ""
        return str(int(value)) if value.is_integer() else str(value)
    if isinstance(value, (list, tuple)):
        return " | ".join(_cell(v) for v in value if v is not None)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    if hasattr(value, "isoformat"):
        return value.isoformat(sep=" ") if hasattr(value, "hour") else value.isoformat()
    return str(value)


def _flatten(value, prefix="", depth=0, out=None):
    out = {} if out is None else out
    for key, item in value.items():
        name = f"{prefix}{key}"
        if isinstance(item, dict) and depth < 2:
            _flatten(item, name + ".", depth + 1, out)
        else:
            out[name] = _cell(item)
    return out


def _frame_from_records(records, notes):
    if not records:
        raise ValueError("File không có review.")
    if not all(isinstance(r, dict) for r in records):
        raise ValueError("Mỗi review trong file JSON phải là một đối tượng có các trường (tên: giá trị).")
    wrapped = sum(isinstance(r.get("data"), dict) for r in records)
    if wrapped >= 0.8 * len(records):
        records = [r["data"] if isinstance(r.get("data"), dict) else r for r in records]
        notes.append('File xuất từ Label Studio: đã lấy phần "data" của mỗi dòng.')
    rows = [_flatten(r) for r in records]
    columns = list(dict.fromkeys(k for row in rows for k in row))
    return pd.DataFrame([[row.get(c, "") for c in columns] for row in rows], columns=columns, dtype=str)


def _read_json(path, jsonl, notes):
    try:
        if jsonl:
            records = []
            with open(path, encoding="utf-8-sig") as handle:
                for number, line in enumerate(handle, 1):
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        records.append(json.loads(line))
                    except json.JSONDecodeError as exc:
                        raise ValueError(f"Dòng {number} của file JSONL không phải JSON hợp lệ: {exc.msg}.") from exc
                    if len(records) > MAX_ROWS:
                        break
        else:
            with open(path, encoding="utf-8-sig") as handle:
                data = json.load(handle)
            records = data
            if isinstance(data, dict):
                key = next((k for k in WRAPPER_KEYS if isinstance(data.get(k), list)), None)
                if key is None:
                    raise ValueError("File JSON phải là danh sách review, hoặc đối tượng có khóa "
                                     + "/".join(WRAPPER_KEYS[:4]) + " chứa danh sách.")
                records = data[key]
                notes.append(f'Đã lấy danh sách review ở khóa "{key}".')
    except UnicodeDecodeError as exc:
        raise ValueError("Vui lòng lưu file JSON bằng UTF-8.") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"File JSON không hợp lệ: {exc.msg} (dòng {exc.lineno}).") from exc
    if not isinstance(records, list):
        raise ValueError("File JSON phải là danh sách review.")
    return _frame_from_records(records, notes)


def _read_xlsx(path, notes):
    try:
        from openpyxl import load_workbook
    except ImportError as exc:                              # pragma: no cover - phụ thuộc môi trường
        raise ValueError("Đọc file XLSX cần thư viện openpyxl (pip install openpyxl). Hoặc lưu file thành CSV UTF-8.") from exc
    try:
        book = load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:
        raise ValueError("Không mở được file XLSX (file hỏng hoặc có mật khẩu).") from exc
    try:
        for sheet in book.worksheets:
            rows = []
            for row in sheet.iter_rows(values_only=True):
                if any(v is not None and str(v).strip() for v in row):
                    rows.append(row)
                if len(rows) > MAX_ROWS + 1:
                    break
            if len(rows) >= 2:
                head = [_nfc(_cell(v)) or f"cot_{i + 1}" for i, v in enumerate(rows[0])]
                body = [[_cell(v) for v in row] + [""] * (len(head) - len(row)) for row in rows[1:]]
                body = [row[:len(head)] for row in body]
                others = len(book.worksheets) - 1
                notes.append(f'Đọc sheet "{sheet.title}"' + (f"; bỏ qua {others} sheet còn lại." if others else "."))
                return pd.DataFrame(body, columns=head, dtype=str)
    finally:
        book.close()
    raise ValueError("File XLSX không có sheet nào chứa tiêu đề cột và dữ liệu.")


def _read_csv(path, notes):
    raw = Path(path).read_bytes()[:65536]
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise ValueError("Vui lòng lưu CSV bằng UTF-8 hoặc UTF-8 BOM.")
    try:
        sample = raw.decode("utf-8-sig", errors="strict")
    except UnicodeDecodeError:
        try:
            sample = raw[:-4].decode("utf-8-sig", errors="strict")      # có thể bị cắt giữa một ký tự
        except UnicodeDecodeError as exc:
            raise ValueError("Vui lòng lưu CSV bằng UTF-8 hoặc UTF-8 BOM.") from exc
    sep = ","
    try:
        sep = csv.Sniffer().sniff(sample.split("\n", 5)[0] + "\n" + "\n".join(sample.split("\n")[1:6]), delimiters=",;\t|").delimiter
    except csv.Error:
        pass
    if sep != ",":
        notes.append("Dấu phân cách cột: " + {";": "chấm phẩy (;)", "\t": "Tab", "|": "gạch đứng (|)"}.get(sep, sep) + ".")
    try:
        return pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=False, sep=sep, nrows=MAX_ROWS + 1)
    except UnicodeDecodeError as exc:
        raise ValueError("Vui lòng lưu CSV bằng UTF-8 hoặc UTF-8 BOM.") from exc
    except pd.errors.EmptyDataError as exc:
        raise ValueError("File CSV không có dữ liệu.") from exc
    except pd.errors.ParserError as exc:
        raise ValueError("CSV sai cấu trúc. Hãy kiểm tra dấu phân cách và dấu nháy.") from exc


def read_table(file) -> RawTable:
    path = Path(getattr(file, "name", file)) if not isinstance(file, (str, Path)) else Path(file)
    return _read_table_cached(str(path), path.stat().st_mtime_ns if path.exists() else 0,
                              path.stat().st_size if path.exists() else 0)


@lru_cache(maxsize=4)
def _read_table_cached(path_text, _mtime, _size) -> RawTable:
    path = Path(path_text)
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED:
        raise ValueError(f"Chỉ hỗ trợ file {SUPPORTED_TEXT}.")
    if not path.is_file():
        raise ValueError("Không tìm thấy file. Hãy chọn lại file.")
    if path.stat().st_size > MAX_FILE_BYTES:
        raise ValueError("File vượt giới hạn 25 MB.")
    notes: list = []
    if suffix == ".csv":
        df = _read_csv(path, notes)
    elif suffix == ".xlsx":
        df = _read_xlsx(path, notes)
    else:
        df = _read_json(path, suffix == ".jsonl", notes)
    df.columns = [_nfc(c) or f"cot_{i + 1}" for i, c in enumerate(df.columns)]
    lowered = [c.lower() for c in df.columns]
    if len(set(lowered)) != len(lowered):
        raise ValueError("Tên cột trong file bị trùng.")
    if not len(df):
        raise ValueError("File không có review.")
    if len(df) > MAX_ROWS:
        raise ValueError(f"Mỗi file tối đa {MAX_ROWS:,} dòng dữ liệu.")
    df = df.astype(str)
    return RawTable(df=df, columns=list(df.columns), kind=suffix[1:].upper(), notes=notes)


# ------------------------------------------------------------------ nhận cột
def detect_mapping(table: RawTable) -> Detection:
    by_name: dict = {}
    for column in table.columns:
        by_name.setdefault(normalize_name(column), column)
    mapping: dict = {}
    how: dict = {}
    used: set = set()
    for name in FIELDS:
        for alias in ALIASES[name]:
            column = by_name.get(alias)
            if column is not None and column not in used:
                mapping[name] = column
                how[name] = "name"
                used.add(column)
                break
    if "text" not in mapping:                              # file lạ: đoán cột chữ dài nhất làm nội dung review
        best, best_len = None, 0.0
        for column in table.columns:
            if column in used:
                continue
            values = table.df[column].map(lambda v: str(v).strip())
            filled = values[values.ne("")]
            if len(filled) < max(1, 0.5 * len(values)):
                continue
            mean = float(filled.str.len().mean())
            if mean >= GUESS_MIN_LEN and mean > best_len:
                best, best_len = column, mean
        if best is not None:
            mapping["text"] = best
            how["text"] = "content"
    return Detection(mapping, how)


# ------------------------------------------------------------------ chuẩn hóa giá trị
_RATING_RE = re.compile(r"(?P<n>\d+(?:[.,]\d+)?)\s*(?:/\s*5)?\s*(?:sao|stars?|\*)?")


def parse_rating(value):
    """'5', '4,5', '5 sao', '4/5', '★★★★☆' -> số từ 0 đến 5; không đọc được hoặc ngoài khoảng thì None."""
    text = str(value).strip().lower()
    if not text:
        return None
    if re.fullmatch(r"[★☆⭐\s]+", text):
        stars = text.count("★") + text.count("⭐")
        return float(stars) if 0 < stars <= 5 else None
    match = _RATING_RE.fullmatch(text)
    if not match:
        return None
    number = float(match.group("n").replace(",", "."))
    return number if 0 <= number <= 5 else None


def _rating_text(number):
    return str(int(number)) if float(number).is_integer() else str(number)


_SOURCE_KEYS = dict(SOURCES)


def normalize_source(value) -> str:
    """'shopee_vn', 'Shopee.vn', 'SHOPEE' -> 'Shopee'; tên sàn khác giữ nguyên dạng chữ thường (như bản trước)."""
    text = _nfc(value)
    folded = _fold(text)
    for key, label in _SOURCE_KEYS.items():
        if key in folded:
            return label
    return text.casefold()


def source_from_name(file_name) -> str:
    """Đoán sàn từ tên file khi file không có cột nguồn: 'lazada_800.json' -> 'Lazada'.
    Chỉ trả kết quả khi tên file nhắc đúng một sàn; nhắc nhiều sàn hoặc không nhắc sàn nào thì trả chuỗi rỗng."""
    folded = _fold(Path(str(file_name or "")).stem)
    found = {label for key, label in _SOURCE_KEYS.items() if key in folded}
    return found.pop() if len(found) == 1 else ""


_CATEGORY_FOLD = {_fold(c): c for c in CATEGORIES}


def normalize_category(value) -> str:
    text = _nfc(value)
    return _CATEGORY_FOLD.get(_fold(text), text)


# ------------------------------------------------------------------ dựng khung dữ liệu chuẩn
def normalize_frame(table: RawTable, mapping: dict, default_source: str = ""):
    """Trả (khung dữ liệu có đủ cột text, category, source; cột product/rating/review_id nếu đã ghép) và báo cáo."""
    text_col = mapping.get("text")
    if not text_col or text_col not in table.df:
        shown = ", ".join(str(c) for c in list(table.columns)[:12]) + ("..." if len(table.columns) > 12 else "")
        raise ValueError(f"Không tìm thấy cột nội dung review (cột text). Các cột trong file: {shown}. "
                         "Hãy đổi tên cột chứa nội dung review thành text (hoặc review, content, comment) rồi tải lại file.")
    chosen = {k: v for k, v in mapping.items() if v and v in table.df and k in FIELDS}
    if len(set(chosen.values())) != len(chosen):
        raise ValueError("Mỗi cột trong file chỉ ghép được với một trường. Hãy kiểm tra lại phép ghép cột.")
    df = table.df.copy()
    rename = {col: name for name, col in chosen.items()}
    # cột gốc chưa ghép nhưng trùng tên trường của app: giữ lại với hậu tố _goc để không đè lên dữ liệu đã ghép
    taken = set(rename.values())
    for col in list(df.columns):
        if col not in rename and col in taken:
            rename[col] = f"{col}_goc"
    df = df.rename(columns=rename)
    report = {"notes": list(table.notes), "rating_bad": 0, "source_filled": 0, "category_blank": 0,
              "missing": [n for n in FIELDS if n not in chosen]}

    df["text"] = df["text"].map(_nfc)
    for name in ("category", "source"):
        if name not in df:
            df[name] = ""
        df[name] = df[name].map(_nfc)
    df["category"] = df["category"].map(normalize_category)
    report["category_blank"] = int(df["category"].eq("").sum())
    df["category"] = df["category"].map(lambda x: x or UNKNOWN)

    blank = df["source"].eq("")
    df["source"] = df["source"].map(lambda x: normalize_source(x) if x else "")
    fill = _nfc(default_source)
    if fill:
        df.loc[blank, "source"] = fill
        report["source_filled"] = int(blank.sum())
    df["source"] = df["source"].map(lambda x: x or UNKNOWN)

    if "rating" in df:
        parsed = df["rating"].map(parse_rating)
        report["rating_bad"] = int((parsed.isna() & df["rating"].map(lambda v: str(v).strip() != "")).sum())
        df["rating"] = parsed.map(lambda n: "" if n is None or n != n else _rating_text(n))
    for name in ("product", "review_id"):
        if name in df:
            df[name] = df[name].map(_nfc)
    return df, report
