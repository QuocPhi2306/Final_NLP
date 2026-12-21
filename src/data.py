"""Đọc dữ liệu đã gán nhãn, tiền xử lý hàng loạt và chia train/val/test (mục 3.4 và Chương 5)."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

from .config import LABELS, Config
from .preprocess import clean_text, segment

REQUIRED_COLS = ["id", "source", "category", "text", "chu_de_chinh", *LABELS]


def load_labeled(path) -> pd.DataFrame:
    """Đọc file du_lieu_gan_nhan.csv và bỏ các review chỉ mang nhãn 'Khác'."""
    df = pd.read_csv(path)
    missing = [c for c in REQUIRED_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"Thiếu cột: {missing}")
    df[LABELS] = df[LABELS].astype(int)
    only_other = df[LABELS].sum(axis=1) == 0
    print(f"Đọc {len(df)} review; bỏ {only_other.sum()} review chỉ có nhãn 'Khác'.")
    return df.loc[~only_other].reset_index(drop=True)


def apply_preprocessing(df: pd.DataFrame, cfg: Config) -> tuple[pd.DataFrame, dict]:
    """Thêm cột text_clean (5.1) và text_seg (5.2); xóa review rỗng hoặc trùng nội dung."""
    df = df.copy()
    df["text_clean"] = [clean_text(t, cfg.lowercase) for t in df["text"]]
    n0 = len(df)
    df = df[df["text_clean"].str.len() > 0]
    n_empty = n0 - len(df)
    n1 = len(df)
    df = df.drop_duplicates(subset="text_clean", keep="first")
    n_dup = n1 - len(df)
    print(f"Xóa {n_empty} review rỗng, {n_dup} review trùng nội dung sau làm sạch.")
    print("Đang tách từ bằng underthesea ...")
    df["text_seg"] = [segment(t) for t in df["text_clean"]]
    return df.reset_index(drop=True), {"removed_empty": n_empty, "removed_duplicates": n_dup, "remaining": len(df)}


def split_data(df: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    """Chia 70/15/15, phân tầng theo sàn; ghi kết quả vào cột 'split'."""
    idx = np.arange(len(df))
    idx_trval, idx_test = train_test_split(
        idx, test_size=cfg.test_size, stratify=df["source"], random_state=cfg.seed)
    val_ratio = cfg.val_size / (1 - cfg.test_size)
    idx_train, idx_val = train_test_split(
        idx_trval, test_size=val_ratio, stratify=df["source"].iloc[idx_trval], random_state=cfg.seed)
    df = df.copy()
    df["split"] = ""
    df.loc[idx_train, "split"] = "train"
    df.loc[idx_val, "split"] = "val"
    df.loc[idx_test, "split"] = "test"
    return df


def load_processed(cfg: Config) -> pd.DataFrame:
    if not cfg.processed_data.exists():
        raise FileNotFoundError("Chưa có dữ liệu đã xử lý. Chạy: python main.py preprocess")
    return pd.read_csv(cfg.processed_data)


def get_split(df: pd.DataFrame, name: str) -> tuple[pd.DataFrame, list[str], np.ndarray]:
    """Trả về (bảng con, danh sách văn bản đã tách từ, ma trận nhãn 0/1)."""
    part = df[df["split"] == name].reset_index(drop=True)
    return part, part["text_seg"].fillna("").tolist(), part[LABELS].to_numpy(dtype=int)
