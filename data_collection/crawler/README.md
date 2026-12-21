# Thu thập dữ liệu review TMĐT (Chương 3.1)

Bộ script crawl review tiếng Việt từ **Tiki** (nguồn chính) và **Lazada** (nguồn phụ, dùng cho E10),
sau đó lọc, khử trùng và lấy mẫu cân bằng để đưa vào Label Studio.

```
crawler/
├── config.yaml          # mọi con số: ngành hàng, số sản phẩm, ngưỡng lọc, tỉ lệ lấy mẫu
├── common.py            # HTTP có retry/backoff, nghỉ ngẫu nhiên, ghi JSONL, checkpoint
├── crawl_tiki.py        # nguồn 1 – 12 ngành hàng
├── crawl_lazada.py      # nguồn 2 – 15 từ khóa sản phẩm
├── topic_hints.py       # từ khóa GỢI Ý chủ đề (chỉ để lấy mẫu, không phải nhãn)
├── build_dataset.py     # gộp → lọc → khử trùng → lấy mẫu → báo cáo
└── data/raw, data/processed
```

## Cách chạy

```bash
pip install -r requirements.txt

# 1) Chạy thử nhanh (2 ngành, 5 sản phẩm) để kiểm tra API còn hoạt động
python crawl_tiki.py --limit-categories 2 --products 5

# 2) Chạy đầy đủ (~3–5 giờ do nghỉ 1–2 giây giữa các request; dừng giữa chừng thì chạy lại, script tự chạy tiếp)
python crawl_tiki.py
python crawl_lazada.py         # nếu bị captcha: đặt LAZADA_COOKIE (xem đầu file)

# 3) Lọc + lấy mẫu
python build_dataset.py
```

Mỗi thành viên có thể chạy một phần (chia `categories` / `keywords` trong `config.yaml`) rồi gộp các thư mục
`data/raw/*.jsonl` lại. `build_dataset.py` tự khử trùng theo `review_id` và theo nội dung.

## Tính toán số lượng (vì sao crawl nhiều hơn mức cần)

| Mốc | Số lượng | Ghi chú |
|---|---|---|
| Nhãn cuối cần có | **≥ 5.000** | 6 lớp; mỗi lớp nhỏ vẫn còn ≥ 300–400 mẫu, test 15% vẫn có ≥ 50 mẫu/lớp |
| Mẫu đưa đi gán | 6.000 | dư 20% cho mẫu bị loại khi gán (spam, không hiểu, sai ngôn ngữ) |
| Pool sạch cần có | ≥ 15.000 | để quota chủ đề/sao/độ dài có đủ chỗ chọn |
| Crawl thô (có nội dung) | **30.000–40.000** | thực tế thường chỉ 35–50% sống sót qua bộ lọc |
| Cấu hình mặc định | Tiki 12 × 60 SP × ≤80 + Lazada 15 × 20 SP × ≤60 | tối đa ≈ 75.000 review, thực tế ít hơn vì nhiều SP không đủ review |

Nếu `build_dataset.py` báo pool < 6.000 → tăng `products_per_category` hoặc thêm từ khóa rồi crawl tiếp
(dữ liệu cũ được giữ, không crawl lại sản phẩm đã xong).

## Cách bảo đảm đa dạng chủ đề và độ dài

1. **Ngành hàng**: 12 ngành Tiki + 15 nhóm sản phẩm Lazada. Mỗi ngành sinh ra chủ đề khác nhau
   (điện tử → bảo hành/lỗi; thời trang → size/chất vải; bách hóa → hạn dùng/móp hộp; sách → móp gáy).
   Không ngành nào được vượt 15% mẫu.
2. **Sản phẩm**: khoảng 35% là sản phẩm điểm trung bình ≤ 4,3; phần còn lại chia đôi giữa sản phẩm nhiều review và sản phẩm chọn ngẫu nhiên.
   Mỗi sản phẩm tối đa 60 review trong pool.
3. **Số sao**: Tiki được crawl riêng review 1★, 2★, 3★ trước. Review chê giàu chủ đề Giao hàng / Đóng gói / CSKH,
   còn review 5★ chủ yếu nói về chất lượng.
4. **Chủ đề**: `topic_hints.py` gắn gợi ý bằng từ khóa. Lúc lấy mẫu, script bảo đảm mỗi chủ đề có ≥ 700 ứng viên
   và ~8% review không khớp từ khóa nào (ứng viên nhãn "Khác"). Gợi ý này **không** đưa vào Label Studio
   để không dẫn dắt người gán.
5. **Độ dài**: bỏ review < 4 từ ("ok", "tốt") và > 200 từ. Mục tiêu 30% ngắn (4–15 từ), 50% vừa (16–50), 20% dài (51–200).

