"""Các bước của pipeline, mỗi hàm ứng với một mục trong báo cáo.

    step_preprocess    -> Chương 5 (tiền xử lý) + mục 3.4 (chia dữ liệu)
    step_train_phobert -> 6.1–6.2 (fine-tune PhoBERT = mô hình học sâu)
    step_embed         -> 6.1 (trích embedding chung từ checkpoint tốt nhất)
    step_train_ml      -> 6.3 (LR, SVM, LightGBM trên embedding)
    step_evaluate      -> Chương 7 (bảng kết quả, phân tích, chọn mô hình cho ứng dụng)
    step_extra         -> 7.6 (thí nghiệm bổ sung: embedding PhoBERT chưa fine-tune)
"""
from __future__ import annotations

import time

import joblib
import numpy as np
import pandas as pd

from .config import LABEL_NAMES, LABELS, MODEL_DISPLAY, Config
from .data import apply_preprocessing, get_split, load_labeled, load_processed, split_data
from .evaluate import (compute_metrics, decide, metrics_table, plot_bar, plot_confusions,
                       plot_hist, plot_history, plot_label_f1, plot_tsne)
from .preprocess import noise_report
from .utils import get_device, load_json, save_json, set_seed

SPLITS = ["train", "val", "test"]
MODEL_KEYS = ["lr", "svm", "lgbm", "phobert"]


def _probs_path(cfg: Config, key: str, split: str):
    return cfg.emb_dir / f"probs_{key}_{split}.npy"


# ---------------------------------------------------------------------------
# Chương 5 – Tiền xử lý
# ---------------------------------------------------------------------------
def step_preprocess(cfg: Config) -> None:
    from .phobert_model import load_tokenizer

    df = load_labeled(cfg.raw_data)

    # Bảng nhiễu trước khi làm sạch
    noise = noise_report(df["text"])
    noise.to_csv(cfg.table_dir / "5_nhieu_truoc_lam_sach.csv", index=False)
    print(noise.to_string(index=False))

    # 5.1 + 5.2
    df, report = apply_preprocessing(df, cfg)
    changed = df[df["text"].str.strip() != df["text_clean"]]
    changed[["id", "text", "text_clean", "text_seg"]].head(15).to_csv(
        cfg.table_dir / "5_vi_du_tien_xu_ly.csv", index=False)

    # 5.3 Độ dài đầu vào theo tokenizer của PhoBERT
    tok = load_tokenizer(cfg.model_name)
    lengths = np.array([len(tok.encode(t)) for t in df["text_seg"]])
    df["n_tokens"] = lengths
    pct_cut = float((lengths > cfg.max_len).mean() * 100)
    plot_hist(lengths, "Số token PhoBERT mỗi review", "Số token", cfg.fig_dir / "5_do_dai_token.png",
              vline=cfg.max_len)
    report.update({"token_mean": float(lengths.mean()), "token_median": float(np.median(lengths)),
                   "token_p95": float(np.percentile(lengths, 95)), "token_max": int(lengths.max()),
                   "pct_truncated": round(pct_cut, 2)})
    print(f"Số token: trung vị {np.median(lengths):.0f}, p95 {np.percentile(lengths, 95):.0f}; "
          f"{pct_cut:.2f}% review dài hơn {cfg.max_len} token sẽ bị cắt.")

    # Mục 3.4 – chia train/val/test
    df = split_data(df, cfg)
    df.to_csv(cfg.processed_data, index=False)
    by_source = pd.crosstab(df["split"], df["source"], margins=True, margins_name="Tổng")
    by_label = df.groupby("split")[LABELS].sum().rename(columns=LABEL_NAMES)
    by_source.to_csv(cfg.table_dir / "3_4_chia_theo_san.csv")
    by_label.to_csv(cfg.table_dir / "3_4_nhan_theo_tap.csv")
    print(by_source, "\n", by_label)
    save_json(report, cfg.table_dir / "5_tom_tat_tien_xu_ly.json")
    print(f"Đã lưu {cfg.processed_data}")


