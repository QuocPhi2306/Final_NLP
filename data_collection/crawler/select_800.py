"""Lọc file lazada_reviews.jsonl còn ~800 review: đủ 5 mức sao, cân bằng tích cực / tiêu cực,
phủ đủ các chủ đề (theo từ khóa gợi ý), không lặp sản phẩm quá nhiều, đa dạng độ dài.
Chạy: python select_800.py <file_cua_san>.jsonl  (lazada / tiki / shopee)   (đặt trong thư mục crawler)"""
import sys, json
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
from build_dataset import filter_pool

import argparse
_ap = argparse.ArgumentParser()
_ap.add_argument("src")
_ap.add_argument("--n", type=int, default=800, help="số review cần lấy (mặc định 800)")
_ap.add_argument("--ten", default=None, help="tên bộ dữ liệu, dùng làm tiền tố id và tên file (vd shopee1)")
_ap.add_argument("--per-product", type=int, default=None, help="tối đa review / sản phẩm (mặc định tự tính theo số sản phẩm)")
_args = _ap.parse_args()
SRC = _args.src
N = _args.n
_k = N / 800                                                   # tỉ lệ so với cấu hình gốc 800 review
STAR_Q = {s: round(v * _k) for s, v in {1: 170, 2: 150, 3: 160, 4: 140, 5: 180}.items()}          # 1–2 sao = 320 tiêu cực, 4–5 sao = 320 tích cực, 3 sao = 160
TOPIC_MIN = {t: round(v * _k) for t, v in {"cskh": 110, "gia_ca": 110, "dong_goi": 110, "giao_hang": 110, "chat_luong": 150, "khac": 70}.items()}
LEN_SHARE = {"short": 0.30, "medium": 0.50, "long": 0.20}
PER_PRODUCT = None   # tự tính bên dưới
SEED = 42
rng = np.random.default_rng(SEED)

raw = pd.read_json(SRC, lines=True)
fc = dict(min_words=4, max_words=200, min_chars=15, min_letter_ratio=0.5, max_reviews_per_product=10**6)
pool, funnel = filter_pool(raw, fc, SEED)
if PER_PRODUCT is None:
    PER_PRODUCT = _args.per_product or max(12, int(1.5 * N / pool["product_id"].nunique()))   # ít sản phẩm (Tiki) -> nới giới hạn
print("Giới hạn review / sản phẩm:", PER_PRODUCT)
from product_category import product_category
pool["category"] = pool["product_name"].map(product_category)     # 10 category của nhóm
pool["topics"] = pool["hints"].map(lambda h: list(h) if len(h) else ["khac"])
print("Sau làm sạch:", len(pool)); print(pool["rating"].value_counts().sort_index().to_dict())

# Quota sao: nếu 1 mức không đủ review thì chuyển phần thiếu sang mức cùng phía (tiêu cực / tích cực)
avail = pool["rating"].value_counts().to_dict()
q = {s: min(v, avail.get(s, 0)) for s, v in STAR_Q.items()}
for a, b in [(2, 1), (1, 2), (4, 5), (5, 4), (3, 4)]:
    short = STAR_Q[a] - q[a]
    if short > 0: q[b] = min(avail.get(b, 0), q[b] + short)

sel, used_prod = [], {}
taken = set()
def ok(r):  return r.Index not in taken and used_prod.get(r.product_id, 0) < PER_PRODUCT and q_left[r.rating] > 0
def take(r):
    sel.append(r.Index); taken.add(r.Index); q_left[r.rating] -= 1
    used_prod[r.product_id] = used_prod.get(r.product_id, 0) + 1

q_left = dict(q)
cnt = lambda t: sum(t in pool.at[i, "topics"] for i in sel)
pool["w_len"] = pool["len_bucket"].map(lambda b: LEN_SHARE[b] / pool["len_bucket"].value_counts(normalize=True)[b])
# 1) Đảm bảo tối thiểu mỗi chủ đề, chủ đề hiếm làm trước; ưu tiên review nhiều chủ đề (phủ được nhiều nhãn)
order = sorted(TOPIC_MIN, key=lambda t: pool["topics"].map(lambda x: t in x).sum())
for t in order:
    cand = pool[pool["topics"].map(lambda x: t in x)]
    cand = cand.assign(_r=rng.random(len(cand)) ** (1 / cand["w_len"]), _k=cand["topics"].str.len())
    cand = cand.sort_values(["_k", "_r"], ascending=False)
    for r in cand.itertuples():
        if cnt(t) >= TOPIC_MIN[t]: break
        if ok(r): take(r)
