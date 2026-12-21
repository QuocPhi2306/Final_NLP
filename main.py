"""Điểm chạy duy nhất của dự án.

Ví dụ:
    python main.py preprocess          # Chương 5 + chia dữ liệu (mục 3.4)
    python main.py train-phobert       # 6.1–6.2: fine-tune PhoBERT (cần GPU)
    python main.py embed               # 6.1: trích embedding chung
    python main.py train-ml            # 6.3: LR, SVM, LightGBM
    python main.py evaluate            # Chương 7
    python main.py extra               # 7.6 (tùy chọn)
    python main.py multi-seed --seeds 42 43 44 45 46   # lặp lại với nhiều seed (tùy chọn)
    python main.py all                 # chạy lần lượt preprocess -> evaluate
    python main.py predict "giao hàng nhanh, hộp bị móp"
"""
from __future__ import annotations

import argparse

from src import pipeline
from src.config import Config

STEPS = {
    "preprocess": pipeline.step_preprocess,
    "train-phobert": pipeline.step_train_phobert,
    "embed": pipeline.step_embed,
    "train-ml": pipeline.step_train_ml,
    "evaluate": pipeline.step_evaluate,
    "extra": pipeline.step_extra,
}
ALL = ["preprocess", "train-phobert", "embed", "train-ml", "evaluate"]


def main() -> None:
    p = argparse.ArgumentParser(description="Phân loại chủ đề review Lock&Lock (PhoBERT + LR/SVM/LightGBM)")
    p.add_argument("step", choices=[*STEPS, "all", "multi-seed", "predict"])
    p.add_argument("texts", nargs="*", help="review cần dự đoán (chỉ dùng với 'predict')")
    p.add_argument("--model-name", help="mô hình nền, mặc định vinai/phobert-base-v2")
    p.add_argument("--epochs", type=int)
    p.add_argument("--batch-size", type=int)
    p.add_argument("--max-len", type=int)
    p.add_argument("--model", choices=["lr", "svm", "lgbm", "phobert"],
                   help="với 'predict': chọn mô hình (mặc định: mô hình tốt nhất trong model_card.json)")
    p.add_argument("--seeds", type=int, nargs="+", default=[42, 43, 44, 45, 46],
                   help="với 'multi-seed': các seed huấn luyện (cách chia dữ liệu giữ nguyên)")
    args = p.parse_args()

    cfg = Config()
    for arg, field in [("model_name", "model_name"), ("epochs", "epochs"),
                       ("batch_size", "batch_size"), ("max_len", "max_len")]:
        if getattr(args, arg) is not None:
            setattr(cfg, field, getattr(args, arg))
    cfg.make_dirs()

    if args.step == "predict":
        from src.predictor import TopicPredictor
        import pandas as pd
        pd.set_option("display.max_colwidth", 80)
        print(TopicPredictor(cfg, args.model).predict(args.texts or ["Giao hàng nhanh nhưng hộp bị móp"]))
        return
    if args.step == "multi-seed":
        pipeline.step_multi_seed(cfg, args.seeds)
        return
    for name in (ALL if args.step == "all" else [args.step]):
        print(f"\n===== {name} =====")
        STEPS[name](cfg)


if __name__ == "__main__":
    main()