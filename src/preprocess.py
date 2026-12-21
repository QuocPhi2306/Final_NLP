"""Chương 5 – Tiền xử lý văn bản.

Các bước làm một lần, giống nhau cho cả 4 mô hình (vì cả 4 cùng dùng biểu diễn PhoBERT):
    5.1 Làm sạch: NFC, HTML, URL/email/số điện thoại, emoji, ký tự lặp, teencode, khoảng trắng.
    5.2 Tách từ bằng underthesea (từ ghép nối bằng "_", đúng đầu vào PhoBERT).

KHÔNG bỏ stopword, KHÔNG gắn NOT_, KHÔNG bỏ dấu: PhoBERT cần câu tự nhiên, đủ ngữ cảnh.
Ứng dụng (app/) gọi lại đúng các hàm này để dữ liệu mới được xử lý y như lúc huấn luyện.
"""
from __future__ import annotations

import html
import re
import unicodedata
from typing import Iterable

import pandas as pd

# ---------------------------------------------------------------------------
# Biểu thức chính quy
# ---------------------------------------------------------------------------
RE_HTML = re.compile(r"<[^>]+>")
RE_URL = re.compile(r"https?://\S+|www\.\S+")
RE_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b")
RE_PHONE = re.compile(r"(?<!\d)(?:\+?84|0)\d{9,10}(?!\d)")
RE_REPEAT_CHAR = re.compile(r"([^\W\d_])\1{2,}")     # "đẹppppp" -> "đẹp" (không đụng chữ số)
RE_REPEAT_PUNCT = re.compile(r"([!?.,~])\1+")         # "!!!!" -> "!"
RE_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200d]+")
RE_SPACE = re.compile(r"\s+")
# Tách dấu câu khỏi chữ ("đẹp!3-4" -> "đẹp ! 3-4"); giữ nguyên số thập phân như 1.5 hay 3,5
RE_BAD_JOIN = re.compile(r"(?<=[!?.,;:()])_|_(?=[!?.,;:()])")
RE_PUNCT_SPLIT = re.compile(r"([!?;:()\[\]\"“”]|(?<!\d)[.,]|[.,](?!\d))")

# Emoji mang nghĩa thường gặp -> chữ; emoji còn lại bị xóa
EMOJI_MAP = {
    "❤": " thích ", "😍": " thích ", "🥰": " thích ", "👍": " tốt ", "👌": " tốt ",
    "😡": " tức giận ", "😠": " tức giận ", "👎": " tệ ", "😞": " buồn ", "😢": " buồn ", "😭": " buồn ",
}

# Teencode / viết tắt phổ biến trong review TMĐT (khóa viết thường)
TEENCODE = {
    # Không đưa "kh" (dễ là "khách hàng") và "kg" (dễ là ki-lô-gam) vào để tránh đổi sai nghĩa.
    "ko": "không", "k": "không", "khg": "không", "hok": "không", "hong": "không",
    "dc": "được", "đc": "được", "dk": "được", "đk": "được", "duoc": "được",
    "sp": "sản phẩm", "sd": "sử dụng", "nv": "nhân viên", "nt": "nhắn tin",
    "mn": "mọi người", "mng": "mọi người", "mk": "mình", "mik": "mình",
    "bt": "bình thường", "vs": "với", "r": "rồi", "j": "gì", "trc": "trước",
    "cx": "cũng", "lun": "luôn", "qá": "quá", "wa": "quá", "ntn": "như thế nào",
    "tks": "cảm ơn", "thanks": "cảm ơn", "thank": "cảm ơn", "đt": "điện thoại",
    "sz": "size", "oke": "ok", "okela": "ok", "okie": "ok", "tg": "thời gian", "thui": "thôi",
    "ae": "anh em", "ib": "nhắn tin",
}
RE_TEENCODE = re.compile(
    r"\b(" + "|".join(sorted(map(re.escape, TEENCODE), key=len, reverse=True)) + r")\b",
    flags=re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# 5.1 Làm sạch
# ---------------------------------------------------------------------------
def clean_text(text: str, lowercase: bool = True) -> str:
    """Làm sạch một review theo đúng thứ tự trong mục 5.1 của báo cáo."""
    s = unicodedata.normalize("NFC", str(text))                 # 1. chuẩn hóa Unicode
    s = RE_HTML.sub(" ", html.unescape(s))                      # 2. thẻ HTML
    s = RE_URL.sub(" đường dẫn ", s)                            #    URL, email, số điện thoại -> từ chung
    s = RE_EMAIL.sub(" email ", s)
    s = RE_PHONE.sub(" số điện thoại ", s)
    for emo, word in EMOJI_MAP.items():                         #    emoji có nghĩa -> chữ
        s = s.replace(emo, word)
    s = RE_EMOJI.sub(" ", s)
    if lowercase:
        s = s.lower()
    s = RE_REPEAT_CHAR.sub(r"\1", s)                            # 3. ký tự lặp
    s = RE_REPEAT_PUNCT.sub(r"\1", s)
    s = RE_TEENCODE.sub(lambda m: TEENCODE[m.group(0).lower()], s)  # 4. teencode
    s = RE_PUNCT_SPLIT.sub(r" \1 ", s)
    return RE_SPACE.sub(" ", s).strip()                         # 5. khoảng trắng


# ---------------------------------------------------------------------------
# 5.2 Tách từ
# ---------------------------------------------------------------------------
def segment(text: str) -> str:
    """Tách từ tiếng Việt bằng underthesea: 'sản phẩm tốt' -> 'sản_phẩm tốt'."""
    from underthesea import word_tokenize  # import trễ để các module khác không phụ thuộc
    if not text:
        return ""
    seg = word_tokenize(text, format="text")
    return RE_BAD_JOIN.sub(" ", seg)  # underthesea đôi khi nối dấu câu vào từ: "!_3-4" -> "! 3-4"


def preprocess(text: str, lowercase: bool = True) -> str:
    """Làm sạch + tách từ: chuỗi đưa thẳng vào tokenizer của PhoBERT."""
    return segment(clean_text(text, lowercase=lowercase))


def preprocess_many(texts: Iterable[str], lowercase: bool = True) -> list[str]:
    return [preprocess(t, lowercase=lowercase) for t in texts]


# ---------------------------------------------------------------------------
# Thống kê nhiễu (dùng cho bảng trong báo cáo)
# ---------------------------------------------------------------------------
def noise_report(texts: pd.Series) -> pd.DataFrame:
    """Tỉ lệ review chứa từng loại nhiễu trước khi làm sạch."""
    t = texts.astype(str)

    def has(rx, series=t):
        return series.apply(lambda x: rx.search(x) is not None)

    checks = {
        "URL / email / số điện thoại": has(RE_URL) | has(RE_EMAIL) | has(RE_PHONE),
        "Emoji": has(RE_EMOJI),
        "Ký tự lặp (≥3 lần)": has(RE_REPEAT_CHAR),
        "Teencode / viết tắt": has(RE_TEENCODE, t.str.lower()),
        "Thẻ HTML": has(RE_HTML),
    }
    rows = [{"Loại nhiễu": k, "Số review": int(v.sum()), "Tỉ lệ (%)": round(100 * v.mean(), 2)}
            for k, v in checks.items()]
    return pd.DataFrame(rows)
