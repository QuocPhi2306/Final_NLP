"""Gán category sản phẩm Lock&Lock theo TÊN sản phẩm, dùng chung cho mọi sàn (Lazada, Tiki, Shopee).
Tiki xếp mọi sản phẩm của gian hàng Lock&Lock (Tiki Trading) chung một chỗ, nên phải tự chia theo tên.
10 category theo phân công của nhóm:
  Air Fryer | Đồ điện gia dụng nhà bếp | Nồi chảo | Dụng cụ nhà bếp | Hộp đựng thực phẩm | Hộp cơm văn phòng
  Bình giữ nhiệt (gồm cả ly giữ nhiệt, bình nước) | Chăm sóc nhà cửa | Sản phẩm cho bé | Chăm sóc cá nhân
"""
import re
import unicodedata

# Bước 1: nhóm theo ĐỐI TƯỢNG dùng – khớp ở bất kỳ đâu trong tên thì nhận luôn
PRIORITY = [
    ("Sản phẩm cho bé",   r"cho bé|em bé|trẻ em|trẻ nhỏ|\bbaby\b|\bkids?\b|ăn dặm|tập uống|núm ti"),
    ("Dụng cụ nhà bếp",   r"xay[^,;-]{0,25}(thủ công|bằng tay)|(thủ công|bằng tay)[^,;-]{0,25}xay|xay tay"),                 # máy xay tay, không dùng điện
    ("Chăm sóc cá nhân",  r"tăm nước|bàn chải|máy sấy tóc|máy cạo|massage|mát xa|cân sức khỏe|máy rửa mặt|uốn tóc|duỗi tóc"),
]
# Bước 2: LOẠI HÀNG xuất hiện đầu tiên trong tên (tên tiếng Việt bắt đầu bằng loại hàng:
# "Bình giữ nhiệt ... Tumbler" là bình, "Hộp thủy tinh ... dùng lò vi sóng" là hộp). Trùng vị trí: cụm dài hơn thắng.
TYPES = [
    ("Air Fryer",                r"nồi chiên|air ?fryer|chiên không dầu|lò chiên"),
    ("Đồ điện gia dụng nhà bếp", r"máy xay|máy ép|máy vắt|máy đánh trứng|máy làm|máy pha|ấm đun|ấm siêu tốc|ấm điện|bình đun"
                                 r"|kettle|nồi điện|nồi cơm điện|nồi lẩu|lẩu điện|nồi áp suất điện|lò nướng|lò vi sóng|bếp điện"),
    ("Chăm sóc nhà cửa",         r"cây lau|lau nhà|chổi|thùng rác|máy hút bụi|hút ẩm|lọc không khí|móc treo|\bkệ\b|giỏ đựng|giỏ giặt"
                                 r"|túi hút chân không|hộp đựng đồ|hộp đựng quần áo|tủ nhựa|sọt|móc dán"),
    ("Hộp cơm văn phòng",        r"hộp cơm|cơm hộp|hộp đựng cơm|hộp giữ nhiệt|lunch ?box|cặp lồng|bento|túi giữ nhiệt"),
    ("Bình giữ nhiệt",           r"bình giữ nhiệt|bình giữ lạnh|giữ nhiệt|\bbình\b|\bly\b|\bcốc\b|\bca\b|tumbler|\bmug\b|\bcup\b|bottle|chai nước"),
    ("Nồi chảo",                 r"\bnồi\b|chảo|\bpan\b|\bwok\b|\bpot\b|casserole|xửng hấp|nắp nồi"),
    ("Hộp đựng thực phẩm",       r"hộp|\bhũ\b|\blọ\b|food container|container|khay trữ"),
    ("Dụng cụ nhà bếp",          r"dụng cụ|cối xay|xay tay|xay tỏi|chopper|thớt|\bdao\b|\bkéo\b|muỗng|\bmuôi\b|\bvá\b|xẻng|kẹp gắp"
                                 r"|\brổ\b|\bkhay\b|nạo|bào|cây cọ|cọ rửa|đũa|găng tay|tạp dề|bình lắc|phễu|\brây\b|giá để"),
]
_P = [(c, re.compile(p, re.I)) for c, p in PRIORITY]
_T = [(c, re.compile(p, re.I)) for c, p in TYPES]


def product_category(name: str, fallback: str = "Khác") -> str:
    s = unicodedata.normalize("NFC", str(name or "")).lower()
    for cat, rx in _P:
        if rx.search(s):
            return cat
    best = None
    for cat, rx in _T:
        m = rx.search(s)
        if m and (best is None or (m.start(), -len(m.group())) < best[0]):
            best = ((m.start(), -len(m.group())), cat)
    return best[1] if best else fallback


if __name__ == "__main__":
    # Gán lại category cho file đã cào:  python product_category.py data/raw/tiki_locknlock_reviews.jsonl
    # Thêm --xem để in từng sản phẩm và category của nó (kiểm tra bằng mắt)
    import sys, json
    from collections import Counter, defaultdict
    path = sys.argv[1]
    rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    for r in rows:
        r.setdefault("category_goc", r.get("category"))
        r["category"] = product_category(r.get("product_name"))
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    c = Counter(r["category"] for r in rows)
    prods = defaultdict(dict)
    for r in rows:
        prods[r["category"]][r["product_id"]] = r.get("product_name") or ""
    for k, v in c.most_common():
        print(f"{k:26s} {v:5d} review  {len(prods[k]):3d} sản phẩm")
    if "--xem" in sys.argv:
        for k in prods:
            print(f"\n== {k}")
            for n in prods[k].values():
                print("   ", n[:90])
