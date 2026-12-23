"""Cấu hình chung cho toàn bộ pipeline (đường dẫn, nhãn, siêu tham số).

Mọi bước (tiền xử lý, fine-tune, học máy, đánh giá, ứng dụng) đọc cùng một Config
để đảm bảo các mô hình được so sánh trong cùng điều kiện.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# 5 nhãn chủ đề dùng trong bài toán đa nhãn (bỏ nhãn "Khác" vì chỉ có 21 review)
LABELS = ["giao_hang", "chat_luong", "gia_ca", "dong_goi", "cskh"]
LABEL_NAMES = {
    "giao_hang": "Giao hàng",
    "chat_luong": "Chất lượng sản phẩm",
    "gia_ca": "Giá cả",
    "dong_goi": "Đóng gói",
    "cskh": "Chăm sóc khách hàng",
}

# Tên hiển thị của 4 mô hình được so sánh
MODEL_DISPLAY = {
    "lr": "Logistic Regression",
    "svm": "SVM (LinearSVC)",
    "lgbm": "LightGBM",
    "phobert": "PhoBERT (học sâu)",
}


@dataclass
class Config:
    # --- Đường dẫn ---
    raw_data: Path = ROOT / "data" / "raw" / "du_lieu_gan_nhan.csv"
    processed_data: Path = ROOT / "data" / "processed" / "reviews_processed.csv"
    model_dir: Path = ROOT / "models"
    results_dir: Path = ROOT / "results"

    # --- Tiền xử lý & chia dữ liệu ---
    lowercase: bool = True
    test_size: float = 0.15
    val_size: float = 0.15
    seed: int = 42

    # --- PhoBERT ---
    model_name: str = "vinai/phobert-base-v2"
    max_len: int = 128        # lần chạy trong báo cáo: 128 token (GPU 4GB), 2,43% review bị cắt
    batch_size: int = 8       # vừa bộ nhớ GPU RTX 3050 4GB
    epochs: int = 5
    lr: float = 2e-5
    weight_decay: float = 0.01
    warmup_ratio: float = 0.1
    patience: int = 2          # dừng sớm nếu Macro-F1 trên val không tăng sau 2 epoch
    dropout: float = 0.1
    max_pos_weight: float = 10.0

    # --- Quy tắc dự đoán (áp dụng giống nhau cho cả 4 mô hình) ---
    threshold: float = 0.5

    # --- Thư mục con (suy ra từ các đường dẫn trên) ---
    @property
    def phobert_dir(self) -> Path:
        return self.model_dir / "phobert_finetuned"

    @property
    def emb_dir(self) -> Path:
        return self.model_dir / "embeddings"

    @property
    def ml_dir(self) -> Path:
        return self.model_dir / "ml"

    @property
    def fig_dir(self) -> Path:
        return self.results_dir / "figures"

    @property
    def table_dir(self) -> Path:
        return self.results_dir / "tables"

    @property
    def model_card(self) -> Path:
        return self.model_dir / "model_card.json"

    def make_dirs(self) -> None:
        for d in [self.processed_data.parent, self.phobert_dir, self.emb_dir,
                  self.ml_dir, self.fig_dir, self.table_dir]:
            d.mkdir(parents=True, exist_ok=True)
