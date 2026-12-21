"""Crawl review từ Lazada (nguồn thứ 2 – dùng cho đa dạng nguồn và thí nghiệm E10).

Lazada có chống bot: nếu thấy log "Bị chặn/captcha", hãy
  1. Mở https://www.lazada.vn bằng trình duyệt, giải captcha nếu có.
  2. F12 -> Network -> chọn 1 request tới lazada.vn -> copy giá trị header "cookie".
  3. export LAZADA_COOKIE='...'   (Windows PowerShell: $env:LAZADA_COOKIE='...')
  4. Chạy lại script – các sản phẩm đã xong sẽ được bỏ qua.

Chạy:  python crawl_lazada.py
       python crawl_lazada.py --keywords 2 --products 3   (chạy thử)
"""
from __future__ import annotations

import argparse
import logging
import random
import re
from datetime import datetime, timezone

from common import BlockedError, Checkpoint, Http, JsonlWriter, env_or, load_config

log = logging.getLogger("lazada")

SEARCH_URL = "https://www.lazada.vn/catalog/"
REVIEW_URL = "https://my.lazada.vn/pdp/review/getReviewList"


def is_blocked(r) -> bool:
    t = r.text[:3000]
    return ("punish" in r.url) or ("RGV587_ERROR" in t) or ("x5secdata" in t) or ("captcha" in t.lower() and "{" not in t[:5])


def parse_count(v) -> int:
    if v is None:
        return 0
    m = re.sub(r"[^\d]", "", str(v))
    return int(m) if m else 0


def search_products(http: Http, kw: str, pages: int) -> list[dict]:
    found: dict[str, dict] = {}
    for page in range(1, pages + 1):
        data = http.get_json(SEARCH_URL, {"ajax": "true", "q": kw, "page": page}, check_blocked=is_blocked)
        items = (((data or {}).get("mods") or {}).get("listItems")) or []
        if not items:
            break
        for it in items:
            iid = str(it.get("itemId") or it.get("nid") or "")
            if iid and iid not in found:
                found[iid] = {
                    "id": iid,
                    "name": it.get("name"),
                    "review_count": parse_count(it.get("review")),
                    "rating_average": float(it.get("ratingScore") or 0) or None,
                }
    return list(found.values())


def fetch_reviews(http: Http, item_id: str, cap: int, page_size: int) -> list[dict]:
    out, page = [], 1
    while len(out) < cap:
        data = http.get_json(
            REVIEW_URL,
            {"itemId": item_id, "pageSize": page_size, "filter": 0, "sort": 0, "pageNo": page},
            check_blocked=is_blocked,
        )
        model = (data or {}).get("model") or {}
        items = model.get("items") or []
        if not items:
            break
        out.extend(items)
        total_pages = ((model.get("paging") or {}).get("totalPages")) or page
        if page >= total_pages:
            break
        page += 1
    return out[:cap]


def to_record(r: dict, p: dict, keyword: str) -> dict | None:
    text = (r.get("reviewContent") or "").strip()
    if not text:
        return None
    rid = r.get("reviewRateId") or r.get("id")
    if not rid:
        return None
    return {
        "review_id": f"lazada_{rid}",
        "source": "lazada",
        "text": text,
        "title": (r.get("reviewTitle") or "").strip(),
        "rating": r.get("rating"),
        "created_date": r.get("reviewTime"),   # dạng chuỗi tiếng Việt, ví dụ "12 thg 3 2025"
        "has_image": bool(r.get("images")),
        "thank_count": r.get("likeCount", 0),
        "product_id": f"lazada_{p['id']}",
        "product_name": p.get("name"),
        "category_id": None,
        "category": keyword,                    # Lazada crawl theo từ khóa -> dùng từ khóa làm ngành hàng
        "product_rating_avg": p.get("rating_average"),
        "product_review_count": p.get("review_count"),
        "crawled_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--keywords", type=int, default=None, help="chỉ chạy N từ khóa đầu")
    ap.add_argument("--products", type=int, default=None)
    args = ap.parse_args()

    cfg = load_config(args.config)
    lc = cfg["lazada"]
    headers = {"Referer": "https://www.lazada.vn/", "X-Requested-With": "XMLHttpRequest"}
    cookie = env_or("LAZADA_COOKIE")
    if cookie:
        headers["Cookie"] = cookie
    http = Http(cfg, headers, name="lazada")
    out_dir = cfg.get("output_dir", "data/raw")
    writer = JsonlWriter(f"{out_dir}/lazada_reviews.jsonl")
    ckpt = Checkpoint(f"{out_dir}/.lazada_done.txt")
    rng = random.Random(42)
    n_products = args.products or lc["products_per_keyword"]

    try:
        for kw in lc["keywords"][: args.keywords]:
            prods = [p for p in search_products(http, kw, lc["search_pages"]) if p["review_count"] >= lc["min_product_reviews"]]
            # nửa nhiều review nhất + nửa ngẫu nhiên
            prods.sort(key=lambda p: -p["review_count"])
            top, rest = prods[: n_products // 2], prods[n_products // 2:]
            rng.shuffle(rest)
            chosen = (top + rest)[:n_products]
            log.info("[%s] %d sản phẩm đủ điều kiện, chọn %d", kw, len(prods), len(chosen))
            for i, p in enumerate(chosen, 1):
                if p["id"] in ckpt:
                    continue
                raw = fetch_reviews(http, p["id"], lc["max_reviews_per_product"], lc["page_size"])
                rows = [rec for r in raw if (rec := to_record(r, p, kw))]
                added = writer.write_many(rows)
                ckpt.add(p["id"])
                log.info("  (%d/%d) %s… +%d (tổng %d)", i, len(chosen), (p["name"] or "")[:45], added, len(writer))
    except BlockedError as e:
        log.error("%s\n=> Đặt biến môi trường LAZADA_COOKIE (xem đầu file) rồi chạy lại; dữ liệu đã crawl vẫn được giữ.", e)
    finally:
        writer.close()
        log.info("Tổng review Lazada có nội dung: %d | số request: %d", len(writer), http.n_requests)


if __name__ == "__main__":
    main()
