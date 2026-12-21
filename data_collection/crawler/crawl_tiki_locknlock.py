"""Cào review sản phẩm Lock&Lock trên Tiki (API JSON công khai mà chính tiki.vn gọi).

Cách làm:
  1. Tìm sản phẩm bằng từ khóa ("lock&lock", "locknlock"...), giữ sản phẩm có thương hiệu / tên là Lock&Lock.
     --official-only: chỉ giữ sản phẩm do gian hàng chính hãng Lock&Lock bán (tên shop chứa "lock").
  2. Với mỗi sản phẩm, lấy riêng từng mức sao 1★ → 5★ (sao thấp hiếm nên lấy trước),
     giới hạn số review mỗi mức để đủ sao và không sản phẩm nào chi phối dữ liệu.
  3. Ghi ra data/raw/tiki_locknlock_reviews.jsonl (cùng định dạng với file Lazada).
Sau đó lọc còn 800 review bằng:  python select_800.py data/raw/tiki_locknlock_reviews.jsonl
Chỉ lưu nội dung review + thông tin sản phẩm, KHÔNG lưu tên / id người viết.

Chạy:      python crawl_tiki_locknlock.py
Chạy thử:  python crawl_tiki_locknlock.py --products 3
Chỉ gian hàng chính hãng:  python crawl_tiki_locknlock.py --official-only
Nếu tìm kiếm bị chặn:      dán link sản phẩm (mỗi dòng 1 link) vào tiki_links.txt rồi
                           python crawl_tiki_locknlock.py --links tiki_links.txt
"""
from __future__ import annotations

import argparse
import logging

from common import Checkpoint, Http, JsonlWriter, load_config
from product_category import product_category
import re
from pathlib import Path

from crawl_tiki import LISTING_URL, LISTING_URL_FALLBACK, PRODUCT_URL, fetch_reviews, to_record

log = logging.getLogger("tiki_lnl")

KEYWORDS = ["lock&lock", "locknlock", "lock and lock", "bình giữ nhiệt lock&lock", "hộp đựng thực phẩm lock&lock",
            "nồi chiên lock&lock", "ly giữ nhiệt lock&lock", "hộp cơm lock&lock"]
BRAND_KEYS = ["lock&lock", "locknlock", "lock & lock", "lock n lock", "lock and lock", "lock&amp;lock"]
PER_STAR_CAP = {1: 25, 2: 20, 3: 25, 4: 20, 5: 25}       # tối đa review mỗi mức sao / sản phẩm
MAX_PER_PRODUCT = 100


def is_locknlock(p: dict) -> bool:
    text = f"{p.get('brand_name') or ''} {p.get('name') or ''}".lower()
    return any(k in text for k in BRAND_KEYS)


def _try_json(http: Http, url: str, params: dict):
    """Gọi 1 lần (không thử lại nhiều lần): trả về JSON hoặc None nếu Tiki trả HTML / trang trống."""
    try:
        http.sleep()
        r = http.s.get(url, params=params, timeout=http.timeout)
        http.n_requests += 1
        if r.status_code != 200 or "json" not in r.headers.get("Content-Type", ""):
            return None
        return r.json()
    except Exception:
        return None


def search_page(http: Http, kw: str, page: int):
    """Tiki đổi API tìm kiếm vài lần; thử lần lượt các kiểu gọi mà trang web dùng."""
    tries = [
        (LISTING_URL, {"limit": 40, "include": "advertisement", "aggregations": 2, "version": "home-persionalized",
                       "q": kw, "page": page}),
        (LISTING_URL_FALLBACK, {"limit": 40, "include": "advertisement", "aggregations": 2, "q": kw, "page": page}),
        (LISTING_URL_FALLBACK, {"limit": 40, "q": kw, "page": page}),
    ]
    for url, params in tries:
        data = _try_json(http, url, params)
        if data and data.get("data") is not None:
            return data.get("data") or []
    return None          # cả 3 kiểu đều bị từ chối


def search_products(http: Http, pages: int) -> dict[int, dict]:
    found: dict[int, dict] = {}
    for kw in KEYWORDS:
        for page in range(1, pages + 1):
            rows = search_page(http, kw, page)
            if rows is None:
                if not found:
                    log.error("Tiki không cho gọi API tìm kiếm từ script. Dùng cách dán link sản phẩm: --links tiki_links.txt")
                    return found
                break
            if not rows:
                break
            new = 0
            for p in rows:
                if p.get("id") and p["id"] not in found and is_locknlock(p):
                    found[p["id"]] = p
                    new += 1
            log.info("Từ khóa '%s' trang %d: +%d sản phẩm Lock&Lock (tổng %d)", kw, page, new, len(found))
            if new == 0 and page >= 2:
                break
    return found


