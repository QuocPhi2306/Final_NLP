"""Multi-label prevalence, not sentiment or an error rate."""
import pandas as pd
from app.constants import LABELS, MIN_GROUP_N, DEPARTMENTS
from app.review_flags import REASON_ORDER, department_masks, reason_flags


def prevalence(df):
    return {k: float(df["pred_" + k].mean() * 100) for k in LABELS}


def mentions(df):
    """Số lượt nhắc từng chủ đề (một review nhắc nhiều chủ đề được đếm nhiều lần)."""
    return {k: int(df["pred_" + k].sum()) for k in LABELS}


def group_prevalence(df, field):
    records = []
    for name, group in df.groupby(field, dropna=False, sort=False):
        records.append({"name": str(name), "n": len(group),
                        "values": prevalence(group), "small": len(group) < MIN_GROUP_N})
    return sorted(records, key=lambda row: (-row["n"], row["name"]))


def topic_counts(df):
    """Số chủ đề được chọn cho mỗi review."""
    return df[[f"pred_{k}" for k in LABELS]].sum(axis=1)


def structure(df):
    """Số review nhắc 1, 2 hoặc từ 3 chủ đề (quy tắc 6.4 bảo đảm mỗi review có ít nhất 1)."""
    n = len(df)
    k = topic_counts(df)
    parts = (("1", int((k <= 1).sum())), ("2", int((k == 2).sum())), ("3+", int((k >= 3).sum())))
    return {"n": n, "mean": float(k.mean()) if n else 0.0,
            "parts": [{"key": key, "n": count, "pct": count / n * 100 if n else 0.0}
                      for key, count in parts]}


def rating_by_topic(df, min_coverage=0.5):
    """Số sao trung bình của các review nhắc tới từng chủ đề; None nếu cột rating thiếu hoặc không dùng được."""
    if "rating" not in df or not len(df):
        return None
    stars = pd.to_numeric(df["rating"], errors="coerce")
    stars = stars.where(stars.between(1, 5))
    valid = stars.notna()
    if not valid.any() or valid.mean() < min_coverage:
        return None
    topics = {}
    for k in LABELS:
        mask = valid & df["pred_" + k].astype(bool)
        topics[k] = {"mean": float(stars[mask].mean()) if mask.any() else None, "n": int(mask.sum())}
    return {"overall": float(stars[valid].mean()), "n": int(valid.sum()), "topics": topics}


def departments(df, mapping=DEPARTMENTS):
    """Khối lượng theo bộ phận: review có ít nhất một chủ đề thuộc bộ phận đó (một review có thể tính cho nhiều bộ phận)."""
    n = len(df)
    flagged = reason_flags(df).any(axis=1) if n else None
    rows = []
    for name, mask in department_masks(df, mapping).items():
        count = int(mask.sum())
        rows.append({"name": name, "topics": [LABELS[k] for k in LABELS if mapping[k] == name],
                     "keys": [k for k in LABELS if mapping[k] == name], "n": count,
                     "pct": count / n * 100 if n else 0.0,
                     "flagged": int((mask & flagged).sum()) if n else 0})
    return sorted(rows, key=lambda row: (-row["n"], row["name"]))


def review_summary(df):
    """Số review cần xem lại và số review theo từng lý do (một review có thể có nhiều lý do)."""
    n = len(df)
    if not n:
        return {"n": 0, "pct": 0.0, "reasons": dict.fromkeys(REASON_ORDER, 0)}
    flags = reason_flags(df)
    count = int(flags.any(axis=1).sum())
    return {"n": count, "pct": count / n * 100, "reasons": {k: int(flags[k].sum()) for k in REASON_ORDER}}


def summarize(df):
    n = len(df)
    return {"n": n, "fallback_rate": float(df["fallback"].mean() * 100),
            "multi_label_rate": float((topic_counts(df) > 1).mean() * 100),
            "topics": prevalence(df), "counts": mentions(df),
            "category": group_prevalence(df, "category"),
            "source": group_prevalence(df, "source"),
            "structure": structure(df), "rating": rating_by_topic(df),
            "review": review_summary(df), "departments": departments(df)}