## Bộ lọc (theo thứ tự, số liệu từng bước ghi vào `crawl_report.md`)

1. Bỏ review không có nội dung (Tiki có rất nhiều review chỉ có sao + tiêu đề tự sinh như "Cực kì hài lòng").
2. Chuẩn hóa Unicode NFC, gộp khoảng trắng; che `<PHONE>`, `<EMAIL>`, `<URL>`.
3. Độ dài 4–200 từ, ≥ 15 ký tự.
4. Bỏ rác: tỉ lệ chữ cái < 50%, ký tự lặp ≥ 7 lần, lặp từ quá nhiều, review "săn xu"/"cho đủ ký tự".
5. Khử trùng theo nội dung đã chuẩn hóa (bỏ dấu câu, khoảng trắng, chữ hoa).
6. Tối đa 60 review / sản phẩm.

## Đầu ra

- `labeling_sample.csv`: 6.000 dòng. Cột `batch`: 200 dòng `pilot` để **gán thử** và chỉnh hướng dẫn (mục 3.2), còn lại là `main`.
- `labeling_sample_labelstudio.json`: import thẳng vào Label Studio (`text`, `rating`, `source`, `category`).
- `clean_pool.csv`: toàn bộ review sạch, dùng để bổ sung nếu một lớp thiếu sau khi gán.
- `crawl_report.md`: bảng theo nguồn, phễu lọc, phân bố sao/độ dài/ngành, độ phủ chủ đề và % review nhiều chủ đề.
  Có thể chép thẳng vào báo cáo (bảng thống kê theo nguồn ở mục 3.1, mô tả dữ liệu ở mục 3.4).

## Pháp lý và đạo đức (ghi vào mục 3.1)

- Chỉ dùng các endpoint JSON công khai mà chính trang web gọi khi người dùng xem sản phẩm. Không đăng nhập,
  không vượt captcha tự động. Nghỉ 1–2 giây giữa các request, có backoff khi gặp lỗi 429/5xx.
- **Không lưu** tên, id, avatar người viết review. Số điện thoại/email trong nội dung bị che.
- Dữ liệu chỉ dùng cho mục đích học tập. Khi công khai repo, chỉ đưa script và dữ liệu đã ẩn danh/nhãn, ghi rõ nguồn.
- **Shopee không được crawl**: API của Shopee yêu cầu header ký số chống bot, muốn crawl phải vượt cơ chế này
  nên vi phạm điều khoản rõ hơn. Báo cáo nên nêu đây là giới hạn của bộ dữ liệu.

## Nếu API thay đổi

Các endpoint này không có tài liệu chính thức nên có thể đổi bất cứ lúc nào. Cách kiểm tra:
mở trang sản phẩm → F12 → tab Network → lọc `review` → xem URL và tham số mới rồi sửa hằng số
`REVIEW_URL` / `LISTING_URL` ở đầu file crawler. Tiki: nếu bộ lọc sao (`stars|1`) không còn tác dụng,
script tự phát hiện và chuyển sang lấy "all".

---

## Đoạn văn gợi ý cho mục 3.1 (sửa số liệu theo `crawl_report.md` thật)

> Dữ liệu được thu thập từ hai sàn TMĐT phổ biến tại Việt Nam là Tiki và Lazada trong tháng 11/2026,
> thông qua các API JSON công khai mà trang web sử dụng để hiển thị đánh giá. Với Tiki, nhóm chọn 12 ngành
> hàng cấp 1; trong mỗi ngành lấy tối đa 60 sản phẩm có ít nhất 15 đánh giá, trong đó khoảng 35% là sản phẩm
> có điểm trung bình ≤ 4,3 nhằm tăng tỉ lệ đánh giá tiêu cực, vốn thường nhắc tới giao hàng, đóng gói và
> chăm sóc khách hàng. Đánh giá 1–3 sao được thu thập riêng trước để tránh dữ liệu bị lệch về 5 sao.
> Với Lazada, nhóm tìm theo 15 từ khóa sản phẩm và lấy tối đa 20 sản phẩm cho mỗi từ khóa. Mỗi bản ghi gồm
> nội dung, số sao, ngày đánh giá, mã và tên sản phẩm, ngành hàng; nhóm không lưu bất kỳ thông tin nào về
> người viết. Sau khi thu được N_thô đánh giá có nội dung, nhóm loại các đánh giá quá ngắn (< 4 từ) hoặc
> quá dài (> 200 từ), đánh giá rác/spam và các bản trùng lặp, còn lại N_sạch đánh giá (Bảng 3.x). Từ tập này,
> 6.000 đánh giá được lấy mẫu phân tầng theo số sao, độ dài, ngành hàng và chủ đề gợi ý bằng từ khóa để đưa
> vào gán nhãn.