def products_from_links(http: Http, path: str) -> dict[int, dict]:
    """Đọc file link sản phẩm Tiki (mỗi dòng 1 link, dạng ...-p123456.html?spid=789)."""
    found: dict[int, dict] = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = re.search(r"-p(\d+)\.html", line) or re.search(r"/p/(\d+)", line)
        if not m:
            continue
        pid = int(m.group(1))
        spid = re.search(r"spid=(\d+)", line)
        detail = http.get_json(PRODUCT_URL.format(pid=pid), {"spid": spid.group(1)} if spid else None) or {}
        if not detail:
            log.warning("Không đọc được sản phẩm %s", pid)
            continue
        p = {"id": pid, "name": detail.get("name"), "brand_name": (detail.get("brand") or {}).get("name"),
             "review_count": detail.get("review_count") or 0, "rating_average": detail.get("rating_average"),
             "seller_product_id": int(spid.group(1)) if spid else None}
        found[pid] = p
        log.info("Link: %s (%d đánh giá)", (p["name"] or "")[:50], p["review_count"])
    return found


def seller_of(http: Http, p: dict) -> tuple:
    detail = http.get_json(PRODUCT_URL.format(pid=p["id"])) or {}
    cs = detail.get("current_seller") or {}
    return cs.get("product_id") or p.get("seller_product_id"), cs.get("id") or p.get("seller_id"), (cs.get("name") or "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--pages", type=int, default=5, help="số trang tìm kiếm mỗi từ khóa (40 sản phẩm / trang)")
    ap.add_argument("--products", type=int, default=80, help="số sản phẩm tối đa sẽ cào review")
    ap.add_argument("--min-reviews", type=int, default=5, help="bỏ sản phẩm có ít hơn từng này đánh giá")
    ap.add_argument("--official-only", action="store_true", help="chỉ lấy sản phẩm của gian hàng Lock&Lock chính hãng")
    ap.add_argument("--links", default=None, help="file .txt chứa link sản phẩm Tiki (mỗi dòng 1 link), dùng khi tìm kiếm bị chặn")
    args = ap.parse_args()

    cfg = load_config(args.config)
    http = Http(cfg, {"Referer": "https://tiki.vn/"}, name="tiki")
    out_dir = cfg.get("output_dir", "data/raw")
    writer = JsonlWriter(f"{out_dir}/tiki_locknlock_reviews.jsonl")
    ckpt = Checkpoint(f"{out_dir}/.tiki_locknlock_done.txt")

    found = products_from_links(http, args.links) if args.links else search_products(http, args.pages)
    cands = sorted((p for p in found.values() if (p.get("review_count") or 0) >= args.min_reviews),
                   key=lambda p: -(p.get("review_count") or 0))
    log.info("Tìm được %d sản phẩm Lock&Lock, %d sản phẩm có >= %d đánh giá", len(found), len(cands), args.min_reviews)
    if not cands:
        log.error("Không có sản phẩm nào để cào. Hãy dán link sản phẩm vào tiki_links.txt rồi chạy: "
                  "python crawl_tiki_locknlock.py --links tiki_links.txt")
        return

    done = 0
    for p in cands:
        if done >= args.products:
            break
        if p["id"] in ckpt:
            done += 1
            continue
        spid, seller_id, shop = seller_of(http, p)
        if args.official_only and "lock" not in shop.lower():
            log.info("  bỏ qua (shop '%s' không phải gian hàng chính hãng): %s", shop, (p.get("name") or "")[:40])
            continue
        got: dict[str, dict] = {}
        for star, cap in PER_STAR_CAP.items():
            for r in fetch_reviews(http, p, spid, seller_id, star, cap):
                rec = to_record(r, p, 0, product_category(p.get("name")))   # Tiki gộp mọi hàng Lock&Lock vào 1 gian hàng -> tự chia theo tên
                if rec:
                    rec["shop"] = shop
                    got.setdefault(rec["review_id"], rec)
        rows = list(got.values())[:MAX_PER_PRODUCT]
        added = writer.write_many(rows)
        ckpt.add(p["id"])
        done += 1
        stars = {s: sum(1 for r in rows if r["rating"] == s) for s in range(1, 6)}
        log.info("(%d/%d) %s… +%d review %s | tổng %d", done, args.products, (p.get("name") or "")[:40], added, stars, len(writer))

    writer.close()
    log.info("Xong. Tổng review có nội dung: %d | số request: %d", len(writer), http.n_requests)
    log.info("Bước tiếp:  python select_800.py %s/tiki_locknlock_reviews.jsonl", out_dir)


if __name__ == "__main__":
    main()
