"""Crawl review từ Tiki qua API JSON công khai mà chính trang tiki.vn gọi.

Chiến lược đa dạng chủ đề:
  1. Nhiều ngành hàng (config.tiki.categories).
  2. Trong mỗi ngành, trộn sản phẩm bán chạy + sản phẩm điểm thấp (nhiều review chê
     -> giàu chủ đề Giao hàng / Đóng gói / CSKH).
  3. Với mỗi sản phẩm, crawl riêng review 1★, 2★, 3★ trước (vì hiếm) rồi mới tới "all".
  4. Giới hạn số review / sản phẩm để không sản phẩm nào chi phối dữ liệu.
Chỉ lưu nội dung review + metadata sản phẩm, KHÔNG lưu tên / id người viết.

Chạy:  python crawl_tiki.py            (chạy lại sẽ tự bỏ qua sản phẩm đã xong)
       python crawl_tiki.py --limit-categories 2 --products 5   (chạy thử nhanh)
"""
from __future__ import annotations

import argparse
import logging
import random
from datetime import datetime, timezone

from common import Checkpoint, Http, JsonlWriter, load_config

log = logging.getLogger("tiki")

LISTING_URL = "https://tiki.vn/api/personalish/v1/blocks/listings"
LISTING_URL_FALLBACK = "https://tiki.vn/api/v2/products"
PRODUCT_URL = "https://tiki.vn/api/v2/products/{pid}"
REVIEW_URL = "https://tiki.vn/api/v2/reviews"
REVIEW_PAGE_SIZE = 20


def list_products(http: Http, cat_id: int, pages: int) -> list[dict]:
    items: dict[int, dict] = {}
    for page in range(1, pages + 1):
        params = {"limit": 40, "category": cat_id, "page": page, "sort": "top_seller"}
        data = http.get_json(LISTING_URL, params)
        if not data or not data.get("data"):
            data = http.get_json(LISTING_URL_FALLBACK, params)
        rows = (data or {}).get("data") or []
        if not rows:
            break
        for p in rows:
            pid = p.get("id")
            if pid and pid not in items:
                items[pid] = p
    return list(items.values())


def choose_products(products: list[dict], n: int, min_reviews: int, low_share: float, rng) -> list[dict]:
    """~low_share sản phẩm điểm thấp; phần còn lại: nửa là sản phẩm nhiều review nhất,
    nửa chọn ngẫu nhiên (tránh chỉ lấy hàng "hot" giống nhau)."""
    ok = [p for p in products if (p.get("review_count") or 0) >= min_reviews]
    low = [p for p in ok if (p.get("rating_average") or 5) <= 4.3]
    rng.shuffle(low)
    chosen = low[: int(round(n * low_share))]
    ids = {p["id"] for p in chosen}
    rest = sorted((p for p in ok if p["id"] not in ids), key=lambda p: -(p.get("review_count") or 0))
    k_top = (n - len(chosen)) // 2
    top, others = rest[:k_top], rest[k_top:]
    rng.shuffle(others)
    return (chosen + top + others)[:n]


def seller_info(http: Http, p: dict) -> tuple[int | None, int | None]:
    spid = p.get("seller_product_id")
    seller_id = p.get("seller_id")
    if spid and seller_id:
        return spid, seller_id
    detail = http.get_json(PRODUCT_URL.format(pid=p["id"])) or {}
    cs = detail.get("current_seller") or {}
    return cs.get("product_id") or spid, cs.get("id") or seller_id


