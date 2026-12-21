"""Từ khóa GỢI Ý chủ đề – chỉ dùng để LẤY MẪU cân bằng trước khi gán nhãn.

KHÔNG dùng làm nhãn thật (nhãn thật do người gán trên Label Studio).
Mục đích: tránh tình trạng 80% review chỉ nói "hàng đẹp, chất lượng tốt",
bảo đảm mỗi chủ đề có đủ ứng viên để sau khi gán nhãn vẫn còn đủ mẫu.
Một review có thể khớp nhiều chủ đề -> cũng dùng để ước lượng % review
nhiều chủ đề cho quyết định multi-class / multi-label (mục 2.9, 3.3).
"""
from __future__ import annotations

import re

TOPICS = ["giao_hang", "chat_luong", "gia_ca", "dong_goi", "cskh"]

_KW: dict[str, list[str]] = {
    "giao_hang": [
        r"giao hàng", r"giao (rất |siêu |khá |hơi |quá )?(nhanh|chậm|sớm|trễ|lâu|đúng hẹn|tận nơi|tận nhà)",
        r"ship(per)?", r"shiper", r"vận chuyển", r"nhận (được )?hàng", r"tiki ?now", r"giao trong",
        r"anh giao hàng", r"bên giao", r"thời gian giao", r"giao hang", r"van chuyen", r"gh (nhanh|chậm)",
        r"đặt (hôm|hôm nay|tối|sáng).{0,20}(nhận|có hàng|giao)",
    ],
    "chat_luong": [
        r"chất lượng", r"chất liệu", r"chất vải", r"vải", r"bền", r"(dùng|xài|sử dụng) (rất |khá |cũng )?(tốt|ổn|ok|ngon|êm|mượt|kém|tệ)",
        r"hỏng", r"hư", r"lỗi", r"pin", r"âm thanh", r"mùi", r"thơm", r"ngon", r"hiệu quả",
        r"hàng (giả|nhái|fake|thật|auth|chính hãng)", r"chính hãng", r"fake",
        r"(giống|đúng|khác|không giống) (hình|ảnh|mô tả|quảng cáo)", r"size", r"form", r"màu",
        r"(sản phẩm|sp|hàng|máy|sách|áo|quần|giày) (rất |khá |cũng |quá |hơi )?(tốt|đẹp|ok|ổn|xịn|kém|tệ|dở|chán|mỏng|dày)",
        r"chat luong", r"cl (tốt|kém|ổn)",
    ],
    "gia_ca": [
        r"(?<!đánh )giá(?! trị)", r"giá (rẻ|tiền|cả|thành)", r"rẻ", r"đắt", r"mắc",
        r"đáng (tiền|đồng tiền|giá)", r"xứng đáng", r"khuyến (mãi|mại)", r"sale", r"giảm giá",
        r"voucher", r"mã giảm", r"hợp lý", r"phải chăng", r"tầm giá", r"so với (giá|tiền)", r"gia re", r"freeship",
    ],
    "dong_goi": [
        r"đóng gói", r"gói (hàng|rất|kỹ|kĩ|cẩn thận|chắc chắn|sơ sài|cẩu thả)", r"đóng hàng",
        r"hộp", r"bọc", r"chống sốc", r"xốp", r"móp", r"méo", r"bể", r"vỡ", r"nát", r"bẹp",
        r"bao bì", r"seal", r"thùng", r"dong goi", r"gói kĩ", r"bong bóng",
    ],
    "cskh": [
        r"tư vấn", r"nhiệt tình", r"phản hồi", r"chăm sóc", r"cskh", r"hỗ trợ", r"đổi trả",
        r"đổi hàng", r"trả hàng", r"bảo hành", r"hoàn tiền", r"nhắn tin", r"inbox", r"trả lời",
        r"thái độ", r"người bán", r"nhân viên", r"tổng đài", r"khiếu nại",
        r"shop (rất |siêu |khá )?(nhiệt tình|dễ thương|uy tín|chu đáo|tận tâm|lịch sự|làm ăn)",
    ],
}

# \b của Python không ổn với tiếng Việt có dấu -> dùng lookaround theo ký tự chữ
_PATTERNS = {t: re.compile(r"(?<![\w])(?:" + "|".join(kws) + r")(?![\w])", re.IGNORECASE) for t, kws in _KW.items()}


def topic_hints(text: str) -> list[str]:
    t = text.lower()
    return [topic for topic, pat in _PATTERNS.items() if pat.search(t)]


if __name__ == "__main__":
    for s in [
        "Giao hàng siêu nhanh, đóng gói cẩn thận",
        "Giao chậm quá, hộp bị móp méo",
        "Sản phẩm tốt, giá hợp lý, shop tư vấn nhiệt tình",
        "Mình đánh giá 5 sao",
        "ok",
    ]:
        print(f"{s!r:55} -> {topic_hints(s)}")
