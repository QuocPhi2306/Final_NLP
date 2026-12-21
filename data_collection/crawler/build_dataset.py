"""Gộp dữ liệu thô -> làm sạch nhẹ -> lọc -> khử trùng -> lấy mẫu cân bằng để gán nhãn.

Đầu vào : data/raw/*.jsonl  (từ crawl_tiki.py, crawl_lazada.py)
Đầu ra  : data/processed/
    clean_pool.csv                 toàn bộ review hợp lệ sau lọc (giữ lại để bổ sung nếu thiếu)
    labeling_sample.csv            ~6.000 review cân bằng để gán nhãn (cột batch: pilot/main)
    labeling_sample_labelstudio.json   file import thẳng vào Label Studio
    crawl_report.md                bảng thống kê cho mục 3.1 / 3.4 của báo cáo

Lưu ý: ở bước này CHỈ làm sạch tối thiểu (NFC, khoảng trắng, che SĐT/email/URL).
Tiền xử lý thật (lowercase, teencode, tách từ, stopword...) nằm ở Chương 5 và
áp dụng SAU khi chia train/test.
"""
from __future__ import annotations

import argparse
import glob
import json
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

from common import load_config
from topic_hints import TOPICS, topic_hints

RE_URL = re.compile(r"https?://\S+|www\.\S+")
RE_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
RE_PHONE = re.compile(r"(?<!\d)(?:\+?84|0)(?:[\s.-]?\d){8,10}(?!\d)")
RE_WS = re.compile(r"\s+")
RE_REPEAT = re.compile(r"(.)\1{6,}")  # "aaaaaaa", "!!!!!!!!"
SPAM = re.compile(
    r"(đánh giá|review|cmt|comment).{0,15}(nhận|lấy|kiếm|để có) ?xu|nhận xu|lấy xu|săn xu|"
    r"đủ \d+ (ký tự|chữ)|cho đủ (chữ|ký tự)",
    re.IGNORECASE,
)


def clean_text(s: str) -> str:
    s = unicodedata.normalize("NFC", s or "")
    s = RE_URL.sub("<URL>", s)
    s = RE_EMAIL.sub("<EMAIL>", s)
    s = RE_PHONE.sub("<PHONE>", s)
    return RE_WS.sub(" ", s).strip()


def dedup_key(s: str) -> str:
    s = s.lower()
    return re.sub(r"[\W_]+", "", s)


def length_bucket(n: int) -> str:
    return "short" if n <= 15 else ("medium" if n <= 50 else "long")


def load_raw(raw_dir: str) -> pd.DataFrame:
    rows = []
    for fp in sorted(glob.glob(f"{raw_dir}/*.jsonl")):
        with open(fp, encoding="utf-8") as f:
            rows += [json.loads(l) for l in f if l.strip()]
    if not rows:
        raise SystemExit(f"Không có file .jsonl nào trong {raw_dir}. Hãy chạy crawler trước.")
    return pd.DataFrame(rows)


def filter_pool(df: pd.DataFrame, fc: dict, seed: int) -> tuple[pd.DataFrame, list[tuple[str, int]]]:
    funnel = [("Thô (có nội dung)", len(df))]
    df = df.copy()
    df["text"] = df["text"].astype(str).map(clean_text)
    df["n_words"] = df["text"].str.split().str.len()
    df["n_chars"] = df["text"].str.len()
    letters = df["text"].map(lambda s: sum(ch.isalpha() for ch in s))
    df["letter_ratio"] = letters / df["n_chars"].clip(lower=1)

    df = df[df["rating"].between(1, 5)]
    funnel.append(("Có số sao hợp lệ", len(df)))

    df = df[(df["n_words"] >= fc["min_words"]) & (df["n_chars"] >= fc["min_chars"])]
    funnel.append((f"Đủ dài (>= {fc['min_words']} từ, >= {fc['min_chars']} ký tự)", len(df)))

    df = df[df["n_words"] <= fc["max_words"]]
    funnel.append((f"Không quá dài (<= {fc['max_words']} từ)", len(df)))

    uniq_ratio = df["text"].map(lambda s: len(set(s.lower().split())) / max(1, len(s.split())))
    bad = (df["letter_ratio"] < fc["min_letter_ratio"]) | df["text"].map(lambda s: bool(RE_REPEAT.search(s))) | \
          ((df["n_words"] >= 10) & (uniq_ratio < 0.3)) | df["text"].map(lambda s: bool(SPAM.search(s)))
    df = df[~bad]
    funnel.append(("Bỏ rác / spam / ký tự lặp", len(df)))

    df["dkey"] = df["text"].map(dedup_key)
    df = df.sort_values("thank_count", ascending=False).drop_duplicates("dkey")
    funnel.append(("Khử trùng lặp (cùng nội dung)", len(df)))

    cap = fc["max_reviews_per_product"]
    df = df.sample(frac=1, random_state=seed).groupby("product_id", group_keys=False).head(cap)
    funnel.append((f"Giới hạn {cap} review / sản phẩm", len(df)))

    df["hints"] = df["text"].map(topic_hints)
    df["n_hints"] = df["hints"].str.len()
    df["len_bucket"] = df["n_words"].map(length_bucket)
    df["rating"] = df["rating"].astype(int)
    return df.drop(columns=["dkey"]).reset_index(drop=True), funnel