# ---------------------------------------------------------------------------
# 6.1–6.2 – Fine-tune PhoBERT
# ---------------------------------------------------------------------------
def step_train_phobert(cfg: Config) -> None:
    from .phobert_model import load_tokenizer, train_phobert

    set_seed(cfg.seed)
    df = load_processed(cfg)
    _, tr_texts, Ytr = get_split(df, "train")
    _, va_texts, Yva = get_split(df, "val")
    device = get_device()
    print(f"Thiết bị: {device}; train={len(tr_texts)}, val={len(va_texts)}")
    tokenizer = load_tokenizer(cfg.model_name)
    model, info = train_phobert(cfg, tokenizer, tr_texts, Ytr, va_texts, Yva, device)
    model.save(cfg.phobert_dir, tokenizer)
    save_json({**info, "model_name": cfg.model_name}, cfg.phobert_dir / "training_info.json")
    plot_history(info["history"], cfg.fig_dir / "6_lich_su_fine_tune.png")
    print(f"Đã lưu PhoBERT fine-tune vào {cfg.phobert_dir}")


# ---------------------------------------------------------------------------
# 6.1 – Trích embedding chung (và xác suất của mô hình học sâu)
# ---------------------------------------------------------------------------
def step_embed(cfg: Config) -> None:
    from .phobert_model import PhoBERTMultiLabel, load_tokenizer, make_loader, run_inference

    df = load_processed(cfg)
    device = get_device()
    tokenizer = load_tokenizer(cfg.phobert_dir)
    model = PhoBERTMultiLabel.load(cfg.phobert_dir, len(LABELS), cfg.dropout).to(device)
    timing = {}
    for split in SPLITS:
        _, texts, Y = get_split(df, split)
        loader = make_loader(texts, Y, tokenizer, cfg.max_len, cfg.batch_size * 2, shuffle=False)
        t0 = time.time()
        probs, emb = run_inference(model, loader, device)
        timing[split] = time.time() - t0
        np.save(cfg.emb_dir / f"{split}.npy", emb)
        np.save(_probs_path(cfg, "phobert", split), probs)
        print(f"{split}: embedding {emb.shape}")
    save_json({"predict_time_test_s": timing["test"]}, cfg.emb_dir / "phobert_timing.json")


# ---------------------------------------------------------------------------
# 6.3 – Ba mô hình học máy trên embedding
# ---------------------------------------------------------------------------
def step_train_ml(cfg: Config) -> None:
    from .ml_models import ML_SPECS, get_probs, tune_and_fit

    set_seed(cfg.seed)
    df = load_processed(cfg)
    X = {s: np.load(cfg.emb_dir / f"{s}.npy") for s in SPLITS}
    Y = {s: get_split(df, s)[2] for s in SPLITS}
    all_trials, summary = [], {}
    for key in ML_SPECS:
        print(f"Tinh chỉnh {MODEL_DISPLAY[key]} trên tập val ...")
        best, trials, kind = tune_and_fit(key, X["train"], Y["train"], X["val"], Y["val"],
                                          cfg.threshold, cfg.seed)
        all_trials += trials
        joblib.dump(best["model"], cfg.ml_dir / f"{key}.joblib")
        for s in ["val", "test"]:
            t0 = time.time()
            np.save(_probs_path(cfg, key, s), get_probs(best["model"], X[s], kind))
            if s == "test":
                pred_time = time.time() - t0
        summary[key] = {"params": best["params"], "kind": kind, "val_macro_f1": best["f1"],
                        "fit_time_s": best["fit_time"], "predict_time_test_s": pred_time}
        print(f"  -> chọn {best['params']} (val Macro-F1={best['f1']:.4f})")
    pd.DataFrame(all_trials).to_csv(cfg.table_dir / "6_3_tinh_chinh_ml.csv", index=False)
    save_json(summary, cfg.ml_dir / "best_params.json")


