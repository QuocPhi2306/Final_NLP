"""Chương 6.1–6.2 – PhoBERT: fine-tune, trích embedding và dự đoán.

Thiết kế: một lần fine-tune PhoBERT trên tập train.
    - Vector câu = trung bình các token thật (mean pooling) ở tầng cuối, 768 chiều.
    - Mô hình học sâu = vector đó -> dropout -> lớp tuyến tính 768 -> 5 (sigmoid từng nhãn).
    - 3 mô hình học máy dùng CHÍNH vector đó (trích từ checkpoint tốt nhất).
=> Cả 4 mô hình có cùng biểu diễn; chỉ khác bộ phân loại phía sau.
"""
from __future__ import annotations

import copy
import time
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader
from transformers import AutoModel, AutoTokenizer, get_linear_schedule_with_warmup

from .config import Config
from .evaluate import compute_metrics, decide


class PhoBERTMultiLabel(nn.Module):
    def __init__(self, model_name_or_dir: str, n_labels: int, dropout: float = 0.1):
        super().__init__()
        self.encoder = AutoModel.from_pretrained(model_name_or_dir)
        self.dropout = nn.Dropout(dropout)
        self.head = nn.Linear(self.encoder.config.hidden_size, n_labels)

    def embed(self, input_ids, attention_mask):
        """Vector câu 768 chiều = trung bình các token thật (bỏ padding)."""
        hidden = self.encoder(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state
        mask = attention_mask.unsqueeze(-1).to(hidden.dtype)
        return (hidden * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1.0)

    def forward(self, input_ids, attention_mask):
        return self.head(self.dropout(self.embed(input_ids, attention_mask)))

    # --- lưu / nạp ---
    def save(self, out_dir: Path, tokenizer) -> None:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        self.encoder.save_pretrained(out_dir)
        tokenizer.save_pretrained(out_dir)
        torch.save(self.head.state_dict(), out_dir / "head.pt")

    @classmethod
    def load(cls, model_dir: Path, n_labels: int, dropout: float = 0.1) -> "PhoBERTMultiLabel":
        model = cls(str(model_dir), n_labels, dropout)
        model.head.load_state_dict(torch.load(Path(model_dir) / "head.pt", map_location="cpu"))
        return model


def load_tokenizer(name_or_dir: str):
    return AutoTokenizer.from_pretrained(str(name_or_dir))


def make_loader(texts, Y, tokenizer, max_len: int, batch_size: int, shuffle: bool) -> DataLoader:
    """DataLoader đệm động theo batch (padding=True) để tiết kiệm bộ nhớ."""
    Y = np.zeros((len(texts), 1)) if Y is None else Y

    def collate(batch):
        enc = tokenizer([b[0] for b in batch], padding=True, truncation=True,
                        max_length=max_len, return_tensors="pt")
        enc["labels"] = torch.tensor(np.array([b[1] for b in batch]), dtype=torch.float)
        return enc

    return DataLoader(list(zip(texts, Y)), batch_size=batch_size, shuffle=shuffle, collate_fn=collate)


@torch.no_grad()
def run_inference(model: PhoBERTMultiLabel, loader: DataLoader, device) -> tuple[np.ndarray, np.ndarray]:
    """Trả về (xác suất 5 nhãn, embedding 768 chiều) cho mọi văn bản trong loader."""
    model.eval()
    probs, embs = [], []
    for batch in loader:
        ids, mask = batch["input_ids"].to(device), batch["attention_mask"].to(device)
        e = model.embed(ids, mask)
        probs.append(torch.sigmoid(model.head(e)).float().cpu().numpy())
        embs.append(e.float().cpu().numpy())
    return np.vstack(probs), np.vstack(embs)


def train_phobert(cfg: Config, tokenizer, train_texts, Ytr, val_texts, Yva, device):
    """Fine-tune PhoBERT; chọn epoch có Macro-F1 trên val cao nhất (dừng sớm theo patience)."""
    model = PhoBERTMultiLabel(cfg.model_name, Ytr.shape[1], cfg.dropout).to(device)
    train_loader = make_loader(train_texts, Ytr, tokenizer, cfg.max_len, cfg.batch_size, shuffle=True)
    val_loader = make_loader(val_texts, Yva, tokenizer, cfg.max_len, cfg.batch_size * 2, shuffle=False)

    # pos_weight bù mất cân bằng: (số mẫu âm / số mẫu dương) của từng nhãn, chặn trên
    pos = Ytr.sum(axis=0)
    pos_weight = torch.tensor(np.clip((len(Ytr) - pos) / np.maximum(pos, 1), 1.0, cfg.max_pos_weight),
                              dtype=torch.float, device=device)
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=pos_weight)

    optimizer = torch.optim.AdamW(model.parameters(), lr=cfg.lr, weight_decay=cfg.weight_decay)
    total_steps = len(train_loader) * cfg.epochs
    scheduler = get_linear_schedule_with_warmup(optimizer, int(cfg.warmup_ratio * total_steps), total_steps)
    use_amp = device.type == "cuda"
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

    history, best_f1, best_state, bad_epochs = [], -1.0, None, 0
    t0 = time.time()
    for epoch in range(1, cfg.epochs + 1):
        model.train()
        running = 0.0
        for batch in train_loader:
            ids, mask = batch["input_ids"].to(device), batch["attention_mask"].to(device)
            y = batch["labels"].to(device)
            with torch.autocast(device_type=device.type, dtype=torch.float16, enabled=use_amp):
                logits = model(ids, mask)
            loss = loss_fn(logits.float(), y)
            optimizer.zero_grad()
            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(optimizer)
            scaler.update()
            scheduler.step()
            running += loss.item() * len(y)

        val_probs, _ = run_inference(model, val_loader, device)
        val_m = compute_metrics(Yva, decide(val_probs, cfg.threshold))
        rec = {"epoch": epoch, "train_loss": running / len(Ytr),
               "val_macro_f1": val_m["macro_f1"], "val_micro_f1": val_m["micro_f1"]}
        history.append(rec)
        print(f"Epoch {epoch}: loss={rec['train_loss']:.4f}  val Macro-F1={rec['val_macro_f1']:.4f}")

        if val_m["macro_f1"] > best_f1:
            best_f1, bad_epochs = val_m["macro_f1"], 0
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        else:
            bad_epochs += 1
            if bad_epochs >= cfg.patience:
                print(f"Dừng sớm sau epoch {epoch}.")
                break

    train_time = time.time() - t0
    model.load_state_dict(best_state)
    best_epoch = max(history, key=lambda r: r["val_macro_f1"])["epoch"]
    print(f"Checkpoint tốt nhất: epoch {best_epoch}, val Macro-F1={best_f1:.4f}, thời gian {train_time:.0f}s")
    return model, {"history": history, "best_epoch": best_epoch, "best_val_macro_f1": best_f1,
                   "train_time_s": train_time}