def _weights(df: pd.DataFrame, sc: dict) -> np.ndarray:
    """Trọng số quan trọng để phân bố sao & độ dài của mẫu tiến về tỉ lệ mục tiêu."""
    w = np.ones(len(df))
    for col, target in (("rating", sc["star_share"]), ("len_bucket", sc["length_share"])):
        freq = df[col].value_counts(normalize=True)
        w *= df[col].map(lambda v: target.get(v, 0) / max(freq.get(v, 1e-9), 1e-9)).to_numpy()
    return w


def sample_for_labeling(pool: pd.DataFrame, sc: dict) -> pd.DataFrame:
    rng = np.random.default_rng(sc["seed"])
    n_total = min(sc["n_total"], len(pool))
    cat_cap = int(sc["max_category_share"] * n_total)
    pool = pool.copy()
    pool["w"] = _weights(pool, sc)
    selected: list[int] = []
    sel_set: set[int] = set()

    def draw(cand: pd.DataFrame, k: int):
        if k <= 0 or cand.empty:
            return
        cat_count = pool.loc[selected, "category"].value_counts() if selected else pd.Series(dtype=int)
        # chia nhỏ để tôn trọng trần mỗi ngành hàng
        while k > 0:
            ok_cat = cand["category"].map(lambda c: cat_count.get(c, 0) < cat_cap)
            c = cand[ok_cat & ~cand.index.isin(list(sel_set))]
            if c.empty:
                return
            take = min(k, len(c), max(50, k // 4))
            p = c["w"].to_numpy() / c["w"].sum()
            idx = rng.choice(c.index.to_numpy(), size=take, replace=False, p=p)
            selected.extend(idx.tolist()); sel_set.update(idx.tolist())
            cat_count = pool.loc[selected, "category"].value_counts()
            k -= take

    # A. đảm bảo tối thiểu cho từng chủ đề, chủ đề hiếm làm trước
    has = {t: pool["hints"].map(lambda h, t=t: t in h) for t in TOPICS}
    for t in sorted(TOPICS, key=lambda t: has[t].sum()):
        cur = int(pool.loc[selected, "hints"].map(lambda h: t in h).sum()) if selected else 0
        draw(pool[has[t]], sc["min_per_topic_hint"] - cur)

    # B. review không khớp từ khóa nào (ứng viên "Khác" + ca khó cho mô hình)
    draw(pool[pool["n_hints"] == 0], int(sc["no_hint_share"] * n_total))

    # C. lấp đầy phần còn lại theo trọng số sao/độ dài
    draw(pool, n_total - len(selected))

    out = pool.loc[selected].drop(columns=["w"]).sample(frac=1, random_state=sc["seed"]).reset_index(drop=True)
    out.insert(0, "sample_id", [f"S{i:05d}" for i in range(1, len(out) + 1)])
    out.insert(1, "batch", ["pilot" if i < 200 else "main" for i in range(len(out))])
    return out


def pct(s: pd.Series) -> pd.Series:
    return (s * 100).round(1)


def write_report(raw, funnel, pool, sample, path: Path):
    L = ["# Báo cáo thu thập dữ liệu\n"]
    L.append("## 1. Theo nguồn (thô)\n")
    g = raw.groupby("source").agg(so_review=("review_id", "count"), so_san_pham=("product_id", "nunique"),
                                   so_nganh=("category", "nunique"))
    L.append(g.to_markdown() + "\n")
    if "created_date" in raw:
        d = raw[raw["source"] == "tiki"]["created_date"].dropna()
        if len(d):
            L.append(f"Khoảng thời gian review Tiki: {d.min()} → {d.max()}\n")

    L.append("## 2. Phễu lọc\n")
    f = pd.DataFrame(funnel, columns=["Bước", "Còn lại"])
    f["% so với thô"] = pct(f["Còn lại"] / f["Còn lại"].iloc[0])
    L.append(f.to_markdown(index=False) + "\n")

    def dist(col, order=None):
        a = pool[col].value_counts(normalize=True)
        b = sample[col].value_counts(normalize=True)
        t = pd.DataFrame({"Pool sạch (%)": pct(a), "Mẫu gán nhãn (%)": pct(b)}).fillna(0)
        return (t.reindex(order) if order else t.sort_values("Pool sạch (%)", ascending=False)).to_markdown()

    L.append("## 3. Phân bố số sao\n" + dist("rating", [1, 2, 3, 4, 5]) + "\n")
    L.append("## 4. Phân bố độ dài (số từ)\n" + dist("len_bucket", ["short", "medium", "long"]) + "\n")
    L.append(f"Số từ trung bình – pool: {pool['n_words'].mean():.1f}, mẫu: {sample['n_words'].mean():.1f}; "
             f"trung vị mẫu: {sample['n_words'].median():.0f}\n")
    L.append("## 5. Ngành hàng\n" + dist("category") + "\n")

    L.append("## 6. Độ phủ chủ đề GỢI Ý (từ khóa, không phải nhãn thật)\n")
    rows = []
    for t in TOPICS:
        rows.append({"Chủ đề": t, "Pool (số)": int(pool["hints"].map(lambda h: t in h).sum()),
                     "Mẫu (số)": int(sample["hints"].map(lambda h: t in h).sum())})
    rows.append({"Chủ đề": "(không khớp – ứng viên Khác)", "Pool (số)": int((pool["n_hints"] == 0).sum()),
                 "Mẫu (số)": int((sample["n_hints"] == 0).sum())})
    L.append(pd.DataFrame(rows).to_markdown(index=False) + "\n")
    multi = (sample["n_hints"] >= 2).mean()
    L.append(f"Tỉ lệ review khớp ≥ 2 chủ đề trong mẫu: **{multi*100:.1f}%** "
             "(ước lượng sơ bộ cho quyết định multi-class / multi-label; con số chính thức lấy từ đợt gán thử).\n")
    path.write_text("\n".join(L), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--raw-dir", default=None)
    ap.add_argument("--out-dir", default="data/processed")
    args = ap.parse_args()
    cfg = load_config(args.config)
    raw_dir = args.raw_dir or cfg.get("output_dir", "data/raw")
    out = Path(args.out_dir); out.mkdir(parents=True, exist_ok=True)

    raw = load_raw(raw_dir)
    pool, funnel = filter_pool(raw, cfg["filter"], cfg["sample"]["seed"])
    sample = sample_for_labeling(pool, cfg["sample"])

    keep = ["review_id", "source", "text", "rating", "n_words", "len_bucket", "category", "product_id",
            "product_name", "created_date", "hints"]
    pool[keep].assign(hints=pool["hints"].str.join("|")).to_csv(out / "clean_pool.csv", index=False, encoding="utf-8-sig")
    cols = ["sample_id", "batch"] + keep
    sample[cols].assign(hints=sample["hints"].str.join("|")).to_csv(out / "labeling_sample.csv", index=False, encoding="utf-8-sig")
    # Label Studio: chỉ đưa text + metadata cần thiết; KHÔNG đưa gợi ý chủ đề để tránh người gán bị dẫn dắt
    ls = [{"data": {"sample_id": r.sample_id, "batch": r.batch, "text": r.text, "rating": int(r.rating),
                    "source": r.source, "category": r.category}} for r in sample.itertuples()]
    (out / "labeling_sample_labelstudio.json").write_text(json.dumps(ls, ensure_ascii=False, indent=1), encoding="utf-8")
    write_report(raw, funnel, pool, sample, out / "crawl_report.md")

    print("\n".join(f"{a:45} {b:>7}" for a, b in funnel))
    print(f"{'Mẫu đưa đi gán nhãn':45} {len(sample):>7}")
    if len(sample) < cfg["sample"]["n_total"]:
        print("⚠ Pool sạch nhỏ hơn số mẫu cần – tăng products_per_category / thêm từ khóa rồi crawl tiếp.")
    print(f"Đã ghi: {out}/clean_pool.csv, labeling_sample.csv, labeling_sample_labelstudio.json, crawl_report.md")


if __name__ == "__main__":
    main()
