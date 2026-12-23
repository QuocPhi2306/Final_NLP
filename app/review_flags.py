"""Cờ "cần xem lại" và ánh xạ chủ đề → bộ phận (thuần pandas, không phụ thuộc Gradio).

Cờ chỉ giúp người dùng chọn review nào nên đọc trước. Nó KHÔNG đổi nhãn được chọn: quy tắc 6.4 vẫn quyết định
nhãn như cũ. Ba lý do, một review có thể có nhiều lý do:
  fallback  không chủ đề nào đạt ngưỡng nên hệ thống lấy chủ đề cao nhất (quy tắc 6.4);
  near      có chủ đề có điểm lệch ngưỡng dưới REVIEW_NEAR_MARGIN, chỉ cần lệch nhẹ là quyết định đổi;
  short     review có từ REVIEW_SHORT_WORDS từ trở xuống nên mô hình có rất ít thông tin.
"""
import pandas as pd
from app.constants import (LABELS, THRESHOLD, DEPARTMENTS, REVIEW_NEAR_MARGIN, REVIEW_SHORT_WORDS)

REASON_ORDER = ("fallback", "near", "short")
REASON_TEXT = {
    "fallback": "Không chủ đề nào đạt ngưỡng",
    "near": "Có chủ đề sát ngưỡng",
    "short": "Review rất ngắn",
}
SEP = " | "


def _thresholds(df):
    """Ngưỡng đã dùng cho từng dòng (cột threshold do predict_frame ghi); thiếu thì dùng ngưỡng mặc định."""
    if "threshold" in df:
        return pd.to_numeric(df["threshold"], errors="coerce").fillna(THRESHOLD).astype(float)
    return pd.Series(THRESHOLD, index=df.index, dtype=float)


def _gaps(df):
    """|điểm − ngưỡng| của từng chủ đề, làm tròn 6 chữ số để so sánh biên không bị sai số dấu phẩy động."""
    probs = df[[f"prob_{k}" for k in LABELS]].astype(float)
    return probs.sub(_thresholds(df), axis=0).abs().round(6)


def reason_flags(df, near_margin=REVIEW_NEAR_MARGIN, short_words=REVIEW_SHORT_WORDS):
    """Bảng bool (cùng index với df), một cột cho mỗi lý do trong REASON_ORDER."""
    words = df["text"].astype(str).str.split().str.len()
    return pd.DataFrame({
        "fallback": df["fallback"].astype(bool),
        "near": (_gaps(df) < near_margin).any(axis=1),
        "short": words <= short_words,
    }, index=df.index)[list(REASON_ORDER)]


def closeness(df):
    """Khoảng cách nhỏ nhất từ điểm một chủ đề tới ngưỡng; càng nhỏ càng dễ đổi quyết định."""
    return _gaps(df).min(axis=1)


def reasons_for(probs, fallback, text=None, threshold=THRESHOLD,
                near_margin=REVIEW_NEAR_MARGIN, short_words=REVIEW_SHORT_WORDS):
    """Cùng quy tắc với reason_flags nhưng cho một review. text=None nghĩa là không xét lý do 'short'."""
    keys = []
    if fallback:
        keys.append("fallback")
    if any(round(abs(float(v) - float(threshold)), 6) < near_margin for v in probs.values()):
        keys.append("near")
    if text is not None and len(str(text).split()) <= short_words:
        keys.append("short")
    return keys


def near_labels(probs, threshold=THRESHOLD, near_margin=REVIEW_NEAR_MARGIN):
    """Các chủ đề (theo thứ tự nhãn chuẩn) có điểm sát ngưỡng."""
    return [k for k in LABELS if round(abs(float(probs[k]) - float(threshold)), 6) < near_margin]


def department_names(mapping=DEPARTMENTS):
    """Tên bộ phận không trùng, theo thứ tự nhãn chuẩn."""
    return list(dict.fromkeys(mapping[k] for k in LABELS))


def departments_of(labels, mapping=DEPARTMENTS):
    """Bộ phận liên quan tới một tập chủ đề, không trùng, theo thứ tự nhãn chuẩn."""
    return list(dict.fromkeys(mapping[k] for k in LABELS if k in labels))


def department_masks(df, mapping=DEPARTMENTS):
    """Từ điển tên bộ phận → Series bool: review có ít nhất một chủ đề thuộc bộ phận đó."""
    return {name: df[[f"pred_{k}" for k in LABELS if mapping[k] == name]].astype(bool).any(axis=1)
            for name in department_names(mapping)}


def add_columns(out, mapping=DEPARTMENTS):
    """Thêm ba cột vào bảng kết quả (có mặt trong file xuất): bo_phan_lien_quan, can_xem_lai, ly_do_xem_lai."""
    out = out.copy()
    masks = department_masks(out, mapping)
    names = list(masks)
    dept_cols = [masks[n].to_numpy() for n in names]
    flags = reason_flags(out)
    reason_cols = [flags[k].to_numpy() for k in REASON_ORDER]
    out["bo_phan_lien_quan"] = [SEP.join(n for n, on in zip(names, row) if on) for row in zip(*dept_cols)]
    out["can_xem_lai"] = flags.any(axis=1).astype(int).to_numpy()
    out["ly_do_xem_lai"] = [SEP.join(REASON_TEXT[k] for k, on in zip(REASON_ORDER, row) if on)
                            for row in zip(*reason_cols)]
    return out
