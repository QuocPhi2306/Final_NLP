"""Nhập review Shopee từ file HAR do CHÍNH trình duyệt của bạn lưu lại khi xem trang sản phẩm.

Script KHÔNG gửi request nào tới Shopee: nó chỉ đọc lại dữ liệu trình duyệt đã nhận
khi bạn lướt xem review như người dùng bình thường, rồi ghi ra cùng định dạng với
crawl_tiki.py / crawl_lazada.py -> build_dataset.py tự gộp vào.

Cách lấy file HAR (xem README_shopee.md):
  F12 -> Network -> lọc "rating" -> lướt các trang review -> chuột phải vào danh sách
  -> "Save all as HAR with content" -> lưu vào thư mục har_shopee/

Chạy:  python import_shopee_har.py har_shopee/ --category "Gia dụng"

CẢNH BÁO: file .har chứa cookie đăng nhập của bạn. Không gửi cho ai, không đưa lên
GitHub; xóa sau khi nhập xong. Script này không lưu cookie hay tên người viết review.
"""
from __future__ import annotations

import argparse
import base64
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from common import JsonlWriter

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
log = logging.getLogger("shopee_har")

URL_HINTS = ("get_ratings", "/ratings", "rating")


def first(d: dict, *keys, default=None):
    for k in keys:
        if isinstance(d, dict) and d.get(k) not in (None, ""):
            return d[k]
    return default


def find_rating_list(obj) -> list[dict]:
    """Tìm mảng review trong JSON, chịu được việc Shopee đổi cấu trúc nhẹ."""
    if isinstance(obj, dict):
        for k in ("ratings", "items", "list"):
            v = obj.get(k)
            if isinstance(v, list) and v and isinstance(v[0], dict) and any(
                x in v[0] for x in ("comment", "rating_star", "content")
            ):
                return v
        for v in obj.values():
            r = find_rating_list(v)
            if r:
                return r
    return []


def response_json(entry: dict):
    content = (entry.get("response") or {}).get("content") or {}
    text = content.get("text")
    if not text:
        return None
    if content.get("encoding") == "base64":
        text = base64.b64decode(text).decode("utf-8", "ignore")
    try:
        return json.loads(text)
    except ValueError:
        return None


def to_record(r: dict, category: str) -> dict | None:
    text = (first(r, "comment", "content", default="") or "").strip()
    rid = first(r, "cmtid", "comment_id", "id")
    if not text or rid is None:
        return None
    ts = first(r, "ctime", "create_time")
    created = datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat() if isinstance(ts, (int, float)) else None
    items = r.get("product_items") or []
    pname = first(items[0], "name", default=None) if items else None
    return {
        "review_id": f"shopee_{rid}",
        "source": "shopee",
        "text": text,
        "title": "",
        "rating": first(r, "rating_star", "rating"),
        "created_date": created,
        "has_image": bool(r.get("images")),
        "thank_count": first(r, "like_count", default=0),
        "product_id": f"shopee_{first(r, 'itemid', 'item_id', default='na')}",
        "product_name": pname,
        "category_id": None,
        "category": category,
        "product_rating_avg": None,
        "product_review_count": None,
        "crawled_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("har_dir", help="thư mục chứa các file .har")
    ap.add_argument("--category", default="shopee", help="ngành hàng/tên shop để ghi vào cột category")
    ap.add_argument("--out", default="data/raw/shopee_reviews.jsonl")
    args = ap.parse_args()

    files = sorted(Path(args.har_dir).glob("*.har"))
    if not files:
        raise SystemExit(f"Không thấy file .har nào trong {args.har_dir}")
    writer = JsonlWriter(args.out)
    n_entries = n_raw = 0
    for fp in files:
        har = json.loads(fp.read_text(encoding="utf-8", errors="ignore"))
        added = 0
        for e in (har.get("log") or {}).get("entries", []):
            url = (e.get("request") or {}).get("url", "")
            if "shopee" not in url or not any(h in url for h in URL_HINTS):
                continue
            data = response_json(e)
            rows = find_rating_list(data) if data else []
            if not rows:
                continue
            n_entries += 1
            n_raw += len(rows)
            added += writer.write_many(rec for r in rows if (rec := to_record(r, args.category)))
        log.info("%s: +%d review mới", fp.name, added)
    writer.close()
    if n_entries == 0:
        log.warning("Không tìm thấy response review nào. Kiểm tra: đã lướt tới phần đánh giá chưa, "
                    "và đã chọn 'Save all as HAR WITH CONTENT' chưa.")
    log.info("Đọc %d response, %d review thô -> tổng trong file: %d", n_entries, n_raw, len(writer))


if __name__ == "__main__":
    main()
