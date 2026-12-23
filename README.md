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
├── main.py                  # điểm chạy pipeline: python main.py <bước>
├── requirements.txt         # thư viện cho cả pipeline và giao diện
├── src/                     # pipeline nghiên cứu
│   ├── config.py            # đường dẫn, nhãn, siêu tham số (max_len 128, batch 8)
│   ├── preprocess.py        # Chương 5: làm sạch, teencode, emoji, tách từ
│   ├── data.py              # đọc dữ liệu, chia train/val/test
│   ├── phobert_model.py     # Chương 6: fine-tune PhoBERT, trích embedding chung
│   ├── ml_models.py         # Chương 6: LR, SVM, LightGBM, chọn tham số trên val
│   ├── evaluate.py          # 6.4 và Chương 7: quy tắc dự đoán, chỉ số, biểu đồ
│   ├── pipeline.py          # ghép các bước theo chương của báo cáo
│   ├── predictor.py         # bộ dự đoán dùng cho ứng dụng
│   └── predictor_mock.py    # mô hình tạm, chỉ để thử giao diện
├── app/                     # Chương 8: giao diện web (Gradio)
├── tests/, scripts/, fixtures/   # kiểm thử giao diện, dữ liệu mẫu
├── docs/                    # hướng dẫn chi tiết giao diện, báo cáo kiểm thử
├── notebooks/
│   ├── colab_run.ipynb      # chạy toàn bộ pipeline trên Google Colab
│   └── EDA.ipynb            # Chương 4: phân tích khám phá (hình trong notebooks/EDA/)
├── data/
│   ├── raw/du_lieu_gan_nhan.csv   # 2.937 review đã gán nhãn
│   └── processed/                 # sinh ra bởi bước preprocess
├── data_collection/         # Chương 3: lọc mẫu, phân nhóm sản phẩm, gộp nhãn Label Studio
├── models/                  # mô hình đã huấn luyện (tải từ Google Drive, xem bên dưới)
└── results/                 # bảng (.csv) và hình (.png) dùng trong báo cáo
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

## Ứng dụng

Giao diện web gồm 4 trang: **Tổng quan** (tỉ lệ chủ đề, bảng nhiệt theo sàn và nhóm sản phẩm, bộ phận cần xử lý), **Danh sách review** (lọc theo chủ đề, bộ phận, sàn; tải danh sách đang lọc), **Nhập dữ liệu** (CSV, XLSX, JSON, JSONL, tự nhận cột) và **Phân tích một review**. Ô Mô hình cho chọn 1 trong 4 mô hình; mặc định là mô hình có Macro-F1 trên val cao nhất (SVM, ghi trong `models/model_card.json`).

```bash
python app/app.py           # chạy với 4 mô hình thật (cần thư mục models/)
python app/app.py --share   # tạo link công khai để demo online
python app/app.py --mock    # chỉ để xem giao diện khi chưa có models/, KHÔNG dùng kết quả để báo cáo
python -m unittest discover -s tests   # kiểm thử giao diện
```

Văn bản mới được xử lý bằng đúng các hàm trong `src/preprocess.py` như lúc huấn luyện. Chi tiết ở `docs/README_UI.md`.

## Dữ liệu

`data/raw/du_lieu_gan_nhan.csv` gồm các cột: `id`, `source` (lazada/shopee/tiki), `category` (10 nhóm sản phẩm), `product`, `rating`, `text`, `nguoi_gan`, `chu_de_chinh` và 6 cột nhãn 0/1 (`giao_hang`, `chat_luong`, `gia_ca`, `dong_goi`, `cskh`, `khac`). Nhãn `khac` không dùng trong mô hình vì chỉ có 21 review. Dữ liệu không chứa tên hay ID người viết review.

## Mô hình đã huấn luyện

Thư mục `models/` (khoảng 550 MB) không đẩy lên GitHub vì vượt giới hạn 100 MB mỗi file. Tải tại **[Google Drive](https://drive.google.com/drive/folders/1j257-iNkdbvoWx-gp1Fv1hPxHc_EZ42v)**, rồi đặt các file vào thư mục `models/` để được cấu trúc:

```
models/
├── model_card.json
├── phobert_finetuned/   # PhoBERT đã fine-tune + head.pt (lớp 768 → 5)
└── ml/                  # lr.joblib, svm.joblib, lgbm.joblib
```

Sau đó chạy được `python main.py predict ...` và ứng dụng mà không cần huấn luyện lại. Đây là các mô hình của lần chạy chính (seed 42).
