"""Đánh giá bốn mô hình trên chính file người dùng vừa nạp, chỉ khi file có nhãn chủ đề thật.

Không có nhãn thật thì không tính được Precision, Recall hay F1, nên file chưa có nhãn KHÔNG đi qua module này
(trang So sánh mô hình chỉ báo là chưa có nhãn nên không tính được). Mô hình đã huấn luyện sẵn và không huấn luyện lại
trên file nạp vào, nên không cần "tách train/test" từ file: mọi review có nhãn mà mô hình CHƯA từng học đều dùng làm tập
test được, và dùng nhiều dòng hơn thì kết quả đáng tin hơn. Việc phải làm là loại các review mô hình đã học
(tập train và val của nhóm) để điểm không cao giả.

Quy tắc chọn tập test, theo thứ tự:
1. cần đủ 5 cột nhãn 0/1 (giao_hang, chat_luong, gia_ca, dong_goi, cskh; chấp nhận tên có dấu hay không dấu);
2. bỏ dòng có nhãn không đọc được và dòng không có chủ đề nào (ví dụ review chỉ mang nhãn "Khác"; nhóm cũng bỏ các dòng này);
3. nếu file có cột split gồm train/val/test thì chỉ giữ dòng test;
4. nếu bộ dự đoán biết dữ liệu huấn luyện của nhóm thì bỏ review trùng nội dung đã làm sạch với train hoặc val;
5. quá nhiều dòng thì lấy ngẫu nhiên MAX_EVAL_ROWS dòng (seed cố định) để thời gian chạy PhoBERT không quá dài.
Chỉ số tính bằng công thức giống src/evaluate.py (sklearn, zero_division=0); test đối chiếu từng chỉ số.
"""
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.constants import LABELS
from app.prediction import _ALIASES, _key

MAX_EVAL_ROWS = 1000
MIN_EVAL_ROWS = 30
SMALL_SAMPLE = 200            # dưới mức này kết quả rất dễ do ngẫu nhiên
MIN_TOPIC_SUPPORT = 30        # chủ đề có ít review dương hơn mức này thì F1 của chủ đề không đáng tin
SEED = 42
_SPLIT_VALUES = {"train", "val", "valid", "validation", "dev", "test"}
_TRUE = {"1", "1.0", "true", "yes", "có", "co"}
_FALSE = {"0", "0.0", "false", "no", "không", "khong"}


def truth_columns(columns):
    """{nhãn: tên cột} nếu có đủ 5 cột nhãn, ngược lại None. Cột prob_*/pred_* của chính app không bị nhận nhầm."""
    found = {}
    for col in columns:
        label = _ALIASES.get(_key(col))
        if label is not None and label not in found:
            found[label] = col
    return found if set(found) == set(LABELS) else None


def parse_flag(value):
    """0, 1 hoặc None nếu không đọc được."""
    if isinstance(value, (bool, np.bool_)):
        return int(value)
    text = str(value).strip().casefold()
    if text in _TRUE:
        return 1
    if text in _FALSE:
        return 0
    return None


@dataclass
class EvalSet:
    ok: bool
    reason: str = ""
    df: pd.DataFrame = None
    Y: np.ndarray = None
    info: dict = field(default_factory=dict)


def _split_column(df):
    for col in df.columns:
        if _key(col) == "split":
            values = {str(v).strip().casefold() for v in df[col] if str(v).strip()}
            if values and values <= _SPLIT_VALUES:
                return col
    return None