# ---------------------------------------------------------------------------
# Chương 7 – Đánh giá
# ---------------------------------------------------------------------------
def step_evaluate(cfg: Config) -> None:
    df = load_processed(cfg)
    test_df, _, Yte = get_split(df, "test")
    _, _, Yva = get_split(df, "val")
    ml_info = load_json(cfg.ml_dir / "best_params.json")
    dl_info = load_json(cfg.phobert_dir / "training_info.json")
    dl_time = load_json(cfg.emb_dir / "phobert_timing.json")

    probs = {k: np.load(_probs_path(cfg, k, "test")) for k in MODEL_KEYS}
    preds = {k: decide(p, cfg.threshold) for k, p in probs.items()}
    test_metrics = {k: compute_metrics(Yte, preds[k]) for k in MODEL_KEYS}
    val_f1 = {k: compute_metrics(Yva, decide(np.load(_probs_path(cfg, k, "val")), cfg.threshold))["macro_f1"]
              for k in MODEL_KEYS}

    # 7.4 Bảng kết quả chính
    rows = []
    for k in MODEL_KEYS:
        m = test_metrics[k]
        train_t = dl_info["train_time_s"] if k == "phobert" else ml_info[k]["fit_time_s"]
        pred_t = dl_time["predict_time_test_s"] if k == "phobert" else ml_info[k]["predict_time_test_s"]
        rows.append({"Mô hình": MODEL_DISPLAY[k], "Biểu diễn": "Embedding PhoBERT fine-tune",
                     "Macro-F1": m["macro_f1"], "Micro-F1": m["micro_f1"],
                     "Macro-P": m["macro_precision"], "Macro-R": m["macro_recall"],
                     "Hamming loss": m["hamming_loss"], "Subset accuracy": m["subset_accuracy"],
                     "Val Macro-F1": val_f1[k], "Thời gian train (s)": train_t,
                     "Thời gian dự đoán test (s)": pred_t})
    main_table = pd.DataFrame(rows).round(4)
    main_table.to_csv(cfg.table_dir / "7_4_ket_qua_test.csv", index=False)
    print(main_table.to_string(index=False))
    print("Ghi chú: thời gian train của 3 mô hình học máy chưa gồm thời gian fine-tune PhoBERT để tạo embedding.")

    # 7.5 F1 từng nhãn
    label_f1 = pd.DataFrame({MODEL_DISPLAY[k]: [test_metrics[k][f"f1_{l}"] for l in LABELS] for k in MODEL_KEYS},
                            index=[LABEL_NAMES[l] for l in LABELS]).round(4)
    label_f1.to_csv(cfg.table_dir / "7_5_f1_tung_nhan.csv")
    plot_label_f1(test_metrics, MODEL_DISPLAY, cfg.fig_dir / "7_5_f1_tung_nhan.png")

    # 7.5 Kết quả theo sàn
    by_src = {}
    for src in sorted(test_df["source"].unique()):
        m = (test_df["source"] == src).to_numpy()
        by_src[src] = {MODEL_DISPLAY[k]: compute_metrics(Yte[m], preds[k][m])["macro_f1"] for k in MODEL_KEYS}
    pd.DataFrame(by_src).round(4).to_csv(cfg.table_dir / "7_5_macro_f1_theo_san.csv")

    # Mô hình cho ứng dụng: chọn theo Macro-F1 trên VAL (không dùng test để chọn)
    best = max(MODEL_KEYS, key=lambda k: val_f1[k])
    print(f"Mô hình có val Macro-F1 cao nhất: {MODEL_DISPLAY[best]}")
    plot_confusions(Yte, preds[best], f"Ma trận nhầm lẫn từng nhãn – {MODEL_DISPLAY[best]} (test)",
                    cfg.fig_dir / "7_5_ma_tran_nham_lan.png")

    # 7.5 Phân tích lỗi: review bị đoán sai của mô hình tốt nhất
    names = np.array([LABEL_NAMES[l] for l in LABELS])
    n_err = (Yte != preds[best]).sum(axis=1)
    err = test_df.loc[n_err > 0, ["id", "source", "category", "text"]].copy()
    err["nhan_that"] = [", ".join(names[Yte[i] == 1]) for i in err.index]
    err["nhan_du_doan"] = [", ".join(names[preds[best][i] == 1]) for i in err.index]
    err["so_nhan_sai"] = n_err[n_err > 0]
    err["loai_loi"] = ""  # nhóm tự điền: nhãn gần nhau / mỉa mai / review quá ngắn / nhãn gán sai ...
    err.sort_values("so_nhan_sai", ascending=False).to_csv(cfg.table_dir / "7_5_phan_tich_loi.csv", index=False)
    print(f"{len(err)} / {len(test_df)} review test có ít nhất 1 nhãn sai.")

    # 7.5 Trực quan embedding
    plot_tsne(np.load(cfg.emb_dir / "test.npy"), test_df["chu_de_chinh"], cfg.fig_dir / "7_5_tsne_test.png",
              seed=cfg.seed)

    # Thẻ mô hình cho ứng dụng (Chương 8)
    save_json({
        "best_model": best, "best_model_display": MODEL_DISPLAY[best],
        "val_macro_f1": val_f1, "test_macro_f1": {k: test_metrics[k]["macro_f1"] for k in MODEL_KEYS},
        "threshold": cfg.threshold, "max_len": cfg.max_len, "lowercase": cfg.lowercase,
        "labels": LABELS, "label_names": LABEL_NAMES, "base_model": dl_info.get("model_name"),
    }, cfg.model_card)
    print(f"Đã lưu {cfg.model_card}")


