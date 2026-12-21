"""Chương 6.3 – Ba mô hình học máy trên embedding PhoBERT đã fine-tune.

Cả 3 dùng OneVsRestClassifier (mỗi nhãn một bộ phân loại nhị phân) và cân bằng lớp
(class_weight="balanced"; với LightGBM tương đương scale_pos_weight cho từng nhãn).
Tham số được chọn theo Macro-F1 trên tập val; tập test không tham gia chọn mô hình.
"""
from __future__ import annotations

import time

import numpy as np
from lightgbm import LGBMClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import ParameterGrid
from sklearn.multiclass import OneVsRestClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import LinearSVC

from .evaluate import compute_metrics, decide
from .utils import sigmoid


def build_lr(C: float, seed: int):
    return make_pipeline(StandardScaler(), OneVsRestClassifier(
        LogisticRegression(C=C, class_weight="balanced", max_iter=3000, random_state=seed)))


def build_svm(C: float, seed: int):
    return make_pipeline(StandardScaler(), OneVsRestClassifier(
        LinearSVC(C=C, class_weight="balanced", max_iter=20000, random_state=seed)))


def build_lgbm(n_estimators: int, num_leaves: int, learning_rate: float, seed: int):
    return OneVsRestClassifier(LGBMClassifier(
        n_estimators=n_estimators, num_leaves=num_leaves, learning_rate=learning_rate,
        class_weight="balanced", subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
        random_state=seed, verbose=-1))


# key -> (hàm dựng, lưới tham số, kiểu điểm)
ML_SPECS = {
    "lr": (build_lr, {"C": [0.01, 0.1, 1.0, 10.0]}, "proba"),
    "svm": (build_svm, {"C": [0.001, 0.01, 0.1, 1.0]}, "decision"),
    "lgbm": (build_lgbm, {"n_estimators": [200, 400], "num_leaves": [15, 31],
                          "learning_rate": [0.05, 0.1]}, "proba"),
}


def get_probs(model, X: np.ndarray, kind: str) -> np.ndarray:
    """Đưa điểm của mọi mô hình về thang [0, 1] để dùng chung ngưỡng 0.5.
    SVM không có xác suất: dùng sigmoid(decision_function), nên ngưỡng 0.5 <=> decision = 0."""
    if kind == "proba":
        return model.predict_proba(X)
    return sigmoid(model.decision_function(X))


def tune_and_fit(key: str, Xtr, Ytr, Xva, Yva, threshold: float, seed: int):
    """Thử mọi tổ hợp trong lưới, giữ mô hình có Macro-F1 cao nhất trên val."""
    build, grid, kind = ML_SPECS[key]
    trials, best = [], None
    for params in ParameterGrid(grid):
        t0 = time.time()
        model = build(**params, seed=seed).fit(Xtr, Ytr)
        fit_time = time.time() - t0
        f1 = compute_metrics(Yva, decide(get_probs(model, Xva, kind), threshold))["macro_f1"]
        trials.append({"model": key, **params, "val_macro_f1": round(f1, 4), "fit_time_s": round(fit_time, 2)})
        print(f"  {key} {params}: val Macro-F1={f1:.4f}")
        if best is None or f1 > best["f1"]:
            best = {"f1": f1, "model": model, "params": params, "fit_time": fit_time}
    return best, trials, kind