def build_eval_set(df, seen_clean=None, clean_fn=None, max_rows=MAX_EVAL_ROWS, seed=SEED):
    """Chọn các dòng của file dùng làm tập test. Trả về None nếu file không có đủ 5 cột nhãn."""
    cols = truth_columns(df.columns)
    if cols is None:
        return None
    work = df.reset_index(drop=True).copy()
    info = {"n_file": len(work), "n_invalid": 0, "n_no_topic": 0, "n_not_test": 0, "n_seen": 0, "n_sampled_out": 0,
            "split_column": False, "leak_checked": False}
    flags = pd.DataFrame({k: work[c].map(parse_flag) for k, c in cols.items()})
    bad = flags.isna().any(axis=1)
    info["n_invalid"] = int(bad.sum())
    keep = ~bad
    zero = keep & (flags.fillna(0).sum(axis=1) == 0)
    info["n_no_topic"] = int(zero.sum())
    keep &= ~zero
    split_col = _split_column(work)
    if split_col is not None:
        info["split_column"] = True
        is_test = work[split_col].astype(str).str.strip().str.casefold().eq("test")
        info["n_not_test"] = int((keep & ~is_test).sum())
        keep &= is_test
    if seen_clean is not None and clean_fn is not None and keep.any():
        idx = work.index[keep]
        cleaned = clean_fn(work.loc[idx, "text"].tolist())
        seen = pd.Series([c in seen_clean for c in cleaned], index=idx)
        info["n_seen"] = int(seen.sum())
        info["leak_checked"] = True
        keep.loc[idx[seen.values]] = False
    chosen = work.index[keep].to_numpy()
    if len(chosen) > max_rows:
        info["n_sampled_out"] = int(len(chosen) - max_rows)
        chosen = np.sort(np.random.default_rng(seed).choice(chosen, size=max_rows, replace=False))
    info["n_used"] = int(len(chosen))
    if len(chosen) < MIN_EVAL_ROWS:
        why = (f"Chỉ có {len(chosen)} review dùng được làm tập test (cần ít nhất {MIN_EVAL_ROWS}) sau khi bỏ dòng thiếu nhãn, "
               "dòng không có chủ đề"
               + (", dòng không thuộc tập test" if info["split_column"] else "")
               + (" và review mô hình đã học khi huấn luyện" if info["leak_checked"] else "") + ".")
        return EvalSet(False, why, None, None, info)
    part = work.loc[chosen].reset_index(drop=True)
    Y = flags.loc[chosen, list(LABELS)].to_numpy(dtype=int)
    return EvalSet(True, "", part, Y, info)


# ------------------------------------------------------------------ chỉ số
def _f1_from_counts(tp, fp, fn):
    denom = 2 * tp + fp + fn
    return np.where(denom > 0, 2 * tp / np.maximum(denom, 1), 0.0)


def compute_metrics(Y, P):
    """Giống src/evaluate.compute_metrics: Macro/Micro F1, Macro P/R, Hamming loss, Subset accuracy, F1 từng chủ đề."""
    Y, P = np.asarray(Y, dtype=int), np.asarray(P, dtype=int)
    tp, fp, fn = (Y & P).sum(0), ((1 - Y) & P).sum(0), (Y & (1 - P)).sum(0)
    f1 = _f1_from_counts(tp, fp, fn)
    prec = np.where(tp + fp > 0, tp / np.maximum(tp + fp, 1), 0.0)
    rec = np.where(tp + fn > 0, tp / np.maximum(tp + fn, 1), 0.0)
    out = {"macro_f1": float(f1.mean()), "micro_f1": float(_f1_from_counts(tp.sum(), fp.sum(), fn.sum())),
           "macro_precision": float(prec.mean()), "macro_recall": float(rec.mean()),
           "hamming_loss": float((Y != P).mean()), "subset_accuracy": float((Y == P).all(axis=1).mean())}
    for j, lab in enumerate(LABELS):
        out[f"f1_{lab}"] = float(f1[j])
    return out


def run_models(service, texts, Y, models, threshold, batch_size=64, progress=None):
    """Chạy các mô hình trên các văn bản; mỗi mô hình dùng đúng quy tắc 6.4 của app. Trả về {mô hình: ma trận dự đoán 0/1}."""
    keys = list(models)
    preds = {k: [] for k in keys}
    for start in range(0, len(texts), batch_size):
        chunk = texts[start:start + batch_size]
        got = service.predict_models(chunk, keys, threshold)
        for k in keys:
            preds[k].extend([[int(lab in r["labels"]) for lab in LABELS] for r in got[k]])
        if progress:
            progress(min(start + len(chunk), len(texts)), len(texts))
    return {k: np.array(v, dtype=int).reshape(len(texts), len(LABELS)) for k, v in preds.items()}


def compare_models(service, eval_set, models, threshold, batch_size=64, progress=None):
    """Chạy mọi mô hình trên tập test của file và tính chỉ số của từng mô hình bằng công thức của nhóm.

    Không xếp hạng, không khuyến nghị, không đánh dấu mô hình mặc định: người dùng tự đọc bảng và tự chọn mô hình ở trang Nhập dữ liệu."""
    models = list(models)
    texts = eval_set.df["text"].tolist()
    preds = run_models(service, texts, eval_set.Y, models, threshold, batch_size, progress)
    scores = {k: compute_metrics(eval_set.Y, preds[k]) for k in models}
    return {"n": int(len(texts)), "threshold": float(threshold), "models": models, "scores": scores,
            "support": {lab: int(eval_set.Y[:, j].sum()) for j, lab in enumerate(LABELS)},
            "info": dict(eval_set.info)}