def fetch_reviews(http: Http, p: dict, spid, seller_id, star, cap: int) -> list[dict]:
    """star = 1..5 hoặc 'all'. Tham số sort của Tiki có dạng 'score|desc,id|desc,stars|<x>'."""
    out, page = [], 1
    while len(out) < cap:
        params = {
            "limit": REVIEW_PAGE_SIZE,
            "include": "comments",
            "sort": f"score|desc,id|desc,stars|{star}",
            "page": page,
            "product_id": p["id"],
        }
        if spid:
            params["spid"] = spid
        if seller_id:
            params["seller_id"] = seller_id
        data = http.get_json(REVIEW_URL, params)
        rows = (data or {}).get("data") or []
        if not rows:
            break
        if star != "all":
            # Nếu Tiki bỏ qua bộ lọc sao, giữ lại đúng sao cần và dừng sớm khi không còn
            rows_ok = [r for r in rows if r.get("rating") == star]
            if not rows_ok:
                break
            rows = rows_ok
        out.extend(rows)
        last = ((data or {}).get("paging") or {}).get("last_page") or page
        if page >= last:
            break
        page += 1
    return out[:cap]


def to_record(r: dict, p: dict, cat_id: int, cat_name: str) -> dict | None:
    content = (r.get("content") or "").strip()
    title = (r.get("title") or "").strip()
    if not content:
        return None  # chỉ có sao / tiêu đề mặc định ("Cực kì hài lòng") -> không dùng được
    ts = r.get("created_at")
    created = datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat() if isinstance(ts, (int, float)) else None
    return {
        "review_id": f"tiki_{r.get('id')}",
        "source": "tiki",
        "text": content,
        "title": title,                 # tiêu đề Tiki là câu tự sinh theo số sao, chỉ để tham khảo
        "rating": r.get("rating"),
        "created_date": created,
        "has_image": bool(r.get("images")),
        "thank_count": r.get("thank_count", 0),
        "product_id": f"tiki_{p['id']}",
        "product_name": p.get("name"),
        "category_id": cat_id,
        "category": cat_name,
        "product_rating_avg": p.get("rating_average"),
        "product_review_count": p.get("review_count"),
        "crawled_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--limit-categories", type=int, default=None)
    ap.add_argument("--products", type=int, default=None, help="ghi đè products_per_category")
    args = ap.parse_args()

    cfg = load_config(args.config)
    tc = cfg["tiki"]
    rng = random.Random(42)
    http = Http(cfg, {"Referer": "https://tiki.vn/"}, name="tiki")
    out_dir = cfg.get("output_dir", "data/raw")
    writer = JsonlWriter(f"{out_dir}/tiki_reviews.jsonl")
    ckpt = Checkpoint(f"{out_dir}/.tiki_done.txt")
    n_products = args.products or tc["products_per_category"]

    cats = list(tc["categories"].items())[: args.limit_categories]
    for cat_id, cat_name in cats:
        products = list_products(http, int(cat_id), tc["listing_pages"])
        chosen = choose_products(products, n_products, tc["min_product_reviews"], tc["low_rating_share"], rng)
        log.info("[%s] %s: %d sản phẩm tìm thấy, chọn %d", cat_id, cat_name, len(products), len(chosen))
        if not products:
            log.warning("Danh mục %s không trả về sản phẩm – kiểm tra lại ID trong config.yaml", cat_id)
        for i, p in enumerate(chosen, 1):
            if p["id"] in ckpt:
                continue
            spid, seller_id = seller_info(http, p)
            got: dict[str, dict] = {}
            for star in tc["star_passes"]:
                cap = tc["per_star_cap"].get(star, tc["max_reviews_per_product"])
                for r in fetch_reviews(http, p, spid, seller_id, star, cap):
                    rec = to_record(r, p, int(cat_id), cat_name)
                    if rec:
                        got.setdefault(rec["review_id"], rec)
                if len(got) >= tc["max_reviews_per_product"]:
                    break
            rows = list(got.values())[: tc["max_reviews_per_product"]]
            added = writer.write_many(rows)
            ckpt.add(p["id"])
            log.info("  (%d/%d) %s… +%d review (tổng %d)", i, len(chosen), (p.get("name") or "")[:45], added, len(writer))

    writer.close()
    log.info("Xong. Tổng review có nội dung: %d | số request: %d", len(writer), http.n_requests)


if __name__ == "__main__":
    main()