# ---------------------------------------------------------------------------
# 7.6 – Thí nghiệm bổ sung: embedding PhoBERT gốc (chưa fine-tune)
# ---------------------------------------------------------------------------
def step_extra(cfg: Config) -> None:
    from .ml_models import ML_SPECS, get_probs
    from .phobert_model import PhoBERTMultiLabel, load_tokenizer, make_loader, run_inference

    set_seed(cfg.seed)
    df = load_processed(cfg)
    device = get_device()
    tokenizer = load_tokenizer(cfg.model_name)
    frozen = PhoBERTMultiLabel(cfg.model_name, len(LABELS)).to(device)  # chỉ dùng encoder, không dùng head
    X, Y = {}, {}
    for s in ["train", "test"]:
        _, texts, Y[s] = get_split(df, s)
        _, X[s] = run_inference(frozen, make_loader(texts, Y[s], tokenizer, cfg.max_len, cfg.batch_size * 2, False),
                                device)
    best_params = load_json(cfg.ml_dir / "best_params.json")
    finetuned = pd.read_csv(cfg.table_dir / "7_4_ket_qua_test.csv").set_index("Mô hình")["Macro-F1"]
    rows = []
    for key, (build, _, kind) in ML_SPECS.items():
        model = build(**best_params[key]["params"], seed=cfg.seed).fit(X["train"], Y["train"])
        f1 = compute_metrics(Y["test"], decide(get_probs(model, X["test"], kind), cfg.threshold))["macro_f1"]
        rows.append({"Mô hình": MODEL_DISPLAY[key], "Macro-F1 (PhoBERT gốc)": round(f1, 4),
                     "Macro-F1 (PhoBERT fine-tune)": finetuned[MODEL_DISPLAY[key]]})
    out = pd.DataFrame(rows)
    out["Chênh lệch"] = (out["Macro-F1 (PhoBERT fine-tune)"] - out["Macro-F1 (PhoBERT gốc)"]).round(4)
    out.to_csv(cfg.table_dir / "7_6_goc_vs_fine_tune.csv", index=False)
    print(out.to_string(index=False))


