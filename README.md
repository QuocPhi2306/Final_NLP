# Phân loại chủ đề đánh giá khách hàng Lock&Lock trên các sàn TMĐT

Đồ án môn Xử lý ngôn ngữ tự nhiên – UEH.

Bài toán **phân loại đa nhãn** review tiếng Việt vào 5 chủ đề: Giao hàng, Chất lượng sản phẩm, Giá cả, Đóng gói, Chăm sóc khách hàng. Dữ liệu gồm 2.937 review của gian hàng Lock&Lock trên Lazada, Shopee và Tiki, do nhóm tự thu thập và tự gán nhãn bằng Label Studio.

## Thiết kế: một biểu diễn chung cho cả 4 mô hình


```
Review đã làm sạch, tách từ
        │
PhoBERT fine-tune trên tập train
        │  vector câu 768 chiều (mean pooling)
        ├──────────────► lớp tuyến tính 5 nhãn (sigmoid)   = mô hình học sâu
        └──────────────► Logistic Regression | SVM | LightGBM = 3 mô hình học máy
```

Cả 4 mô hình nhận **cùng một vector 768 chiều** cho mỗi review. Khác biệt kết quả chỉ đến từ bộ phân loại phía sau. Mọi mô hình dùng cùng tập train/val/test, cùng ngưỡng 0,5, cùng chỉ số (Macro-F1). Tham số được chọn trên tập val, còn tập test chỉ dùng để chấm một lần.

## Cấu trúc thư mục

```
├── main.py                  # điểm chạy duy nhất: python main.py <bước>
├── src/
│   ├── config.py            # đường dẫn, nhãn, siêu tham số
│   ├── preprocess.py        # Chương 5: làm sạch + tách từ (dùng lại trong ứng dụng)
│   ├── data.py              # đọc dữ liệu, xử lý hàng loạt, chia train/val/test
│   ├── phobert_model.py     # 6.1–6.2: PhoBERT, fine-tune, trích embedding
│   ├── ml_models.py         # 6.3: LR, SVM, LightGBM + tinh chỉnh trên val
│   ├── evaluate.py          # 6.4 + 7: quy tắc dự đoán, chỉ số, biểu đồ
│   ├── pipeline.py          # ghép các bước theo chương của báo cáo
│   └── predictor.py         # 8: bộ dự đoán cho ứng dụng
├── app/app.py               # 8: ứng dụng web Gradio
├── notebooks/
│   ├── colab_run.ipynb      # chạy toàn bộ trên Google Colab (GPU)
│   └── EDA.ipynb            # Chương 4: phân tích khám phá dữ liệu (hình trong notebooks/EDA/)
├── data/
│   ├── raw/du_lieu_gan_nhan.csv       # dữ liệu đã gán nhãn
│   └── processed/                     # sinh ra bởi bước preprocess
├── data_collection/
│   ├── crawler/             # Chương 3: lọc mẫu 800 review mỗi sàn, phân 10 nhóm sản phẩm
│   └── labeling/            # cấu hình Label Studio + script gộp kết quả gán nhãn
├── models/                  # mô hình đã huấn luyện (không đẩy lên GitHub, xem bên dưới)
└── results/
    ├── tables/              # bảng kết quả (.csv)
    └── figures/             # hình (.png) dùng trong báo cáo
```

## Báo cáo ↔ code ↔ kết quả

| Mục báo cáo | Lệnh | File code | Kết quả sinh ra |
| --- | --- | --- | --- |
| 3.1–3.3 Thu thập, gán nhãn | xem `data_collection/` | `crawler/select_800.py`, `crawler/product_category.py`, `labeling/gom_ket_qua.py` | `data/raw/du_lieu_gan_nhan.csv` |
| 4 Phân tích khám phá (EDA) | mở `notebooks/EDA.ipynb` | `notebooks/EDA.ipynb` | `notebooks/EDA/*.png` |
| 3.4 Chia dữ liệu, 5.1–5.3 Tiền xử lý | `python main.py preprocess` | `preprocess.py`, `data.py` | `3_4_*.csv`, `5_*.csv`, `5_do_dai_token.png` |
| 6.1–6.2 Fine-tune PhoBERT | `python main.py train-phobert` | `phobert_model.py` | `models/phobert_finetuned/`, `6_lich_su_fine_tune.png` |
| 6.1 Trích embedding chung | `python main.py embed` | `phobert_model.py` | `models/embeddings/*.npy` |
| 6.3 LR, SVM, LightGBM | `python main.py train-ml` | `ml_models.py` | `models/ml/*.joblib`, `6_3_tinh_chinh_ml.csv` |
| 7.4–7.5 Đánh giá, phân tích | `python main.py evaluate` | `evaluate.py` | `7_4_ket_qua_test.csv`, `7_5_*.csv/png`, `models/model_card.json` |
| 7.6 Thí nghiệm bổ sung | `python main.py extra` | `pipeline.py` | `7_6_goc_vs_fine_tune.csv` |
| 7.4 Lặp lại nhiều seed | `python main.py multi-seed --seeds 42 43 44 45 46` | `pipeline.py` | `7_4_nhieu_seed_*.csv` |
| 8 Ứng dụng | `python app/app.py` | `app/app.py`, `predictor.py` | giao diện web |

