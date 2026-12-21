"""Chương 8 – Ứng dụng web (Gradio) phân loại chủ đề review.

Chạy:  python app/app.py            (máy có mô hình trong thư mục models/)
       python app/app.py --share    (Colab: tạo đường link công khai tạm thời)

Tab 1: nhập một review -> các chủ đề và xác suất.
Tab 2: tải file CSV có cột 'text' (tùy chọn 'category', 'source') -> bảng dự đoán,
       tỉ lệ từng chủ đề theo nhóm sản phẩm / sàn, và file kết quả để tải về.
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import gradio as gr
import pandas as pd

from src.config import LABEL_NAMES, LABELS
from src.predictor import TopicPredictor, topic_share

predictor = TopicPredictor()

EXAMPLES = [
    "Giao hàng nhanh, đóng gói cẩn thận, bình giữ nhiệt rất tốt.",
    "Hộp bị móp méo khi nhận, nhắn shop mãi không ai trả lời.",
    "Giá hơi cao so với chất lượng, nắp bị rò nước sau 1 tuần dùng.",
    "Shop giao thiếu 1 hộp, may là nhân viên hỗ trợ đổi lại nhanh.",
]


def predict_one(text: str):
    if not text or not text.strip():
        return {}, "Hãy nhập một review."
    row = predictor.predict([text]).iloc[0]
    probs = {LABEL_NAMES[l]: float(row[f"p_{l}"]) for l in LABELS}
    return probs, f"Chủ đề dự đoán: {row['chu_de_du_doan']}"


def predict_file(file):
    if file is None:
        return None, None, None
    path = file if isinstance(file, str) else file.name
    df = pd.read_csv(path)
    if "text" not in df.columns:
        raise gr.Error("File CSV cần có cột 'text'.")
    res = predictor.predict(df["text"].fillna("").tolist())
    out = pd.concat([df.reset_index(drop=True), res.drop(columns="text")], axis=1)
    group_col = next((c for c in ["category", "source"] if c in out.columns), None)
    summary = topic_share(out, group_col) if group_col else (
        out[LABELS].mean().mul(100).round(1).rename(LABEL_NAMES).to_frame("Tỉ lệ (%)").reset_index())
    tmp = Path(tempfile.gettempdir()) / "ket_qua_du_doan.csv"
    out.to_csv(tmp, index=False, encoding="utf-8-sig")
    return out.head(200), summary, str(tmp)


with gr.Blocks(title="Phân loại chủ đề review Lock&Lock") as demo:
    gr.Markdown(f"# Phân loại chủ đề review Lock&Lock\nMô hình đang dùng: **{predictor.key}** "
                "(chọn theo Macro-F1 trên tập val). Một review có thể thuộc nhiều chủ đề.")
    with gr.Tab("Một review"):
        inp = gr.Textbox(label="Review", lines=4, placeholder="Nhập nội dung đánh giá ...")
        btn = gr.Button("Dự đoán", variant="primary")
        out_label = gr.Label(label="Xác suất từng chủ đề", num_top_classes=5)
        out_text = gr.Markdown()
        btn.click(predict_one, inp, [out_label, out_text])
        gr.Examples(EXAMPLES, inp)
    with gr.Tab("File CSV"):
        f_in = gr.File(label="File CSV (cột 'text', tùy chọn 'category', 'source')", file_types=[".csv"])
        f_btn = gr.Button("Phân loại cả file", variant="primary")
        f_table = gr.Dataframe(label="Kết quả (200 dòng đầu)")
        f_summary = gr.Dataframe(label="Tỉ lệ review nhắc tới mỗi chủ đề (%)")
        f_out = gr.File(label="Tải file kết quả")
        f_btn.click(predict_file, f_in, [f_table, f_summary, f_out])

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--share", action="store_true", help="tạo link công khai (dùng trên Colab)")
    demo.launch(share=ap.parse_args().share)
