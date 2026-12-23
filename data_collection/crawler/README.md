# Lọc mẫu và phân nhóm sản phẩm (mục 3.1)

Review được nhóm thu thập từ gian hàng chính hãng Lock&Lock trên Lazada, Shopee và Tiki. Thư mục này giữ các script
xử lý sau khi đã có review thô (mỗi dòng một review, định dạng JSONL):

| File | Việc làm | Mục báo cáo |
| --- | --- | --- |
| `select_800.py` | Chọn khoảng 800 review mỗi sàn: đủ các mức sao, bao phủ chủ đề, đa dạng độ dài, giới hạn số review mỗi sản phẩm | 3.1.2 |
| `build_dataset.py` | Hàm lọc dùng chung: bỏ review rỗng, quá ngắn hoặc quá dài, rác, trùng nội dung | 3.1.2 |
| `topic_hints.py` | Từ khóa gợi ý chủ đề, chỉ dùng để cân bằng khi lấy mẫu, không phải nhãn | 3.1.2 |
| `product_category.py` | Xếp sản phẩm vào 10 nhóm thống nhất theo từ khóa trong tên | 3.1.3 |
| `common.py`, `config.yaml` | Hàm đọc cấu hình dùng chung | |

Ví dụ:

```bash
pip install -r requirements.txt
python select_800.py duong_dan/reviews_tiki.jsonl --n 800 --ten tiki
```

Không lưu tên, mã tài khoản hay ảnh của người viết review.
