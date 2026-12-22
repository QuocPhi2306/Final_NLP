"""Tạo app/assets/test_metrics.json: kết quả 4 mô hình trên tập TEST của nhóm, dùng cho trang "So sánh mô hình".

Chạy trong repo nghiên cứu của nhóm (thư mục có src/, models/, data/processed/):
    python scripts/make_test_metrics.py
    python scripts/make_test_metrics.py --root D:/nlp-project --out app/assets/test_metrics.json

Không tính lại mô hình. Script đọc đúng những gì bước `evaluate` của nhóm đọc:
    - data/processed/reviews_processed.csv (cột split = test/val và 5 cột nhãn)
    - models/embeddings/probs_{lr,svm,lgbm,phobert}_{test,val}.npy (xác suất đã lưu lúc huấn luyện)
    - models/model_card.json (ngưỡng, mô hình tốt nhất theo val)
rồi tính chỉ số bằng chính hàm `compute_metrics` và `decide` của src/evaluate.py (ngưỡng 0,5 và quy tắc 6.4),
nên số liệu trùng bảng 7.4 và 7.5 của báo cáo. Chạy lại script sau mỗi lần huấn luyện lại.
"""
import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha8(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:8]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=str(ROOT), help="thư mục gốc repo của nhóm (mặc định: thư mục cha của scripts/)")
    ap.add_argument("--out", default=None, help="file JSON đầu ra (mặc định: <root>/app/assets/test_metrics.json)")
    args = ap.parse_args()
    root = Path(args.root).resolve()
    sys.path.insert(0, str(root))
    import numpy as np
    from src.config import Config, LABELS, MODEL_DISPLAY
    from src.data import get_split, load_processed
    from src.evaluate import compute_metrics, decide

    cfg = Config()
    if Path(cfg.model_dir).resolve() != (root / "models").resolve():
        raise SystemExit(f"Config.model_dir trỏ tới {cfg.model_dir}, không phải {root / 'models'}. Chạy script trong đúng repo.")
    df = load_processed(cfg)
    _, _, Y_test = get_split(df, "test")
    _, _, Y_val = get_split(df, "val")
    keys = list(MODEL_DISPLAY)

    sources, models = {}, {}
    for key in keys:
        paths = {s: cfg.emb_dir / f"probs_{key}_{s}.npy" for s in ("test", "val")}
        for s, p in paths.items():
            if not p.is_file():
                raise SystemExit(f"Thiếu {p}. Cần chạy huấn luyện và đánh giá trước (python main.py ...).")
        P_test, P_val = np.load(paths["test"]), np.load(paths["val"])
        if P_test.shape != Y_test.shape or P_val.shape != Y_val.shape:
            raise SystemExit(f"{key}: kích thước xác suất {P_test.shape}/{P_val.shape} không khớp nhãn {Y_test.shape}/{Y_val.shape}")
        m = compute_metrics(Y_test, decide(P_test, cfg.threshold))
        val_f1 = compute_metrics(Y_val, decide(P_val, cfg.threshold))["macro_f1"]
        models[key] = {
            "display": MODEL_DISPLAY[key],
            "macro_f1": float(m["macro_f1"]), "micro_f1": float(m["micro_f1"]),
            "macro_precision": float(m["macro_precision"]), "macro_recall": float(m["macro_recall"]),
            "hamming_loss": float(m["hamming_loss"]), "subset_accuracy": float(m["subset_accuracy"]),
            "val_macro_f1": float(val_f1),
            "f1": {lab: float(m[f"f1_{lab}"]) for lab in LABELS},
        }
        sources[f"probs_{key}_test.npy"] = sha8(paths["test"])

    card_path = Path(cfg.model_card)
    card = json.loads(card_path.read_text(encoding="utf-8")) if card_path.is_file() else {}
    best_by_val = max(keys, key=lambda k: models[k]["val_macro_f1"])
    if card.get("best_model") and card["best_model"] != best_by_val:
        print(f"CẢNH BÁO: model_card.json ghi best_model={card['best_model']} nhưng val Macro-F1 cao nhất là {best_by_val}.")
    for k in keys:   # đối chiếu với model_card (test_macro_f1 lưu lúc huấn luyện)
        ref = (card.get("test_macro_f1") or {}).get(k)
        if ref is not None and abs(ref - models[k]["macro_f1"]) > 1e-4:
            raise SystemExit(f"{k}: Macro-F1 tính lại {models[k]['macro_f1']:.5f} khác model_card {ref:.5f}. Kiểm tra file probs_*_test.npy.")
    sources[Path(cfg.processed_data).name] = sha8(Path(cfg.processed_data))

    out = {
        "meta": {
            "n_test": int(len(Y_test)), "n_val": int(len(Y_val)),
            "threshold": float(cfg.threshold), "rule": "6.4", "seed": int(cfg.seed),
            "labels": list(LABELS), "support": {lab: int(Y_test[:, j].sum()) for j, lab in enumerate(LABELS)},
            "best_by_val": best_by_val, "model_card_best": card.get("best_model"),
            "generated": dt.date.today().isoformat(), "sources": sources,
            "note": "Số liệu tính bằng src/evaluate.compute_metrics trên xác suất đã lưu; không phải kết quả của chế độ mock.",
        },
        "models": models,
    }
    target = Path(args.out) if args.out else root / "app" / "assets" / "test_metrics.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Đã ghi {target}  (n_test={out['meta']['n_test']}, ngưỡng {cfg.threshold}, seed {cfg.seed})")
    for k in keys:
        mk = models[k]
        print(f"  {mk['display']:<22} Macro-F1 {mk['macro_f1']:.4f}  Micro-F1 {mk['micro_f1']:.4f}  "
              f"P {mk['macro_precision']:.4f}  R {mk['macro_recall']:.4f}  Val {mk['val_macro_f1']:.4f}")


if __name__ == "__main__":
    main()
