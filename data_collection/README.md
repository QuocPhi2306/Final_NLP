# Thu thập và gán nhãn dữ liệu (Chương 3)

- `crawler/`: cào review gian hàng Lock&Lock.
  - `product_category.py`: xếp sản phẩm vào 10 nhóm theo tên.
  - `build_dataset.py`, `select_800.py`: lọc review (đủ 1–5 sao, cân bằng, bao phủ chủ đề) và xuất file cho Label Studio.
  - Hướng dẫn chi tiết: `crawler/README.md`.
- `labeling/`
  - `label_config.xml`: cấu hình giao diện Label Studio (nhiều chủ đề, chủ đề chính, loại rác).
  - `gom_ket_qua.py`: gộp các file JSON xuất từ Label Studio thành `du_lieu_gan_nhan.csv`.

Không lưu tên hay ID người viết review.
