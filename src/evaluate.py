"""Chương 6.4 và 7 – Quy tắc dự đoán, chỉ số đánh giá và biểu đồ."""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score, hamming_loss, multilabel_confusion_matrix, precision_score, recall_score

from .config import LABEL_NAMES, LABELS


# ---------------------------------------------------------------------------
# 6.4 Quy tắc dự đoán
# ---------------------------------------------------------------------------
def decide(probs: np.ndarray, threshold: float = 0.5) -> np.ndarray:
    """Nhãn = 1 nếu xác suất >= ngưỡng; review không vượt ngưỡng nhãn nào -> lấy nhãn cao nhất."""
    pred = (probs >= threshold).astype(int)
    empty = pred.sum(axis=1) == 0
    pred[empty, probs[empty].argmax(axis=1)] = 1
    return pred


# ---------------------------------------------------------------------------
# 7.3 Chỉ số
# ---------------------------------------------------------------------------
def compute_metrics(Y: np.ndarray, P: np.ndarray) -> dict:
    out = {
        "macro_f1": f1_score(Y, P, average="macro", zero_division=0),
        "micro_f1": f1_score(Y, P, average="micro", zero_division=0),
        "macro_precision": precision_score(Y, P, average="macro", zero_division=0),
        "macro_recall": recall_score(Y, P, average="macro", zero_division=0),
        "hamming_loss": hamming_loss(Y, P),
        "subset_accuracy": float((Y == P).all(axis=1).mean()),
    }
    for j, lab in enumerate(LABELS):
        out[f"f1_{lab}"] = f1_score(Y[:, j], P[:, j], zero_division=0)
    return out


def metrics_table(results: dict[str, dict], display: dict[str, str]) -> pd.DataFrame:
    rows = []
    for key, m in results.items():
        rows.append({"Mô hình": display.get(key, key), **{k: round(v, 4) for k, v in m.items()}})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Biểu đồ
# ---------------------------------------------------------------------------
def _save(fig, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_history(history: list[dict], path: Path):
    ep = [h["epoch"] for h in history]
    fig, ax1 = plt.subplots(figsize=(7, 4))
    ax1.plot(ep, [h["train_loss"] for h in history], "o-", color="tab:gray", label="Train loss")
    ax1.set_xlabel("Epoch"); ax1.set_ylabel("Train loss")
    ax2 = ax1.twinx()
    ax2.plot(ep, [h["val_macro_f1"] for h in history], "s-", color="tab:blue", label="Val Macro-F1")
    ax2.set_ylabel("Val Macro-F1")
    ax1.set_title("Fine-tune PhoBERT: loss và Macro-F1 trên tập val")
    fig.legend(loc="lower center", ncol=2, frameon=False)
    _save(fig, path)


def plot_label_f1(results: dict[str, dict], display: dict[str, str], path: Path):
    keys = list(results)
    x = np.arange(len(LABELS))
    w = 0.8 / len(keys)
    fig, ax = plt.subplots(figsize=(10, 4.5))
    for i, k in enumerate(keys):
        vals = [results[k][f"f1_{lab}"] for lab in LABELS]
        ax.bar(x + (i - (len(keys) - 1) / 2) * w, vals, w, label=display.get(k, k))
    ax.set_xticks(x, [LABEL_NAMES[l] for l in LABELS])
    ax.set_ylabel("F1 trên tập test"); ax.set_ylim(0, 1)
    ax.set_title("F1 từng nhãn của 4 mô hình (cùng biểu diễn PhoBERT fine-tune)")
    ax.legend(frameon=False, ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    _save(fig, path)


def plot_confusions(Y: np.ndarray, P: np.ndarray, title: str, path: Path):
    cms = multilabel_confusion_matrix(Y, P)
    fig, axes = plt.subplots(1, len(LABELS), figsize=(3.2 * len(LABELS), 3.2))
    for ax, cm, lab in zip(axes, cms, LABELS):
        ax.imshow(cm, cmap="Blues")
        for (i, j), v in np.ndenumerate(cm):
            ax.text(j, i, int(v), ha="center", va="center",
                    color="white" if v > cm.max() / 2 else "black")
        ax.set_xticks([0, 1], ["Không", "Có"]); ax.set_yticks([0, 1], ["Không", "Có"])
        ax.set_xlabel("Dự đoán"); ax.set_ylabel("Thực tế"); ax.set_title(LABEL_NAMES[lab], fontsize=10)
    fig.suptitle(title)
    _save(fig, path)


def plot_tsne(emb: np.ndarray, labels: pd.Series, path: Path, seed: int = 42):
    from sklearn.manifold import TSNE
    perplexity = min(30, max(5, len(emb) // 4))
    xy = TSNE(n_components=2, metric="cosine", init="pca", perplexity=perplexity,
              random_state=seed).fit_transform(emb)
    fig, ax = plt.subplots(figsize=(7, 6))
    for lab in sorted(labels.unique()):
        m = (labels == lab).to_numpy()
        ax.scatter(xy[m, 0], xy[m, 1], s=12, alpha=0.7, label=lab)
    ax.set_title("t-SNE embedding tập test (khoảng cách cosine), tô màu theo chủ đề chính")
    ax.set_xticks([]); ax.set_yticks([])
    ax.legend(frameon=False, fontsize=8, markerscale=1.5)
    _save(fig, path)


def plot_bar(series: pd.Series, title: str, ylabel: str, path: Path):
    fig, ax = plt.subplots(figsize=(8, 4))
    series.plot.bar(ax=ax, color="tab:blue")
    ax.set_title(title); ax.set_ylabel(ylabel); ax.set_xlabel("")
    plt.setp(ax.get_xticklabels(), rotation=0)
    for i, v in enumerate(series.values):
        ax.text(i, v, f"{v:.1f}" if isinstance(v, float) else str(v), ha="center", va="bottom", fontsize=9)
    _save(fig, path)


def plot_hist(values, title: str, xlabel: str, path: Path, vline: float | None = None):
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.hist(values, bins=50, color="tab:blue", alpha=0.8)
    if vline is not None:
        ax.axvline(vline, color="tab:red", linestyle="--", label=f"max_length = {int(vline)}")
        ax.legend(frameon=False)
    ax.set_title(title); ax.set_xlabel(xlabel); ax.set_ylabel("Số review")
    _save(fig, path)
