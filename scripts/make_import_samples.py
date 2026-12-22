"""Tạo các file mẫu nhiều định dạng/tên cột từ fixtures/demo_reviews.csv để thử bước Chuẩn hóa dữ liệu.

Chạy: python scripts/make_import_samples.py  (ghi vào fixtures/import_samples/)
Nội dung review lấy từ file demo; chỉ đổi định dạng file, tên cột và cách ghi số sao.
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "fixtures" / "import_samples"
OUT.mkdir(parents=True, exist_ok=True)
demo = pd.read_csv(ROOT / "fixtures" / "demo_reviews.csv", encoding="utf-8-sig", dtype=str, keep_default_na=False)
demo = demo[demo["text"].str.len().between(30, 220)].reset_index(drop=True)


def pick(source, n):
    return demo[demo["source"].str.lower() == source].head(n).reset_index(drop=True)


# 1) Tiki, xuất từ Label Studio: nội dung nằm trong "data", tên trường khác (id, product), không có nhóm sản phẩm
tiki = pick("tiki", 24)
tasks = [{"id": i + 1, "annotations": [], "predictions": [],
          "data": {"id": r["review_id"], "text": r["text"], "rating": int(r["rating"] or 0) or None, "source": "tiki", "product": r["product"]}}
         for i, r in tiki.iterrows()]
(OUT / "tiki_label_studio.json").write_text(json.dumps(tasks, ensure_ascii=False, indent=1), encoding="utf-8")

# 2) Shopee, CSV tiếng Việt: dấu chấm phẩy, tiêu đề có dấu, số sao ghi "5 sao"
shopee = pick("shopee", 30)
vn = pd.DataFrame({"Mã đánh giá": shopee["review_id"], "Nội dung đánh giá": shopee["text"],
                   "Số sao": shopee["rating"].map(lambda v: f"{v} sao" if v else ""), "Sàn": "Shopee VN",
                   "Nhóm hàng": shopee["category"], "Tên sản phẩm": shopee["product"]})
vn.to_csv(OUT / "shopee_tieu_de_tieng_viet.csv", sep=";", index=False, encoding="utf-8-sig")

# 3) Lazada, XLSX: tiêu đề camelCase, KHÔNG có cột nguồn (app lấy sàn từ tên file: lazada...)
lazada = pick("lazada", 24)
pd.DataFrame({"reviewId": lazada["review_id"], "reviewContent": lazada["text"], "rating": lazada["rating"],
              "categoryName": lazada["category"], "productName": lazada["product"]}).to_excel(
    OUT / "lazada_xlsx_khong_co_nguon.xlsx", index=False)

# 4) Shopee crawl, JSONL phẳng (giống file crawl của nhóm)
rows = [{"review_id": r["review_id"], "source": "shopee", "text": r["text"], "title": "", "rating": int(r["rating"] or 0) or None,
         "created_date": "2025-01-15", "product_name": r["product"], "category": r["category"]} for _, r in shopee.head(20).iterrows()]
(OUT / "shopee_crawl.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows), encoding="utf-8")

# 5) Tên cột lạ: chỉ nhận được cột review bằng cách đoán theo nội dung, số sao qua tên "diem"
mix = demo.head(20)
pd.DataFrame({"stt": range(1, len(mix) + 1), "phan_hoi_khach_hang": mix["text"], "diem": mix["rating"]}).to_csv(
    OUT / "ten_cot_la.csv", index=False, encoding="utf-8-sig")
print("Đã tạo:", ", ".join(sorted(p.name for p in OUT.iterdir() if p.suffix != ".md")))