# 2) Lấp phần còn lại của từng mức sao, theo trọng số độ dài
for s in q_left:
    cand = pool[pool["rating"] == s]
    cand = cand.assign(_r=rng.random(len(cand)) ** (1 / cand["w_len"])).sort_values("_r", ascending=False)
    for r in cand.itertuples():
        if q_left[s] <= 0: break
        if ok(r): take(r)

# 3) Thiếu (do giới hạn / sản phẩm) thì bù từ mức sao cùng phía, nới giới hạn sản phẩm thêm 3
PER_PRODUCT += 3
for s, backup in [(2, 2), (2, 1), (1, 1), (4, 4), (5, 5), (3, 3)]:
    need = STAR_Q[s] - sum(pool.at[i, "rating"] == s for i in sel)
    if need <= 0 or len(sel) >= N: continue
    q_left[backup] = min(need, N - len(sel))
    cand = pool[pool["rating"] == backup]
    cand = cand.assign(_r=rng.random(len(cand)) ** (1 / cand["w_len"])).sort_values("_r", ascending=False)
    for r in cand.itertuples():
        if q_left[backup] <= 0: break
        if ok(r): take(r)

out = pool.loc[sel].sample(frac=1, random_state=SEED).reset_index(drop=True)
out["cam_xuc_theo_sao"] = out["rating"].map(lambda s: "tieu_cuc" if s <= 2 else ("trung_tinh" if s == 3 else "tich_cuc"))
SRC_NAME = _args.ten or str(out["source"].mode()[0])             # lazada / tiki / shopee1 / shopee2
_prefix = SRC_NAME[:2].upper() + "".join(ch for ch in SRC_NAME if ch.isdigit())   # shopee1 -> SH1, khác bộ thì khác id
out.insert(0, "id", [f"{_prefix}{i+1:04d}" for i in range(len(out))])
cols = ["id", "review_id", "source", "rating", "cam_xuc_theo_sao", "text", "n_words", "product_id", "product_name", "category", "created_date"]
out[cols].to_csv(f"{SRC_NAME}_{N}_gan_nhan.csv", index=False, encoding="utf-8-sig")
# file kiểm tra (có cột chủ đề GỢI Ý theo từ khóa) – KHÔNG đưa cột này cho người gán để tránh dẫn dắt
out[cols + ["topics"]].assign(topics=out["topics"].str.join("|")).to_csv(f"{SRC_NAME}_{N}_kiem_tra.csv", index=False, encoding="utf-8-sig")
tasks = [{"data": {"id": r.id, "text": r.text, "rating": int(r.rating), "source": r.source, "product": r.product_name}} for r in out.itertuples()]
Path(f"{SRC_NAME}_{N}_labelstudio.json").write_text(json.dumps(tasks, ensure_ascii=False, indent=1), encoding="utf-8")

print("\nSố review:", len(out), "| số sản phẩm:", out["product_id"].nunique(), "| tối đa / sản phẩm:", out["product_id"].value_counts().max())
print("Sao:", out["rating"].value_counts().sort_index().to_dict())
print("Cảm xúc theo sao:", out["cam_xuc_theo_sao"].value_counts().to_dict())
print("Độ dài:", out["len_bucket"].value_counts().to_dict())
print("Chủ đề gợi ý (1 review có thể nhiều chủ đề):", {t: int(out["topics"].map(lambda x: t in x).sum()) for t in TOPIC_MIN})
print("Review nhiều chủ đề:", int((out["topics"].str.len() > 1).sum()))
print("\nChủ đề x cảm xúc:")
ex = out.explode("topics").reset_index(drop=True); print(pd.crosstab(ex["topics"], ex["cam_xuc_theo_sao"]))
