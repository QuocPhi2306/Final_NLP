"""Lọc, sắp xếp và phân trang danh sách review (thuần pandas, không phụ thuộc Gradio)."""
import unicodedata
import pandas as pd
from app.constants import LABELS, DEPARTMENTS
from app.review_flags import closeness, department_masks, department_names, reason_flags

ALL = "all"
TOPIC_OPTIONS = ([("Tất cả chủ đề", ALL)] + [(name, key) for key, name in LABELS.items()]
                 + [("Nhiều chủ đề (từ 2)", "multi"), ("Fallback (quy tắc 6.4)", "fallback"),
                    ("Cần xem lại", "review")])
DEPT_OPTIONS = [("Tất cả bộ phận", ALL)] + [(name, name) for name in department_names()]
# Giao diện chỉ cho sắp xếp theo điểm đánh giá (số sao khách chấm). Mặc định đưa đánh giá thấp lên đầu vì đó là
# nơi có nhiều thông tin nhất để xử lý. Các kiểu khác trong apply_filters (score_*, topics_desc, length_desc,
# review_first) vẫn chạy và có test nhưng không hiện trên giao diện; review cần xem lại lọc ở ô Chủ đề / trạng thái.
SORT_OPTIONS = [("Điểm từ thấp đến cao", "rating_asc"),
                ("Điểm từ cao đến thấp", "rating_desc")]
DEFAULT_SORT = "rating_asc"
PAGE_SIZES = [25, 50, 100]
_TOPIC_KEYS = set(LABELS) | {"multi", "fallback", "review"}


def fold(text):
    """Bỏ dấu, hạ chữ thường: gõ 'giao hang' vẫn tìm được 'giao hàng'."""
    decomposed = unicodedata.normalize("NFD", str(text).casefold())
    plain = "".join(c for c in decomposed if unicodedata.category(c) != "Mn")
    return " ".join(plain.replace("đ", "d").split())


def prepare(df):
    """Thêm các cột phụ trợ (bắt đầu bằng '_'); bản này chỉ dùng để hiển thị, không xuất ra CSV."""
    view = df.reset_index(drop=True).copy()
    haystack = view["text"] + " " + (view["product"] if "product" in view else "")
    view["_fold"] = haystack.map(fold)
    view["_score"] = view[["prob_" + k for k in LABELS]].astype(float).max(axis=1)
    view["_topics"] = view[["pred_" + k for k in LABELS]].sum(axis=1)
    view["_len"] = view["text"].str.len()
    # số sao khách chấm (1 đến 5); thiếu cột, trống hoặc ngoài khoảng thì là NaN và xuống cuối khi sắp xếp theo sao
    stars = pd.to_numeric(view["rating"], errors="coerce") if "rating" in view else pd.Series(float("nan"), index=view.index)
    view["_rating"] = stars.where(stars.between(1, 5))
    view["_order"] = range(len(view))
    flags = reason_flags(view)
    for reason in flags:
        view["_flag_" + reason] = flags[reason]
    view["_flagged"] = flags.any(axis=1)
    view["_nreasons"] = flags.sum(axis=1)
    view["_gap"] = closeness(view)
    return view


def options(view, column):
    """Các giá trị khác nhau của một cột, nhiều review nhất trước (dùng cho ô chọn lọc)."""
    counts = view[column].astype(str).value_counts()
    return sorted(counts.index, key=lambda value: (-int(counts[value]), value))


def apply_filters(view, query="", topic=ALL, source=ALL, category=ALL, sort="default", dept=ALL):
    mask = pd.Series(True, index=view.index)
    for term in fold(query or "").split():
        mask &= view["_fold"].str.contains(term, regex=False)
    if topic in LABELS:
        mask &= view["pred_" + topic].astype(bool)
    elif topic == "multi":
        mask &= view["_topics"] >= 2
    elif topic == "fallback":
        mask &= view["fallback"].astype(bool)
    elif topic == "review":
        mask &= view["_flagged"]
    elif topic not in (ALL, None, "") and topic not in _TOPIC_KEYS:
        raise ValueError(f"Bộ lọc chủ đề không hợp lệ: {topic}")
    if source not in (ALL, None, ""):
        mask &= view["source"] == source
    if category not in (ALL, None, ""):
        mask &= view["category"] == category
    if dept not in (ALL, None, ""):
        masks = department_masks(view)
        if dept not in masks:
            raise ValueError(f"Bộ phận không hợp lệ: {dept}")
        mask &= masks[dept]
    out = view.loc[mask]
    if sort == "score_desc":
        out = out.sort_values(["_score", "_order"], ascending=[False, True], kind="stable")
    elif sort == "score_asc":
        out = out.sort_values(["_score", "_order"], ascending=[True, True], kind="stable")
    elif sort == "rating_asc":
        # đánh giá thấp trước (khách chê nhiều nhất); thiếu số sao xuống cuối; bằng sao thì giữ thứ tự trong file
        out = out.sort_values(["_rating", "_order"], ascending=[True, True], kind="stable", na_position="last")
    elif sort == "rating_desc":
        out = out.sort_values(["_rating", "_order"], ascending=[False, True], kind="stable", na_position="last")
    elif sort == "topics_desc":
        out = out.sort_values(["_topics", "_score", "_order"], ascending=[False, False, True], kind="stable")
    elif sort == "review_first":
        # review cần xem lại lên đầu; nhiều lý do hơn trước, rồi sát ngưỡng hơn trước
        out = out.sort_values(["_flagged", "_nreasons", "_gap", "_order"],
                              ascending=[False, False, True, True], kind="stable")
    elif sort == "length_desc":
        out = out.sort_values(["_len", "_order"], ascending=[False, True], kind="stable")
    else:
        out = out.sort_values("_order", kind="stable")
    return out


def page_bounds(total, page, size):
    """Trả về (trang hợp lệ, tổng số trang, chỉ số đầu, chỉ số cuối) theo kiểu cắt mảng."""
    size = max(1, int(size))
    pages = max(1, -(-int(total) // size))
    page = min(max(1, int(page or 1)), pages)
    start = (page - 1) * size
    return page, pages, start, min(start + size, int(total))
