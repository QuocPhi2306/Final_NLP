# Thu thập và gán nhãn dữ liệu (Chương 3)

- `crawler/`: lọc mẫu và phân nhóm sản phẩm sau khi thu thập (xem `crawler/README.md`).
  - `select_800.py`: chọn khoảng 800 review mỗi sàn (đủ 1–5 sao, bao phủ chủ đề, đa dạng độ dài).
  - `product_category.py`: xếp sản phẩm vào 10 nhóm theo tên.
- `labeling/`
  - `label_config.xml`: cấu hình giao diện Label Studio (nhiều chủ đề, chủ đề chính, loại rác).
  - `gom_ket_qua.py`: kiểm tra và gộp các file JSON xuất từ Label Studio thành `data/raw/du_lieu_gan_nhan.csv`.

Phân công gán nhãn: Lazada (Trần Minh Triết), Tiki (Nguyễn Quốc Phi), Shopee (Huỳnh Minh Thư, Nguyễn Minh Thư).
Không lưu tên hay ID người viết review.