# ---------------------------------------------------------------------------
# 7.4 / 7.7 – Lặp lại thực nghiệm với nhiều seed huấn luyện
# ---------------------------------------------------------------------------
def step_multi_seed(cfg: Config, seeds: list[int]) -> None:
    """Chạy lại fine-tune -> embed -> 3 mô hình học máy với nhiều seed huấn luyện.

    Cách chia train/val/test giữ nguyên (đã lưu trong data/processed), chỉ đổi phần ngẫu nhiên
    của huấn luyện: khởi tạo lớp phân loại, thứ tự batch, dropout, lấy mẫu của LightGBM.
    Mỗi seed lưu riêng trong models/multi_seed/seed_<seed>/, không ghi đè kết quả chính.
    Trọng số PhoBERT của từng seed bị xóa sau khi trích embedding để tiết kiệm ổ đĩa.
    Chạy lại lệnh sẽ bỏ qua các seed đã xong (có file done.json).
    """
    import copy
    import shutil

    df = load_processed(cfg)
    Y = {s: get_split(df, s)[2] for s in ["val", "test"]}
    base = cfg.model_dir / "multi_seed"
    rows = []
    for seed in seeds:
        sc = copy.copy(cfg)
        sc.seed = seed
        sc.model_dir = base / f"seed_{seed}"
        sc.results_dir = sc.model_dir / "results"
        sc.make_dirs()
        done = sc.model_dir / "done.json"
        if done.exists():
            print(f"\n===== seed {seed}: đã có kết quả, bỏ qua =====")
        else:
            print(f"\n===== seed {seed} =====")
            step_train_phobert(sc)
            step_embed(sc)
            step_train_ml(sc)
            shutil.copy(sc.phobert_dir / "training_info.json", sc.model_dir / "training_info.json")
            shutil.rmtree(sc.phobert_dir, ignore_errors=True)
            save_json({"seed": seed}, done)
        for k in MODEL_KEYS:
            val_m = compute_metrics(Y["val"], decide(np.load(_probs_path(sc, k, "val")), cfg.threshold))
            te = compute_metrics(Y["test"], decide(np.load(_probs_path(sc, k, "test")), cfg.threshold))
            rows.append({"seed": seed, "Mô hình": MODEL_DISPLAY[k], "Val Macro-F1": val_m["macro_f1"],
                         "Macro-F1": te["macro_f1"], "Micro-F1": te["micro_f1"],
                         "Macro-P": te["macro_precision"], "Macro-R": te["macro_recall"],
                         "Hamming loss": te["hamming_loss"], "Subset accuracy": te["subset_accuracy"]})

    detail = pd.DataFrame(rows)
    detail.round(4).to_csv(cfg.table_dir / "7_4_nhieu_seed_chi_tiet.csv", index=False)

    # Bảng tóm tắt: trung bình ± độ lệch chuẩn qua các seed, số lần đứng nhất theo Macro-F1 trên test
    metrics = ["Macro-F1", "Micro-F1", "Macro-P", "Macro-R", "Hamming loss", "Subset accuracy", "Val Macro-F1"]
    order = [MODEL_DISPLAY[k] for k in MODEL_KEYS]
    g = detail.groupby("Mô hình")
    summary = pd.DataFrame(index=order)
    for m in metrics:
        summary[f"{m} TB"] = g[m].mean()
        summary[f"{m} ĐLC"] = g[m].std(ddof=1) if len(seeds) > 1 else 0.0
    winners = detail.loc[detail.groupby("seed")["Macro-F1"].idxmax(), "Mô hình"].value_counts()
    summary["Số seed đứng nhất (Macro-F1 test)"] = [int(winners.get(m, 0)) for m in order]
    summary.index.name = "Mô hình"
    summary.round(4).to_csv(cfg.table_dir / "7_4_nhieu_seed_tom_tat.csv")

    # So sánh từng cặp trên cùng seed: chênh lệch Macro-F1 trên test (A - B)
    wide = detail.pivot(index="seed", columns="Mô hình", values="Macro-F1")
    pairs = []
    for i, a in enumerate(order):
        for b in order[i + 1:]:
            d = wide[a] - wide[b]
            pairs.append({"A": a, "B": b, "Chênh lệch TB (A - B)": d.mean(),
                          "ĐLC": d.std(ddof=1) if len(d) > 1 else 0.0,
                          "Số seed A > B": int((d > 0).sum()), "Số seed": len(d)})
    pd.DataFrame(pairs).round(4).to_csv(cfg.table_dir / "7_4_nhieu_seed_so_sanh_cap.csv", index=False)

    print("\nMacro-F1 trên test qua", len(seeds), "seed (trung bình ± độ lệch chuẩn):")
    for m in order:
        print(f"  {m:22s} {summary.loc[m, 'Macro-F1 TB']:.4f} ± {summary.loc[m, 'Macro-F1 ĐLC']:.4f}"
              f"   (đứng nhất {summary.loc[m, 'Số seed đứng nhất (Macro-F1 test)']} lần)")
    print(f"Đã lưu 3 bảng 7_4_nhieu_seed_*.csv vào {cfg.table_dir}")