## Cách chạy

Fine-tune PhoBERT cần GPU, nên chạy trên **Google Colab** (Runtime → Change runtime type → T4 GPU). Mở `notebooks/colab_run.ipynb` và chạy lần lượt các ô, hoặc gõ lệnh:

```bash
git clone https://github.com/QuocPhi2306/Final_NLP.git
cd Final_NLP
pip install -r requirements.txt

python main.py all        # preprocess -> train-phobert -> embed -> train-ml -> evaluate (mặc định max_len 128, batch 8)
python main.py extra      # tùy chọn: so sánh với PhoBERT chưa fine-tune
python main.py multi-seed --seeds 42 43 44 45 46   # tùy chọn: lặp lại 5 seed
python main.py predict "Giao hàng nhanh nhưng hộp bị móp"
python app/app.py --share # mở ứng dụng web
```

Tùy chọn khi chạy: `--epochs`, `--batch-size`, `--max-len`, `--model-name`. Các siêu tham số khác nằm trong `src/config.py`.

## Kết quả

Macro-F1 trên tập test qua 5 seed huấn luyện (42–46), cùng một cách chia dữ liệu (`results/tables/7_4_nhieu_seed_tom_tat.csv`). Lần chạy chính (seed 42) ở `results/tables/7_4_ket_qua_test.csv`.

| Mô hình | Macro-F1 (TB ± ĐLC) | Micro-F1 (TB) | Số seed đứng nhất |
| --- | --- | --- | --- |
| Logistic Regression | 0,8140 ± 0,0028 | 0,8620 | 3/5 |
| SVM (LinearSVC) | 0,8131 ± 0,0037 | 0,8588 | 1/5 |
| LightGBM | 0,8085 ± 0,0092 | 0,8663 | 1/5 |
| PhoBERT (học sâu) | 0,8074 ± 0,0062 | 0,8566 | 0/5 |

Bốn mô hình chênh nhau dưới 1 điểm Macro-F1 nên được xem là tương đương. Fine-tune PhoBERT làm Macro-F1 của 3 mô hình học máy tăng trung bình 8,9 điểm so với PhoBERT gốc (`7_6_goc_vs_fine_tune.csv`).

## Ứng dụng

`app/app.py` (Gradio) dùng mô hình có Macro-F1 trên tập val cao nhất (ghi trong `models/model_card.json`):

- **Một review:** nhập văn bản → xác suất 5 chủ đề.
- **File CSV:** tải file có cột `text` (tùy chọn `category`, `source`) → bảng dự đoán, tỉ lệ review nhắc tới từng chủ đề theo nhóm sản phẩm hoặc sàn, file kết quả để tải về.

Văn bản mới được xử lý bằng đúng các hàm trong `src/preprocess.py` như lúc huấn luyện.

## Dữ liệu

`data/raw/du_lieu_gan_nhan.csv` gồm các cột: `id`, `source` (lazada/shopee/tiki), `category` (10 nhóm sản phẩm), `product`, `rating`, `text`, `nguoi_gan`, `chu_de_chinh` và 6 cột nhãn 0/1 (`giao_hang`, `chat_luong`, `gia_ca`, `dong_goi`, `cskh`, `khac`). Nhãn `khac` không dùng trong mô hình vì chỉ có 21 review. Dữ liệu không chứa tên hay ID người viết review.

## Mô hình đã huấn luyện

Thư mục `models/` (khoảng 550 MB) không đẩy lên GitHub vì vượt giới hạn 100 MB mỗi file. Tải tại: `<link Google Drive>` (gồm `phobert_finetuned/`, `ml/lr.joblib`, `ml/svm.joblib`, `ml/lgbm.joblib`, `model_card.json`). Giải nén vào `models/` là chạy được `predict` và ứng dụng mà không cần huấn luyện lại.

## Phân công

| Thành viên | Code chính |
| --- | --- |
| Nguyễn Quốc Phi | Tiền xử lý (`preprocess.py`), thực nghiệm và phân tích (`evaluate.py`), EDA, giao diện |
| Huỳnh Minh Thư | Thực nghiệm (`evaluate.py`, nhiều seed), giao diện |
| Nguyễn Minh Thư | Vector hóa PhoBERT (`phobert_model.py`), EDA, giao diện |
| Trần Minh Triết | Tiền xử lý và chia dữ liệu (`data.py`), ba mô hình học máy (`ml_models.py`), giao diện |
