"""Gộp file kết quả Label Studio của cả nhóm thành 1 bộ dữ liệu + tính độ đồng thuận (Kappa).

Đặt tất cả file export (JSON) vào 1 thư mục, ví dụ ket_qua/, đặt tên:
    ketqua_lazada_MinhTriet.json   ketqua_tiki_Phi.json
    ketqua_shopee1_HuynhThu.json   ketqua_shopee2_NguyenThu.json
    ketqua_chung_MinhTriet.json    ketqua_chung_Phi.json   ketqua_chung_HuynhThu.json   ketqua_chung_NguyenThu.json
Chạy:  python gom_ket_qua.py ket_qua
Kết quả (trong ket_qua/):
    du_lieu_gan_nhan.csv : mỗi dòng 1 review, có cột 0/1 cho 6 chủ đề (đa nhãn) + chủ đề chính + sàn + category
    do_dong_thuan.txt    : Kappa của bộ chung 50 review (đưa vào báo cáo)
"""
import json, sys, itertools
from pathlib import Path
import pandas as pd

# Category của Shopee (đặt theo gian hàng) -> 10 category của nhóm
CAT_MAP = {
    "Ấm đun nước siêu tốc": "Đồ điện gia dụng nhà bếp", "Nồi lẩu đa năng": "Đồ điện gia dụng nhà bếp",
    "Máy xay - ép": "Đồ điện gia dụng nhà bếp", "Nồi cơm điện": "Đồ điện gia dụng nhà bếp",
    "Bếp điện": "Đồ điện gia dụng nhà bếp", "Nồi nấu chậm đa năng": "Đồ điện gia dụng nhà bếp",
    "Suit": "Nồi chảo", "Baum": "Nồi chảo", "Handy": "Nồi chảo", "inox": "Nồi chảo",   # các dòng nồi chảo Lock&Lock
    "Bàn ủi": "Chăm sóc nhà cửa",
}


def norm_category(c):
    c = str(c or "").strip()
    if c.startswith("Shopee - "):
        c = c[len("Shopee - "):]
    return CAT_MAP.get(c, c) or "Khác"


TOPICS = ["Giao hàng", "Chất lượng sản phẩm", "Giá cả", "Đóng gói", "Chăm sóc khách hàng", "Khác"]
COLS = ["giao_hang", "chat_luong", "gia_ca", "dong_goi", "cskh", "khac"]


def read_export(path: Path) -> pd.DataFrame:
    rows = []
    for t in json.loads(path.read_text(encoding="utf-8")):
        anns = [a for a in t.get("annotations", []) if not a.get("was_cancelled")]
        if not anns:
            continue                                   # chưa gán
        res = {r["from_name"]: r["value"].get("choices", []) for r in anns[-1].get("result", []) if r.get("type") == "choices"}
        d = t["data"]
        san = path.stem.split("_")[1] if path.stem.count("_") >= 2 else path.stem     # ketqua_shopee1_HuynhThu -> shopee1
        rid = d.get("id") or d.get("review_id") or f"{san}_{t.get('id')}"            # file tự lọc có thể không có cột id
        row = {"id": f"{rid}", "source": d.get("source") or san, "category": norm_category(d.get("category")), "product": d.get("product") or d.get("product_name"),
               "rating": d.get("rating"), "text": d.get("text"), "nguoi_gan": path.stem.split("_")[-1],
               "loai_bo": bool(res.get("discard")), "chu_de_chinh": (res.get("main_topic") or [None])[0]}
        topics = res.get("topics", [])
        for name, col in zip(TOPICS, COLS):
            row[col] = int(name in topics)
        rows.append(row)
    return pd.DataFrame(rows)


def fleiss_kappa(counts):
    """counts: mảng (số mẫu × số lớp), mỗi ô = số người chọn lớp đó."""
    import numpy as np
    counts = np.asarray(counts, float)
    n = counts.sum(1)[0]
    p_j = counts.sum(0) / counts.sum()
    P_i = ((counts ** 2).sum(1) - n) / (n * (n - 1))
    P_bar, P_e = P_i.mean(), (p_j ** 2).sum()
    return (P_bar - P_e) / (1 - P_e) if P_e < 1 else 1.0


def main():
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "ket_qua")
    files = sorted(folder.glob("ketqua_*.json"))
    if not files:
        sys.exit(f"Không thấy file ketqua_*.json trong {folder}")
    main_parts, chung = [], []
    for f in files:
        df = read_export(f)
        print(f"{f.name:40s} {len(df):4d} review đã gán")
        (chung if "_chung_" in f.name else main_parts).append(df)

    if main_parts:
        data = pd.concat(main_parts, ignore_index=True).drop_duplicates("id", keep="last")
        n_bo = int(data["loai_bo"].sum())
        data = data[~data["loai_bo"]].drop(columns="loai_bo")
        data.to_csv(folder / "du_lieu_gan_nhan.csv", index=False, encoding="utf-8-sig")
        print(f"\nĐã lưu {folder/'du_lieu_gan_nhan.csv'}: {len(data)} review (bỏ {n_bo} review LOẠI BỎ)")
        print("Theo sàn:", data["source"].value_counts().to_dict())
        print("Số review có mỗi chủ đề:", {c: int(data[c].sum()) for c in COLS})
        print("Chủ đề chính:", data["chu_de_chinh"].value_counts().to_dict())
        print("Thiếu chủ đề chính:", int(data["chu_de_chinh"].isna().sum()), "review")

    lines = []
    if len(chung) >= 2:
        all_c = pd.concat(chung, ignore_index=True)
        ids = set.intersection(*[set(d["id"]) for d in chung])
        all_c = all_c[all_c["id"].isin(ids)]
        people = sorted(all_c["nguoi_gan"].unique())
        lines.append(f"Bộ chung: {len(ids)} review, {len(people)} người gán ({', '.join(people)})")
        lines.append("Fleiss' Kappa từng chủ đề (có / không có chủ đề đó):")
        for c in COLS:
            g = all_c.groupby("id")[c].agg(["sum", "count"])
            k = fleiss_kappa(pd.DataFrame({"co": g["sum"], "khong": g["count"] - g["sum"]}).values)
            lines.append(f"  {c:12s} {k:.3f}")
        m = all_c.dropna(subset=["chu_de_chinh"]).pivot_table(index="id", columns="chu_de_chinh", values="nguoi_gan",
                                                                aggfunc="count", fill_value=0)
        m = m[m.sum(axis=1) == len(people)]
        lines.append(f"Fleiss' Kappa chủ đề chính: {fleiss_kappa(m.values):.3f}")
        lines.append("Cách đọc: > 0.8 rất tốt, 0.6–0.8 tốt, 0.4–0.6 trung bình (cần thống nhất lại quy tắc), < 0.4 kém")
        dis = []
        for i, g in all_c.groupby("id"):
            if g[COLS].nunique().max() > 1 or g["chu_de_chinh"].nunique() > 1:
                dis.append(i)
        lines.append(f"Số review gán KHÁC NHAU giữa các người: {len(dis)} -> xem file review_bat_dong.csv")
        all_c[all_c["id"].isin(dis)].sort_values(["id", "nguoi_gan"])[["id", "nguoi_gan", "text"] + COLS + ["chu_de_chinh"]] \
            .to_csv(folder / "review_bat_dong.csv", index=False, encoding="utf-8-sig")
        (folder / "do_dong_thuan.txt").write_text("\n".join(lines), encoding="utf-8")
        print("\n" + "\n".join(lines))


if __name__ == "__main__":
    main()
