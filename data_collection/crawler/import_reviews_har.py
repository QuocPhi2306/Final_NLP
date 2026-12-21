"""Nhập review từ file HAR do CHÍNH trình duyệt của bạn lưu khi xem trang sản phẩm
(TikTok Shop, Shopee, hoặc sàn khác). Script KHÔNG gửi request nào tới sàn.

Vì mỗi sàn đặt tên trường khác nhau và hay đổi, script tự dò:
  - một danh sách các object có trường "chữ" (nội dung review) và trường "sao",
  - ưu tiên các tên trường hay gặp (comment, content, review_text, text, ...).

Bước 1 – xem thử (không ghi gì):
    python import_reviews_har.py har_tiktok --source tiktok --inspect
  -> in ra các URL có dữ liệu giống review và tên các trường tìm thấy.
     Gửi phần in ra (KHÔNG gửi file .har) cho người hỗ trợ nếu cần chỉnh.

Bước 2 – nhập thật:
    python import_reviews_har.py har_tiktok --source tiktok --category "TikTok - Gia dụng"
  -> ghi data/raw/<source>_reviews.jsonl, build_dataset.py tự gộp.

CẢNH BÁO: file .har chứa cookie đăng nhập. Không gửi cho ai, không đưa lên GitHub,
xóa sau khi nhập. Script không lưu cookie hay tên/ID người viết review.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from common import JsonlWriter

log = logging.getLogger("har")

URL_HINTS = {
    "tiktok": ("review", "rating", "comment"),
    "shopee": ("get_ratings", "rating"),
    "other": ("review", "rating", "comment", "danh-gia"),
}
TEXT_KEYS = ("review_text", "comment", "content", "text", "review_content", "reviewContent", "body")
STAR_KEYS = ("rating_star", "rating", "star", "stars", "score", "review_rating")
ID_KEYS = ("review_id", "cmtid", "comment_id", "id", "reviewRateId")
TIME_KEYS = ("review_timestamp", "create_time", "ctime", "created_at", "review_time", "timestamp")
ITEM_KEYS = ("product_id", "itemid", "item_id")


def first(d, keys):
    for k in keys:
        v = d.get(k)
        if v not in (None, "", []):
            return k, v
    return None, None


def looks_like_review(d) -> bool:
    if not isinstance(d, dict):
        return False
    k, v = first(d, TEXT_KEYS)
    return isinstance(v, str) and first(d, STAR_KEYS)[0] is not None


def find_review_lists(obj, path="$", out=None):
    """Trả về [(đường dẫn JSON, danh sách review)] tìm được ở mọi độ sâu."""
    out = [] if out is None else out
    if isinstance(obj, list):
        dicts = [x for x in obj if isinstance(x, dict)]
        if dicts and sum(looks_like_review(x) for x in dicts) >= max(1, len(dicts) // 2):
            out.append((path, dicts))
            return out
        for i, x in enumerate(obj[:50]):
            find_review_lists(x, f"{path}[{i}]", out)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            find_review_lists(v, f"{path}.{k}", out)
    return out


def response_json(entry):
    c = (entry.get("response") or {}).get("content") or {}
    t = c.get("text")
    if not t:
        return None
    if c.get("encoding") == "base64":
        t = base64.b64decode(t).decode("utf-8", "ignore")
    try:
        return json.loads(t)
    except ValueError:
        return None


def to_date(v):
    try:
        v = float(v)
        if v > 1e12:  # mili giây
            v /= 1000
        return datetime.fromtimestamp(v, tz=timezone.utc).date().isoformat()
    except (TypeError, ValueError, OSError):
        return str(v) if v else None


def to_record(r: dict, source: str, category: str):
    _, text = first(r, TEXT_KEYS)
    _, star = first(r, STAR_KEYS)
    if not isinstance(text, str) or not text.strip():
        return None
    try:
        star = int(round(float(star)))
    except (TypeError, ValueError):
        return None
    if star > 5:  # vài sàn dùng thang 10/100
        star = int(round(star / (20 if star > 10 else 2)))
    _, rid = first(r, ID_KEYS)
    if rid is None:  # không có id -> băm nội dung để vẫn khử trùng được
        rid = hashlib.md5(text.encode("utf-8")).hexdigest()[:16]
    _, ts = first(r, TIME_KEYS)
    _, item = first(r, ITEM_KEYS)
    return {
        "review_id": f"{source}_{rid}",
        "source": source,
        "text": text.strip(),
        "title": "",
        "rating": star,
        "created_date": to_date(ts),
        "has_image": bool(r.get("images") or r.get("review_images")),
        "thank_count": 0,
        "product_id": f"{source}_{item}" if item else None,
        "product_name": None,
        "category_id": None,
        "category": category,
        "product_rating_avg": None,
        "product_review_count": None,
        "crawled_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("har_dir")
    ap.add_argument("--source", default="tiktok", help="tiktok | shopee | tên khác")
    ap.add_argument("--category", default=None)
    ap.add_argument("--inspect", action="store_true", help="chỉ in cấu trúc tìm được, không ghi file")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    hints = URL_HINTS.get(args.source, URL_HINTS["other"])

    files = sorted(Path(args.har_dir).glob("*.har"))
    if not files:
        raise SystemExit(f"Không thấy file .har nào trong {args.har_dir}")
    writer = None if args.inspect else JsonlWriter(args.out or f"data/raw/{args.source}_reviews.jsonl")
    n_found = 0
    for fp in files:
        har = json.loads(fp.read_text(encoding="utf-8", errors="ignore"))
        for e in (har.get("log") or {}).get("entries", []):
            url = (e.get("request") or {}).get("url", "")
            if not any(h in url.lower() for h in hints):
                continue
            data = response_json(e)
            if data is None:
                continue
            for path, rows in find_review_lists(data):
                n_found += len(rows)
                if args.inspect:
                    sample = rows[0]
                    print(f"\nURL : {url.split('?')[0]}")
                    print(f"Chỗ : {path}  ({len(rows)} review)")
                    print(f"Trường: {sorted(sample.keys())}")
                    tk, tv = first(sample, TEXT_KEYS)
                    sk, sv = first(sample, STAR_KEYS)
                    print(f"Đọc được -> nội dung từ '{tk}': {str(tv)[:60]!r} | sao từ '{sk}': {sv}")
                else:
                    writer.write_many(rec for r in rows if (rec := to_record(r, args.source, args.category or args.source)))
    if n_found == 0:
        log.warning("Không thấy dữ liệu review nào. Kiểm tra: đã mở phần đánh giá chưa, đã lưu "
                    "'Save all as HAR WITH CONTENT' chưa, và sàn có hiện review trên bản web không.")
    if writer:
        writer.close()
        log.info("Tìm thấy %d review thô -> tổng trong %s: %d", n_found, writer.path, len(writer))
    else:
        print(f"\nTổng cộng {n_found} review thô. Nếu tên trường đúng, chạy lại không có --inspect.")


if __name__ == "__main__":
    main()
