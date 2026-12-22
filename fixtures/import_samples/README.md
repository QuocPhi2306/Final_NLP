# File mẫu cho bước Chuẩn hóa dữ liệu

Năm file dưới đây có cùng loại nội dung (review lấy từ `fixtures/demo_reviews.csv`) nhưng khác định dạng, tên cột và cách ghi giá trị, để thử việc tự chuẩn hóa ở trang Nhập dữ liệu (tải file lên là app tự chạy, không cần chọn gì). Tạo lại bằng `python scripts/make_import_samples.py`.

| File | Điểm khác biệt | Kết quả mong đợi |
|---|---|---|
| `tiki_label_studio.json` | Xuất từ Label Studio: review nằm trong `data`, mã là `data.id`, sản phẩm là `data.product`, không có nhóm sản phẩm | Lấy phần `data`; `id` thành Mã review; Nhóm sản phẩm hiện (Không rõ) và thẻ trạng thái có cảnh báo |
| `shopee_tieu_de_tieng_viet.csv` | Dấu chấm phẩy, tiêu đề tiếng Việt có dấu, số sao ghi "5 sao", sàn ghi "Shopee VN" | Nhận đủ 6 cột; "5 sao" thành 5; "Shopee VN" thành Shopee |
| `lazada_xlsx_khong_co_nguon.xlsx` | XLSX, tiêu đề camelCase (`reviewContent`, `categoryName`), không có cột nguồn | Nhận 5 cột; Nguồn tự điền "Lazada" theo tên file (có ghi chú trong thẻ trạng thái) |
| `shopee_crawl.jsonl` | JSONL phẳng giống file crawl của nhóm (`product_name`, `created_date`...) | Nhận đủ 6 cột, bỏ qua cột không dùng |
| `ten_cot_la.csv` | Tên cột `phan_hoi_khach_hang`, `diem`, không khớp bảng tên đồng nghĩa | Đoán cột review theo nội dung (có nhắc kiểm tra); `diem` nhận là Số sao |
