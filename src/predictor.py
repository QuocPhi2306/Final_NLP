"""Chương 8 – Bộ dự đoán dùng cho ứng dụng.

Nạp PhoBERT đã fine-tune và mô hình được chọn trong models/model_card.json,
xử lý văn bản mới bằng ĐÚNG các hàm tiền xử lý lúc huấn luyện rồi dự đoán 5 chủ đề.
"""
from __future__ import annotations

import joblib
import numpy as np
import pandas as pd

from .config import LABEL_NAMES, LABELS, Config
from .evaluate import decide
from .preprocess import preprocess_many
from .utils import get_device, load_json


class TopicPredictor:
    def __init__(self, cfg: Config | None = None, model_key: str | None = None):
        from .ml_models import ML_SPECS
        from .phobert_model import PhoBERTMultiLabel, load_tokenizer

        self.cfg = cfg or Config()
        card = load_json(self.cfg.model_card)
        self.key = model_key or card["best_model"]
        self.threshold = card["threshold"]
        self.max_len = card["max_len"]
        self.lowercase = card["lowercase"]
        self.device = get_device()
        self.tokenizer = load_tokenizer(self.cfg.phobert_dir)
        self.model = PhoBERTMultiLabel.load(self.cfg.phobert_dir, len(LABELS)).to(self.device).eval()
        self.ml, self.kind = None, None
        if self.key != "phobert":
            self.ml = joblib.load(self.cfg.ml_dir / f"{self.key}.joblib")
            self.kind = ML_SPECS[self.key][2]

    def predict_proba(self, texts: list[str]) -> np.ndarray:
        from .ml_models import get_probs
        from .phobert_model import make_loader, run_inference

        seg = preprocess_many(texts, lowercase=self.lowercase)
        loader = make_loader(seg, None, self.tokenizer, self.max_len, 32, shuffle=False)
        probs, emb = run_inference(self.model, loader, self.device)
        return probs if self.ml is None else get_probs(self.ml, emb, self.kind)

    def predict(self, texts: list[str]) -> pd.DataFrame:
        """Bảng kết quả: chủ đề dự đoán, cột 0/1 và xác suất cho từng nhãn."""
        texts = [str(t) for t in texts]
        probs = self.predict_proba(texts)
        pred = decide(probs, self.threshold)
        names = np.array([LABEL_NAMES[l] for l in LABELS])
        out = pd.DataFrame({"text": texts, "chu_de_du_doan": [", ".join(names[r == 1]) for r in pred]})
        for j, lab in enumerate(LABELS):
            out[lab] = pred[:, j]
        for j, lab in enumerate(LABELS):
            out[f"p_{lab}"] = probs[:, j].round(4)
        return out


def topic_share(result: pd.DataFrame, by: str) -> pd.DataFrame:
    """Tỉ lệ (%) review nhắc tới mỗi chủ đề, theo một cột nhóm (category hoặc source)."""
    share = result.groupby(by)[LABELS].mean().mul(100).round(1)
    share.insert(0, "so_review", result.groupby(by).size())
    return share.rename(columns=LABEL_NAMES).reset_index()
