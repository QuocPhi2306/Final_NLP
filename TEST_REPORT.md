# Kết quả kiểm thử giao diện v3.7

## Cập nhật 22/12/2026 tối (v3.7: đổi thứ tự thanh bên theo luồng làm việc)

- Phạm vi: chỉ giao diện laptop (1440, 1366, 1280 px).
- Thay đổi: thanh bên xếp Nhập dữ liệu, So sánh mô hình, Tổng quan, Danh sách review (hằng `PAGES` trong app/components.py và danh sách `PAGES` trong NAV_JS ở app/app.py). Không đổi nội dung trang, bộ lọc, số liệu hay quy tắc 6.4. Trang mở đầu khi chưa có dữ liệu vẫn là Tổng quan và sau khi nạp file app vẫn tự chuyển sang Tổng quan.
- Unit test: 212 (211 đạt, 1 bỏ qua), số lượng không đổi. Hai test thanh bên được sửa để khẳng định đúng thứ tự mới, kể cả thứ tự thật trong HTML của thanh bên.
- Trình duyệt: các script kiểm thử đổi phép kiểm tra thứ tự menu sang thứ tự mới. Bộ kiểm thử đầy đủ chạy trên Gradio 6.34.0 và Gradio 5.49.1, không có phép kiểm tra nào lỗi (trang So sánh mô hình 87/87 ở 1440, 1366, 1280 px). Thêm 17/17 phép kiểm tra ở 3 độ rộng: thanh bên đúng 4 mục theo thứ tự mới, trang trống chỉ có nút Nhập dữ liệu, không tràn ngang, không lỗi JavaScript, và nạp file một dòng vẫn tự chuyển sang Tổng quan.
- Chưa kiểm thử: như v3.6 (torch và PhoBERT thật, Safari, Firefox, Windows).

## Cập nhật 22/12/2026 tối (v3.6: bỏ trang "Phân tích một review")

- Phạm vi: chỉ giao diện laptop (1440, 1366, 1280 px).
- Thay đổi: gỡ trang "Phân tích một review" khỏi thanh bên, app/app.py (trang, 5 ví dụ, hàm `run_one`), app/components.py (`single_empty`, `single_result`, nút "Thử một review" ở Tổng quan khi chưa có dữ liệu) và app/styles.css. Thanh bên còn bốn trang: Tổng quan, Danh sách review, Nhập dữ liệu, So sánh mô hình. Predictor contract, xử lý file, quy tắc 6.4, ngưỡng và số liệu không đổi.
- Chủ ý giữ: `RepoPredictor._text_views` vẫn dựng `clean` và `seg` (khoảng 1 ms mỗi review) dù giao diện không còn hiển thị; gỡ đi sẽ đụng Predictor contract và các test đang có, nên để lại.
- Unit test: 212 (211 đạt, 1 bỏ qua). Bỏ 4 test của trang một review (ghi chú xem lại, vạch ngưỡng, không có huy hiệu mock, CSS hàng nút ví dụ), test chống chèn mã HTML giữ phần bảng danh sách và bỏ phần tên mô hình; thêm 2 test khẳng định thanh bên đúng 4 trang và không còn dấu vết của trang trong mã và CSS.
- Trình duyệt: các script kiểm thử trình duyệt cũ có gọi trang đã bỏ nên được sửa (đổi từ 5 mục menu sang 4, bỏ phần kiểm tra hàng nút ví dụ, bỏ trang đó khỏi vòng kiểm tra tràn ngang, tương phản và mock); script e2e_real_reviews.py chỉ kiểm trang đã bỏ nên không còn dùng.
- Chưa kiểm thử: như v3.5 (torch và PhoBERT thật, Safari, Firefox, Windows).

## Cập nhật 22/12/2026 chiều (v3.5: bỏ chữ nhận xét do người viết code soạn khỏi trang So sánh mô hình)

- Phạm vi: chỉ giao diện laptop (1440, 1366, 1280 px).
- Thay đổi: bỏ câu kết luận, khuyến nghị tự động, khoảng tin cậy bootstrap (`paired_gap`, `BOOTSTRAP`), hai thẻ "Điều rút ra từ số liệu" và "Cách đọc và nguồn số liệu", nút "Dùng <mô hình> để chạy toàn bộ file", nhãn "Mặc định" trên hai bảng, nút ẩn `#lk-cmp-use` và các hàm liên quan (`insights`, `_verdict`, `_recommend_line`). Thẻ có kết quả chỉ có hai bảng số, một dòng chú thích cách đọc ô xám và nút "Chọn mô hình ở Nhập dữ liệu" (chỉ chuyển trang). Thẻ file chưa nhãn chỉ nói không tính được F1. Phần "Tham chiếu từ báo cáo" còn hai thẻ rộng toàn khung và một dòng ghi nguồn (file, ngày tạo, script). `compare_models` trả về chỉ số từng mô hình, không có `best`, `recommended`, `default`, `vs_default`.
- Số liệu không đổi: nạp file 2.916 review của nhóm vẫn cho đúng 438 review test và Macro-F1 LR 0,812, SVM 0,811, LightGBM 0,804, PhoBERT 0,802 (các cột còn lại trùng bảng chính thức).
- Unit test: 214 (213 đạt, 1 bỏ qua). Bỏ 9 test về khoảng tin cậy và khuyến nghị, thêm test khẳng định trang và thẻ không còn các nội dung đó.
- Trình duyệt, bản có 4 mô hình: trang tĩnh 87/87 phép kiểm tra (1440, 1366, 1280 px, Gradio 6.34.0) và 29/29 (1440 px, Gradio 5.49.1); thẻ trên file 31 phép kiểm tra cho 7 tình huống ở 1440, 1366, 1280 px (Gradio 6.34.0) và 1440 px (Gradio 5.49.1), đều PASS. Kịch bản đã viết lại cho luồng mới: không còn chữ khuyến nghị, kết luận, khoảng tin cậy hay nhãn Mặc định; nút "Chọn mô hình ở Nhập dữ liệu" chỉ chuyển trang; người dùng tự chọn PhoBERT hay LightGBM thì app chạy đúng mô hình đó, không bị kéo về Tổng quan lần hai. Bộ kiểm tra 4 mô hình cũ PASS trên cả hai bản Gradio.
- Chưa kiểm thử: như v3.4 (torch và PhoBERT thật, review mới có nhãn do người gán, thiếu data/processed/reviews_processed.csv trên máy nhóm, Safari, Firefox, Windows).
- Còn lại chủ ý chưa đổi: ô Mô hình ở Nhập dữ liệu vẫn có mục "Tự động" (chạy mô hình best_model trong model_card.json, hiện là SVM) và khối "Mô hình nghiên cứu" ở cuối thanh bên vẫn ghi tên mô hình đó, vì nạp file là tự chạy nên cần một mô hình bắt đầu.

## Cập nhật 22/12/2026 (thẻ "Trên file bạn vừa nạp" ở trang So sánh mô hình, v3.4)

- Phạm vi: chỉ giao diện laptop (1440, 1366, 1280 px); không kiểm thử điện thoại.
- v3.4.1 (chỉ đổi chữ, 22/12/2026 chiều): phần kết quả cố định của nhóm đổi tên thành "Tham chiếu từ báo cáo" kèm câu nói rõ không đổi theo file nạp; chip đầu thẻ đổi thành "Đã tách N review test từ M dòng của file" và "đã loại K review trùng với tập train/val". Unit test 223 đạt; e2e thẻ trên file chạy lại (kết quả ở dòng cuối mục này).
- Thay đổi: thẻ mới đầu trang So sánh mô hình (app/model_compare.py, app/model_eval.py mới). File nạp có đủ 5 cột nhãn thì tự chạy 4 mô hình trên các review mô hình chưa học và xếp hạng; file chưa có nhãn thì khuyến nghị theo test của nhóm; nút "Dùng <mô hình> để chạy toàn bộ file". `PredictionService.predict_models` và `seen_texts`, `RepoPredictor.predict_models` (một lượt PhoBERT cho cả 4 mô hình), `clean_texts`, `seen_clean_texts`. Predictor contract của `predict()`, quy tắc 6.4 và các trang cũ không đổi.
- Kiểm chứng với 4 mô hình thật của nhóm (đúng 10 file src/, model_card.json, joblib, embedding seed 42; chỉ PhoBERT thay bằng embedding đã lưu vì sandbox không có torch). Nạp file dữ liệu 2.916 review của nhóm: app nhận đủ 5 cột nhãn, bỏ 2.478 review trùng train/val, còn đúng 438 review test; Macro-F1 LR 0,812, SVM 0,811, LightGBM 0,804, PhoBERT 0,802 và các cột còn lại trùng bảng kết quả chính thức. Khoảng tin cậy 95% của chênh lệch LR và SVM là từ -0,008 đến 0,008 (gồm 0) nên khuyến nghị giữ SVM. Chỉ số của `model_eval.compute_metrics` trùng `src.evaluate.compute_metrics` (chênh 0 trên 4 bộ xác suất thật và 50 ma trận ngẫu nhiên). `predict_models` trùng `predict()` từng mô hình trên 60 review (0 chênh lệch) và chỉ gọi PhoBERT một lần thay vì bốn.
- Unit test: 223 đạt, 1 bỏ qua (tăng từ 163: 49 ở tests/test_model_eval.py, 11 ở test_repo_predictor.py).
- Trình duyệt, bản có 4 mô hình, Gradio 6.34.0 (1440, 1366, 1280 px) và Gradio 5.49.1 (1440 px): 31 phép kiểm tra cho 7 tình huống đều PASS. Gồm: chưa có dữ liệu; file có nhãn (tự chạy khi mở trang, bảng trùng số chính thức, chip 438/2.916/2.478, F1 từng chủ đề kèm số review, giữ SVM, quay lại trang không chạy lại); đổi sang PhoBERT ở Nhập dữ liệu thì hiện nút "Dùng SVM (LinearSVC) để chạy toàn bộ file", bấm nút thì chạy lại bằng SVM, sang Tổng quan, nút ẩn; dữ liệu mẫu (chưa nhãn) có thẻ khuyến nghị và nút khi đang chọn mô hình khác; file chưa nhãn 300 dòng; file có nhãn nhưng chỉ 12 dòng (báo cần ít nhất 30); file có nhãn gồm review mới (cảnh báo tập test dưới 200 review và chủ đề dưới 30 review); không tràn ngang, tên mô hình không rớt dòng; không lỗi JS. Bộ kiểm tra cũ: ô Mô hình 5 mục, nạp file, đổi sang PhoBERT, nhập dữ liệu (mock) đều PASS trên cả hai bản Gradio.
- Lỗi đã tìm thấy và sửa trong lúc làm: (1) Đổi mô hình ở Nhập dữ liệu làm Gradio gửi sự kiện hai lần nên app chạy lại file hai lần và kéo người dùng về Tổng quan lần thứ hai (có từ v3.2; với PhoBERT là tốn gấp đôi thời gian). Nay bỏ qua lần lặp khi kết quả đang hiện đã đúng lựa chọn và ngưỡng đó, và lượt bỏ qua giữ nguyên cờ chuyển trang (lần sửa đầu ghi đè cờ nên đôi khi không chuyển trang; bộ kiểm tra nhập dữ liệu cũ bắt được). (2) Trên Gradio 5.49.1, bước làm mới thẻ không chạy khi nối sau một bước chỉ có JavaScript (6.34 vẫn chạy); đã nối trực tiếp vào lượt phân tích. (3) Khoảng cách giữa chip và bảng, giữa hai bảng và sau cảnh báo bị dính nhau; đã sửa CSS. (4) Lỗi của bộ kiểm tra, không phải của app: chọn thẻ trang tĩnh theo chỉ số cũ, chờ cố định thay vì chờ kết quả, phải bấm nút xóa file trước khi tải file khác.
- Chưa kiểm thử: torch và transformers thật (thời gian chạy PhoBERT trên 1.000 review với CPU của nhóm chưa biết; app dùng một lượt PhoBERT chung nên chỉ tốn bằng một lần dự đoán), chỉ số trên review mới có nhãn do người gán (sandbox không có file như vậy; ảnh chụp có review mới dùng embedding giả nên số trong đó vô nghĩa và không đưa vào báo cáo), việc loại review trùng khi thiếu data/processed/reviews_processed.csv (có test đơn vị và có cảnh báo trên thẻ nhưng chưa thử trên máy nhóm), Safari, Firefox, Windows.

## Cập nhật 22/12/2026 (trang So sánh mô hình, v3.3)

- Phạm vi: chỉ giao diện laptop (1440, 1366, 1280 px); không kiểm thử điện thoại.
- Thay đổi: thêm trang thứ năm "So sánh mô hình" (app/model_compare.py), mục menu mới, script scripts/make_test_metrics.py và file app/assets/test_metrics.json. Các trang cũ, quy tắc 6.4 và dự đoán không đổi.
- Số liệu: tính lại từ `probs_{lr,svm,lgbm,phobert}_{test,val}.npy` đã lưu (seed 42) và nhãn thật của 438 review có `split == "test"` bằng `src.evaluate.compute_metrics` và `decide` của nhóm (ngưỡng 0,5, quy tắc 6.4). Macro-F1 test của cả 4 mô hình trùng `test_macro_f1` trong model_card.json đến 5 chữ số (LR 0,81204, SVM 0,81144, LightGBM 0,80369, PhoBERT 0,80209); Val Macro-F1 trùng `val_macro_f1`. Script có bước tự đối chiếu này và dừng nếu lệch.
- Lỗi đã gặp khi làm: lần chạy đầu của script báo LightGBM 0,82387 thay vì 0,80369. Nguyên nhân là mình chép nhầm file `probs_lgbm_test.npy` của một seed khác (thư mục tải lên có 6 bản mỗi loại, tên khác nhau ở tiền tố). Bước đối chiếu với model_card đã bắt được; sau khi dùng đúng file seed 42 thì khớp.
- Unit test: 163 đạt (143 cũ và 20 mới ở tests/test_model_compare.py).
- Trình duyệt, trang mới, 1440/1366/1280 px: 78/78 PASS (menu 5 mục, chỉ trang compare hiện, số trong bảng đúng, không rớt chữ ở ô bảng và nhãn, 20 thanh có độ dài đúng giá trị và nhãn số sau đầu thanh, 5 thanh đậm và 15 thanh xám, hai cột bằng nhau ở đáy, không tràn ngang, mở thẳng bằng #compare, thu gọn thanh bên, không lỗi JavaScript). Chạy lại toàn bộ bộ kiểm thử trình duyệt cũ (chế độ mock, 1440 px) trên Gradio 6.34.0 và 5.49.1, đã thêm trang mới vào các vòng lặp: tính năng 29/29, logo (không tràn ngang ở cả 5 trang, không lỗi JavaScript), quét tương phản 8 màn hình 0 chỗ thấp, hồi quy danh sách 18/18, bố cục 12/12, ngắt dòng ALL PASS, nhập dữ liệu ALL PASS; riêng 6.34.0 còn thẻ số sao, sắp xếp 11/11 và biểu đồ tròn ALL PASS. Trang mới cũng đã mở trên bộ chạy thật của nhóm (4 mô hình, không `--mock`; PhoBERT dùng embedding đã lưu): bảng 4 hàng, thanh bên ghi "Mô hình nghiên cứu", không có chữ mock, 26/26 phép kiểm tra đạt ở 1440 px; chạy scripts/make_test_metrics.py trong repo thử đó cho ra file số liệu y hệt file đi kèm gói.
- Lỗi của bộ kiểm thử (không phải của ứng dụng): lần chạy đầu 3 phép kiểm tra báo FAIL vì `.lk-card` cuối cùng trong trang giờ thuộc trang mới; đã giới hạn selector vào `#lk-p-single`. Vòng quét tương phản hết thời gian vì lặp qua trang mới rồi mới bấm nút của trang Phân tích; đã đổi thứ tự.
- Chưa kiểm thử: đối chiếu với bảng 7.4 của báo cáo (mình chưa có bảng này; nếu báo cáo dùng trung bình nhiều seed thì số sẽ khác); chạy script trên máy của nhóm (mình chạy trên các file probs đã tải lên); Safari, Firefox.

## Cập nhật 21/12/2026 (nối 4 mô hình thật qua src/ của nhóm)

- Phạm vi: chỉ giao diện laptop (1440 px); không kiểm thử điện thoại.
- Thay đổi: `app/repo_predictor.py` nối giao diện với `TopicPredictor` trong src/predictor.py. Ô Mô hình có 4 mô hình (Logistic Regression, SVM (LinearSVC), LightGBM, PhoBERT (học sâu)) và "Tự động" là mô hình tốt nhất trong model_card.json (SVM). 4 mô hình dùng chung một bản PhoBERT trong RAM. Lấy 5 cột xác suất `p_*` (không lấy cột cờ 0/1). Điền `text_clean` và `text_seg` bằng `src.preprocess` vì predict() của repo không trả về hai cột này.
- Đã chạy với đúng 10 file src/ nhóm gửi, `model_card.json`, `head.pt`, `lr/svm/lgbm.joblib` và embedding seed 42; chỉ phần PhoBERT (torch, transformers) được thay bằng embedding đã lưu vì sandbox không có torch.
  - Xác suất của cả 4 mô hình trên 876 review val và test (qua `TopicPredictor` và qua giao diện) khớp file `probs_*.npy` đã lưu, lệch tối đa 5×10⁻⁵ (predict() làm tròn 4 chữ số; 0 điểm đổi nhãn vì làm tròn). Nhãn cuối trùng `src.evaluate.decide` kể cả fallback; hàm `decide` của giao diện trùng `src.evaluate.decide` ở ngưỡng 0,3, 0,5, 0,7 trên 4.000 vector ngẫu nhiên.
  - Tiền xử lý thật (clean_text, underthesea 9.5.0) tái tạo đúng 2.916/2.916 dòng text_clean và text_seg trong reviews_processed.csv; `text_clean` và `text_seg` hiển thị trên giao diện khớp cột đã lưu.
  - PhoBERT dựng lại bằng numpy từ model.safetensors: embedding val.npy khớp ở sai số khoảng 10⁻⁶ với max_len 128 (6 review ngắn và 8 review dài hơn 128 token); với 256 lệch 0,1 đến 0,46. Tokenizer numpy cho số token trùng cột n_tokens (200/200 dòng).
  - Trình duyệt (Gradio 6.34.0): ô Mô hình đủ 5 mục ở cả trang Nhập dữ liệu và Phân tích một review; tải file tự sang Tổng quan; thẻ trạng thái ghi SVM (LinearSVC), không có chữ mock; chọn PhoBERT thì chạy lại và ghi "PhoBERT (học sâu)". Nhập 4 review thật của tập val (có fallback, nhiều nhãn, và hai mô hình bất đồng) ở trang một review với từng mô hình: 16/16 lần nhãn trên giao diện trùng nhãn từ xác suất lưu lúc huấn luyện. Không có lỗi JS.
- Unit test: 143 đạt (25 ở test_repo_predictor, 37 ở test_core, 24 ở test_flags, 22 ở test_theme, 35 ở test_importer). Test mới dùng bộ dự đoán giả có đúng bố cục cột của src/predictor.py (cờ 0/1 rồi p_*), kiểm tra dùng chung PhoBERT, danh sách rỗng, thiếu thư viện hoặc file .joblib, và điền text_clean/text_seg.
- Chạy lại toàn bộ bộ kiểm thử trình duyệt cũ (chế độ mock) trên Gradio 6.34.0 và 5.49.1 (1440 px): tính năng 28/28, logo, quét tương phản 0 chỗ thấp, thẻ số sao, sắp xếp 11/11, biểu đồ tròn ALL PASS, ngắt dòng ALL PASS, bố cục 12/12, nhập dữ liệu ALL PASS, hồi quy danh sách 18/18; bài thử 4 mô hình (Predictor giả) trên Gradio 5.49.1 ALL PASS.
- Lỗi đã gặp khi làm: (1) cột trần `giao_hang` (cờ 0/1) đứng trước `p_giao_hang` trong COLUMN_PATTERNS nên bộ nối báo "nhiều cột cùng chứa điểm"; đã đổi thứ tự ưu tiên và có test. (2) Phép thử đầu tiên báo 11 lỗi vì mình so tên nhãn dài trong model_card với tên hiển thị ngắn của giao diện ("Chất lượng", "CSKH"); lỗi nằm ở phép thử, đã sửa phép thử, giao diện không đổi.
- Chưa kiểm thử: chạy torch và transformers thật, GPU hoặc CPU của nhóm, thời gian chạy thật, bộ trọng số seed 43 đến 46, Safari, Firefox, Windows. Cần chạy một lần trên máy hoặc Colab của nhóm: `python app/app.py` rồi tải file và so một vài review với `python main.py predict`.
- Cần thống nhất: `src/config.py` mặc định `max_len = 256`, `batch_size = 16`, trong khi lần chạy đã lưu dùng 128 (model_card.json và phép kiểm tra embedding); README ví dụ `--batch-size 8 --max-len 128`. Giao diện không bị ảnh hưởng vì đọc 128 từ model_card.json.

## Cập nhật 21/12/2026 (ô chọn sàn có logo, thẻ trạng thái chỉ hiện sau khi nạp)

- Phạm vi: chỉ giao diện laptop (1440 px; ngắt dòng thử thêm ở 1366 và 1280 px); không kiểm thử điện thoại.
- Thay đổi: trang Nhập dữ liệu có hàng 4 ô chọn sàn theo thứ tự Shopee, TikTok Shop, Lazada, Tiki, mỗi ô có logo và dòng "Lần nhập gần nhất: giờ ngày · số review" (hoặc "Chưa có"). Chọn sàn là tùy chọn: chỉ dùng khi file không có cột nguồn, không chọn thì app tự nhận sàn từ cột source rồi từ tên file; có nút "Bỏ chọn sàn". Thẻ xanh "Đã phân tích ..." không còn hiện chữ "Chưa có dữ liệu" khi mở trang, chỉ xuất hiện sau khi nạp file.
- Logo: 4 file do nhóm gửi (Shopee bản có chữ, TikTok Shop, Lazada, Tiki) nằm ở app/assets/platforms/. Mình chỉ cắt viền và tách nền thành trong suốt (logo Shopee và TikTok Shop gốc có nền ô caro dính vào ảnh), không đổi màu hay hình dạng. Logo đã có tên sàn nên ô không in lại tên; sàn nào chưa có file logo thì ô hiện tên bằng chữ. Mỗi file nhỏ hơn 256 KB, logo hiển thị cao 72 px.
- Mô hình và Ngưỡng quyết định vẫn là hai ô luôn hiện cạnh nhau (không có mục "Tùy chọn nâng cao"). Ô Ngưỡng đang khóa ở 0,50 trừ khi chạy với --allow-threshold.
- Unit test: 118 đạt (35 ở test_importer, 37 ở test_core, 24 ở test_flags, 22 ở test_theme). Smoke test với file gán nhãn 2.937 dòng đạt.
- Trình duyệt: kịch bản mới e2e_platform_logo (cả 4 ô có logo, cùng hàng và cùng chiều cao, không in lại tên sàn, logo cao 72 px vừa khung, không lỗi JS) đạt; e2e_import (chọn sàn, nút Bỏ chọn sàn, nhãn lần nhập gần nhất theo từng ô, file lỗi, đổi mô hình) đạt.
- Chạy lại toàn bộ bộ kiểm thử trình duyệt trên Gradio 6.34.0 và 5.49.1 (1440 px) với logo cuối cùng, mỗi phiên bản: tính năng 28/28, logo Lock&Lock đạt, quét tương phản 0 chỗ thấp, thẻ số sao đạt, sắp xếp 11/11, biểu đồ tròn ALL PASS, ngắt dòng ALL PASS (1440, 1366, 1280 px), bố cục 12/12, nhập dữ liệu tự động ALL PASS, hồi quy danh sách 18/18; kịch bản ô sàn có logo ALL PASS ở cả hai bản.
- Lỗi đã gặp khi làm: script tách nền logo TikTok Shop lỗi chỉ số trục (đã sửa); logo TikTok Shop chữ rất nhỏ nên lúc đầu vẫn giữ dòng tên, sau đó bạn yêu cầu bỏ tên ở mọi ô nên bỏ cờ riêng từng sàn.
- Chưa kiểm thử: Safari, Firefox, Windows, Predictor thật (chưa có src/predictor.py và models/). Nhãn chủ đề hiện do mô hình mock (TF-IDF + LR huấn luyện nhanh từ file gán nhãn của nhóm) sinh ra, chỉ để thử giao diện, không phải kết quả PhoBERT, LR, SVM, LightGBM trong báo cáo. "Lần nhập gần nhất" chỉ lưu trong phiên đang mở và dữ liệu mẫu cũng cập nhật ô này.

## Cập nhật 21/12/2026 (trang Nhập dữ liệu tự chạy và tự chuẩn hóa)

- Phạm vi: chỉ giao diện laptop (1440 px); không kiểm thử điện thoại.
- Thay đổi: tải file lên (CSV, XLSX, JSON, JSONL) là app tự nhận cột, chuẩn hóa, phân tích rồi chuyển sang Tổng quan. Bỏ nút "Phân tích dữ liệu", bỏ các ô chọn cột và ô chọn sàn. Bên phải là một box "Dữ liệu gồm những gì". Mô hình và Ngưỡng quyết định giữ hai ô luôn hiện cạnh nhau dưới vùng thả file (ngưỡng khóa ở 0,50); đổi mô hình thì tự chạy lại dữ liệu đang xem. Một lần mình gộp hai ô này vào mục thu gọn "Tùy chọn nâng cao" mà không được yêu cầu; đã trả lại như cũ. Thiếu cột nguồn thì đoán sàn từ tên file khi tên file nhắc đúng một sàn.
- 114 unit test đạt (31 test mới ở tests/test_importer.py, 37 ở test_core, 24 ở test_flags, 22 ở test_theme). Smoke test với file gán nhãn 2.937 dòng đạt.
- Kiểm thử trình duyệt luồng mới (tests ngoài kho, kịch bản e2e_import): hộp mô tả dữ liệu, thẻ trạng thái ban đầu, vùng thả nêu đủ 4 định dạng, không còn nút hoặc ô chọn cũ; 5 file mẫu khác định dạng (Label Studio JSON, CSV chấm phẩy tiêu đề tiếng Việt, XLSX không có cột nguồn, JSONL phẳng, tên cột lạ) đều tự sang Tổng quan, chip cột đã nhận đúng, ghi chú và cảnh báo đúng; số sao "5 sao" thành 5 và "Shopee VN" thành Shopee trong danh sách; điền Lazada theo tên file; file hỏng và CSV thiếu cột text ở lại trang với thông báo tiếng Việt và dữ liệu cũ còn nguyên; đổi mô hình tự chạy lại file JSONL hoặc dữ liệu mẫu đang xem; không lỗi JavaScript. ALL PASS trên Gradio 6.34.0 và 5.49.1.
- Chạy lại toàn bộ bộ kiểm thử trình duyệt cũ trên hai bản Gradio: tính năng 28/28, logo, quét tương phản (0 chỗ thấp), thẻ số sao, sắp xếp 11/11, biểu đồ tròn, ngắt dòng, bố cục 12/12, hồi quy danh sách 18/18 đều đạt.
- Lỗi đã gặp khi làm: câu ghi chú "không có nguồn, đã điền..." bị đổi nhầm dấu phẩy thành dấu chấm (do đổi dấu ngăn nghìn cho cả câu); đã sửa và có test. Ở Gradio 5, chọn lại đúng mô hình đang chọn không phát sự kiện nên không chạy lại (đúng như mong đợi); kịch bản được sửa để chọn mô hình khác.
- Chưa kiểm thử: dữ liệu thật qua Predictor thật (chưa có src/predictor.py và models/ trong phiên này), Safari, Firefox, Windows, file .xls cũ (không hỗ trợ).
- Dữ liệu thật của nhóm đi qua bộ chuẩn hóa: các file Label Studio (Tiki, Lazada, Shopee), JSONL phẳng, JSON 400 dòng và file gán nhãn CSV đều tự nhận đúng cột. Hai file crawl dài hơn 5.000 dòng bị từ chối theo đúng giới hạn. Hai file JSON 400 dòng không có cột nguồn và file Tiki không có nhóm sản phẩm; file crawl Shopee thô có nhóm sản phẩm dạng "Shopee - tên ngành hàng" không thuộc 10 nhóm chuẩn.

## Cập nhật 21/12/2026 (hàng nút "Thử ví dụ" ở trang Phân tích một review)

- Phạm vi: chỉ giao diện laptop (1440, 1366 và 1280 px); không kiểm thử điện thoại.
- Lỗi: 5 nút ví dụ cần 457 px nhưng khung chỉ có 435 px (1440), 406 px (1366) và 372 px (1280), nên nút "Review ngắn" rớt xuống dòng dưới một mình ở cả ba độ rộng.
- Cách sửa: lưới 6 cột; 3 nút hàng trên (mỗi nút 2 cột), 2 nút hàng dưới (mỗi nút 3 cột), giãn kín chiều ngang khung, chữ trong nút không xuống dòng. Nội dung các nút và hành vi bấm không đổi.
- Trình duyệt: ở 1440, 1366 và 1280 px đều xếp đúng 3 + 2, mép trái và mép phải khớp khung (lệch 0 px), nút cao bằng nhau, không bị cắt chữ, không tràn ngang. Bấm "Review ngắn" và "CSKH" điền đúng nội dung vào ô review, bấm Phân tích vẫn ra kết quả.
- 83 unit test đạt (thêm test quy tắc CSS của lưới nút ví dụ).
- Chạy lại toàn bộ bộ kiểm thử trình duyệt trên Gradio 6.34.0 và 5.49.1: tính năng 27/27, sắp xếp 11/11, biểu đồ tròn ALL PASS, ngắt dòng và nút ví dụ ALL PASS, bố cục 12/12, hồi quy danh sách 18/18, logo, tương phản, thẻ số sao đều đạt; 0 FAIL, 0 LOW.

## Cập nhật 21/12/2026 (sửa cách xuống dòng trong bảng Danh sách review)

- Phạm vi: chỉ giao diện laptop (1440, 1366 và 1280 px); không kiểm thử điện thoại.
- Lỗi: tên nhóm sản phẩm dài bị rớt chữ lẻ ("Hộp đựng thực / phẩm") vì cột chỉ rộng 15%. Cách sửa: cột Nhóm sản phẩm rộng 22% (Review 31%, Chủ đề dự đoán 19%), nên tên dài nhất ("Đồ điện gia dụng nhà bếp") nằm gọn một dòng ở cả ba độ rộng; nếu dữ liệu có tên dài hơn thì `text-wrap: balance` chia đều hai dòng thay vì để một từ lẻ.
- Cùng loại lỗi ở cột Chủ đề dự đoán: lý do "Cần xem lại" mỗi lý do một dòng (bỏ dấu "·" nối, hết cảnh "ngưỡng" rớt một mình); các bộ phận ngăn cách bằng dấu phẩy và chỉ xuống dòng giữa các bộ phận, không cắt ngang tên ("Kho & đóng gói," / "Chăm sóc khách hàng").
- Trình duyệt: đo mọi ô trên trang đầu: 10/10 tên nhóm một dòng ở 1440, 1366, 1280 px (trước khi sửa, tên dài nhất rộng hơn cột ở 1280 px); 41 cụm bộ phận không bị cắt; không dòng lý do nào rớt chữ lẻ; không tràn ngang.
- 82 unit test đạt (thêm test cấu trúc lý do và bộ phận, quy tắc CSS ngắt dòng).
- Chạy lại toàn bộ bộ kiểm thử trình duyệt trên Gradio 6.34.0 và 5.49.1: tính năng 27/27, sắp xếp 11/11, biểu đồ tròn ALL PASS, ngắt dòng ALL PASS, bố cục 12/12, hồi quy danh sách 18/18, logo, tương phản, thẻ số sao đều đạt; 0 FAIL, 0 LOW.
- Chưa kiểm thử: Safari, Firefox (`text-wrap: balance` cần Safari 17.5 trở lên, Firefox 121 trở lên; bản cũ hơn vẫn xuống dòng bình thường).

## Cập nhật 21/12/2026 (cột "Nhóm sản phẩm" thay cho cột "Sản phẩm")

- Cột thứ 3 của bảng Danh sách review đổi tên "Sản phẩm" thành "Nhóm sản phẩm" và chỉ hiện nhóm sản phẩm (cột `category`). Dòng tên sản phẩm (cột `product`) bỏ khỏi bảng vì nhiều dòng không có tên nên ô hiện dấu "—" trống; trong 25 dòng đầu của dữ liệu mẫu không còn ô trống nào.
- Tên sản phẩm (nếu file có) vẫn nằm trong dữ liệu xuất, trong tìm kiếm và trong quy tắc loại dòng trùng. Ô Tìm kiếm đổi chữ gợi ý thành "Tìm theo nội dung review". Dòng mô tả cột `product` ở trang Nhập dữ liệu sửa lại cho khớp.
- 81 unit test đạt (thêm test: tiêu đề cột, ô chỉ chứa nhóm sản phẩm, không còn tên sản phẩm hay dấu "—" trong ô này, tìm kiếm vẫn khớp tên sản phẩm).
- Trình duyệt (Gradio 6.34.0 và 5.49.1, 1440 px): chạy lại toàn bộ bộ kiểm thử, kết quả mỗi phiên bản: tính năng 27/27, sắp xếp theo điểm đánh giá 11/11, biểu đồ tròn chủ đề ALL PASS, bố cục 12/12, hồi quy danh sách 18/18, logo, tương phản và thẻ số sao đều đạt; 0 FAIL, 0 LOW, không có lỗi JavaScript.

## Cập nhật 21/12/2026 (biểu đồ tròn cho "Chủ đề được nhắc nhiều nhất")

- Phạm vi: chỉ giao diện laptop (1440 px); không kiểm thử điện thoại.
- Thẻ "Chủ đề được nhắc nhiều nhất" ở Tổng quan đổi từ thanh ngang sang biểu đồ tròn dạng vòng. Lý do kỹ thuật: bài toán đa nhãn nên tỉ lệ "% review nhắc từng chủ đề" cộng lại 163% (trung bình 1,63 chủ đề mỗi review, 586 review mẫu), không thể vẽ thành các lát tròn cộng đúng 100%. Lát tròn vì vậy dùng **tỷ trọng lượt nhắc** (số lượt nhắc của chủ đề / tổng lượt nhắc; 958 lượt trong dữ liệu mẫu), cộng đúng 100%. Bảng bên cạnh giữ cả ba số: số review, % review nhắc đến (cộng được hơn 100%), tỷ trọng lượt nhắc.
- Hai con số khác nhau cho cùng một chủ đề (ví dụ Chất lượng: 81,1% review nhắc đến, nhưng chiếm 49,6% lượt nhắc) là có chủ ý; chú thích dưới thẻ giải thích. Thẻ tóm tắt đen phía trên vẫn dùng % review.
- Hàng chủ đề xếp giảm dần theo tỷ trọng; một chủ đề chiếm hết thì vẽ vòng kín; không có lượt nhắc thì vòng xám và số 0. Lát cách nhau khe 2 px, bảng đi kèm đóng vai trò bảng số liệu cho người không phân biệt được màu.
- Bảng màu 5 chủ đề chạy `validate_palette.js` (chế độ sáng, nền trắng): không có mục nào FAIL; ΔE CVD thấp nhất 10,8; cảnh báo độ tương phản dưới 3:1 của xanh lục, vàng, hồng được xử lý bằng nhãn chữ và bảng số liệu ngay cạnh.
- 80 unit test đạt (thêm 4 test: lát cộng 100% và % review vượt 100%, lát lớn nhất bắt đầu ở 12 giờ và bảng xếp hạng đúng, một chủ đề / không dữ liệu, Tổng quan dùng biểu đồ tròn).
- Trình duyệt (Gradio 6.34.0 và 5.49.1, 1440 px): kịch bản mới 12 kiểm tra × 3 trạng thái (Tất cả, lọc Shopee, quay lại Tất cả) đều đạt; các kịch bản cũ không đổi (27/27, 11/11, 12/12, 18/18, logo, tương phản, thẻ số sao). Không có lỗi JavaScript.
- Hàm `_nice_domain` (trục thanh ngang) không còn dùng nên đã xóa; các quy tắc CSS `.lk-bar-row` cũ còn trong styles.css nhưng không có phần tử nào dùng.
- Chưa kiểm thử: Safari, Firefox, Windows, Predictor thật, thư mục `models/`.

## Cập nhật 21/12/2026 (sắp xếp theo Điểm đánh giá, đổi tên cột)

- Phạm vi: chỉ giao diện laptop (1440 px) theo yêu cầu của nhóm; không kiểm thử điện thoại.
- Ô "Sắp xếp" đổi thành "Sắp xếp theo" với 2 mục: "Điểm từ thấp đến cao" (mặc định) và "Điểm từ cao đến thấp", theo số sao khách chấm. Review thiếu số sao xuống cuối, cùng số sao giữ thứ tự trong file. Ô được nới rộng để không cắt chữ.
- Bảng review: số sao tách khỏi ô Nguồn thành cột "Điểm đánh giá"; cột "Điểm cao nhất" đổi tên "Điểm mô hình" (vì đó là điểm mô hình, không phải số sao khách chấm). Trang một review đổi "Điểm cao nhất" thành "Điểm mô hình cao nhất" cho thống nhất.
- Nút "Xem review cần xem lại" ở Tổng quan nay dùng sắp xếp mặc định (thấp đến cao) thay vì "Cần xem lại trước". Kiểu sắp xếp đó và các kiểu điểm mô hình, nhiều chủ đề, review dài vẫn chạy trong `apply_filters` (có test) nhưng không hiện trên giao diện.
- 76 unit test đạt (thêm test: sắp xếp thấp đến cao và cao đến thấp có xử lý thiếu số sao, tên cột bảng, sao không còn trong ô Nguồn, nhãn và mặc định của ô sắp xếp, độ rộng ô).
- Trình duyệt (Gradio 6.34.0 và 5.49.1, 1440 px): kịch bản mới kiểm tra tên cột, ô chỉ có đúng 2 mục, mặc định thấp đến cao, cao đến thấp, kết hợp lọc Vận chuyển, trang 2, nút Xem review cần xem lại. Các kịch bản cũ dùng ô Sắp xếp được sửa theo (lọc "Cần xem lại" thay cho sắp xếp "Cần xem lại trước").
- Các ảnh "mô phỏng duyệt" (cột Duyệt, menu Chuyển bộ phận, trạng thái Đã duyệt) chèn vào trang thật bằng script khi chụp, không có trong code. Cột Duyệt mô phỏng chụp trước khi đổi cột nên chưa phản ánh cột Điểm đánh giá mới.
- Giới hạn: nếu file không có cột `rating` thì cột Điểm đánh giá chỉ hiện dấu gạch và hai kiểu sắp xếp không đổi thứ tự.


## Cập nhật 21/12/2026 (đưa ô Bộ phận lên đầu bộ lọc)

- Phạm vi: chỉ giao diện laptop (1440 px) theo yêu cầu của nhóm; không kiểm thử điện thoại ở lượt này. Một quy tắc CSS cho điện thoại (Sắp xếp và Nhóm sản phẩm chiếm cả hàng) đã được thêm trước khi có yêu cầu bỏ phần điện thoại, mới xem một ảnh chụp, chưa chạy bộ kiểm thử.
- Thứ tự ô lọc mới: Bộ phận (viền đậm), Sắp xếp, Chủ đề / trạng thái, Nguồn, Nhóm sản phẩm, Tìm kiếm ở hàng dưới. Hàm lọc và sắp xếp không đổi, chỉ đổi thứ tự dựng ô.
- Thêm 2 test (FilterOrderTests): thứ tự dựng ô trong app.py và quy tắc CSS của hàng lọc. Tổng 70 unit test.
- Các ảnh "mô phỏng duyệt" (cột Duyệt, menu Chuyển bộ phận, trạng thái Đã duyệt) được chèn vào trang thật bằng script khi chụp, không nằm trong code và chưa có chức năng tương ứng.
- Điểm yếu đã thấy khi chụp: cột "Điểm cao nhất" lấy điểm lớn nhất của cả 5 chủ đề, không phải điểm riêng của bộ phận đang xem (ví dụ trong hàng đợi Vận chuyển có review hiện 0,912 với thanh màu Chất lượng). Chưa sửa; chờ nhóm quyết định kiểu sắp xếp theo bộ phận.


## Cập nhật 21/12/2026 (sau góp ý về căn lề và chiều cao)

- Dòng chân trang ("Ứng dụng minh họa đồ án…") căn giữa thay vì căn trái (`.lk-foot{text-align:center}`).
- Trang Nhập dữ liệu: hai khung (tải file và Định dạng file) cao bằng nhau. Hàng dùng `align-items:stretch`, khung Định dạng file lấp đầy cột phải, vùng thả file ở khung trái nhận phần chênh lệch. Khi đã chọn file, vùng thả giữ khung nét đứt và để dòng tên file ở giữa (dùng `:has`, trình duyệt cũ hơn thì giữ kiểu cũ).
- Dòng file đã chọn (sau góp ý "box này chưa ổn"): thay dòng tên file lệch trái, dung lượng sát phải bằng bố cục xếp giữa như trạng thái trống: biểu tượng file, tên file đậm, dung lượng (vẫn là liên kết tải về), dòng gợi ý "Bấm × ở góc để chọn file khác". Tên quá dài bị cắt bằng dấu ba chấm và giữ đuôi `.csv`. Đã chụp và đo với tên ngắn và tên dài trên Gradio 6.34.0 và 5.49.1 ở 1440 và 390 px: tên file nằm đúng giữa khung, không tràn ngang, hai khung vẫn cao bằng nhau.
- Lỗi của chính lần sửa đầu: quy tắc `flex` đặt nhầm lên chính cột phải làm hàng xuống dòng, hai khung xếp chồng. Phép kiểm tra đầu chỉ so chiều cao nên không bắt được. Đã thêm phép kiểm tra hai khung cùng hàng (đầu khung lệch dưới 2 px) và unit test chặn selector sai.
- 68 unit test đạt (thêm 2 test bố cục; test về dòng file nằm trong test_theme.py). Bộ trình duyệt chạy lại trên Gradio 6.34.0 và 5.49.1 ở 1440 và 390 px: 27/27 tính năng, quét tương phản, logo, thẻ số sao, hồi quy danh sách 17/17, bố cục mới 12/12 (1440 px) và 9/9 (390 px); 58 dòng PASS, 0 FAIL. Riêng bố cục cũng đạt ở 1100 px trên Gradio 6.
- Chưa kiểm tra: Safari, Firefox, Windows. Ở màn hẹp (dưới khoảng 900 px) hai khung xếp dọc nên không cần cao bằng nhau.

Các mục bên dưới là kết quả của lần kiểm thử v3.2 trước đó (66 unit test).

Phạm vi: v3.2 đổi giao diện sang trắng đen, bỏ các thông báo "chế độ mock" khỏi màn hình, gắn logo Lock&Lock do nhóm cung cấp (app/assets/logo.png) và sửa lỗi bố cục của thẻ "Số sao theo chủ đề" mà v3.1 gây ra. Logic dự đoán, cờ "cần xem lại", ánh xạ bộ phận, quy tắc 6.4 và định dạng file xuất không đổi (file xuất vẫn ghi prediction_mode = mock hoặc research).

Môi trường kiểm thử (ngày 21/12/2026): máy Linux, Python 3.13.18, scikit-learn 1.9.1, Chrome headless điều khiển bằng Playwright, mô hình mock TF-IDF + Logistic Regression huấn luyện trên data/du_lieu_gan_nhan.csv. Ba cấu hình thư viện: (A) pandas 3.0.5 + Gradio 6.34.0, (B) pandas 2.3.3 + Gradio 6.34.0, (C) pandas 2.3.3 + Gradio 5.49.1.

## Đã chạy và đạt

| Kiểm thử | Kết quả |
|---|---|
| 66 unit test (27 của v3 ở tests/test_core.py, 23 của v3.1 ở tests/test_flags.py, 16 mới ở tests/test_theme.py: không còn nội dung mock nhưng file xuất vẫn ghi prediction_mode, chỗ gắn logo, thang xám của bảng nhiệt, không còn màu cam hay màu chữ cũ trong CSS và theme, chặn lỗi trùng tên lớp CSS) | PASS trên cả ba cấu hình A, B, C |
| scripts/smoke_test.py với dữ liệu thật 2.937 review (2.937 review hợp lệ, 5 nhãn, ba cột xuất của v3.1, xuất CSV UTF-8 BOM, dựng Blocks) | PASS trên A, B, C |
| Bộ 27 phép kiểm tra trình duyệt cho tính năng của v3.1 (cờ cần xem lại, bộ phận, bộ lọc, tải danh sách, nhảy từ Tổng quan, CSV lỗi, một review, không tràn ngang, không lỗi JavaScript) chạy lại trên giao diện mới | 27/27 PASS ở 1440 px và 390 px, trên Gradio 6.34.0 và 5.49.1 |
| Bộ 17 phép kiểm tra hồi quy của danh sách (tìm kiếm, lọc Giá cả / Tiki / Bình giữ nhiệt, sắp xếp, phân trang, mở rộng review, thu gọn thanh bên) | 17/17 PASS ở 1440 px trên cả hai bản Gradio. Ở 390 px (chạy trước khi thêm logo): 15 phép kiểm tra đầu đều đạt; phép thu gọn thanh bên không áp dụng vì nút này được ẩn có chủ đề dưới 900 px |
| Bộ phép kiểm tra logo: logo tải được (1359×246 px), có alt "Lock&Lock", cao 34 px và nằm gọn trong thanh bên, giữ nguyên tỉ lệ, thanh bên thu gọn thì ẩn logo ngang và hiện biểu tượng chung, không tràn ngang ở 4 trang, không lỗi JavaScript | PASS: 10/10 ở 1440 px và 9/9 ở 390 px (không có phép thu gọn), trên cả hai bản Gradio |
| Quét tương phản tự động ở 7 màn hình (Tổng quan trống, Nhập dữ liệu trống và đã phân tích, Tổng quan, Danh sách review, Phân tích một review trước và sau khi phân tích): so màu chữ và nét biểu tượng thực tế với nền thực tế, ngưỡng 4,5:1 cho chữ thường, 3:1 cho chữ lớn và biểu tượng | 0 chỗ thấp ở 1440 px và 390 px, trên cả hai bản Gradio. Loại trừ có chủ đích: dòng chữ tiếng Anh "Drop File Here" của Gradio (đã ẩn, thay bằng dòng tiếng Việt), ngôi sao trang trí ở cột số sao (số sao nằm ngay bên cạnh, tương phản khoảng 2,8:1), hình tô màu cố định như logo và hình minh họa ở thẻ đầu trang |
| Kiểm tra bố cục thẻ "Số sao theo chủ đề": đủ 5 hàng, xếp dọc, nằm gọn trong thẻ | PASS ở 1440 px và 390 px trên cả hai bản Gradio. Chạy cùng phép kiểm tra trên bản v3.1 cũ thì FAIL (5 hàng nằm chung một dòng, tràn ra ngoài thẻ), tức là phép kiểm tra bắt được lỗi |
| Khung gắn logo và favicon, thử bằng một logo giả và favicon giả trong bản sao tạm (không nằm trong bản giao) | Logo giả hiện ở thanh bên mở rộng, ở thanh trên màn hình hẹp và biến thành biểu tượng chung khi thanh bên thu gọn; /favicon.ico trả về đúng file đặt trong app/assets. Chỉ thử trên Gradio 6.34.0 |
| Ảnh chụp 14 ảnh ở 1440 px và 390 px (Tổng quan trống và có dữ liệu, Nhập dữ liệu, Danh sách review, bộ lọc bộ phận, một review, thẻ số sao) | Đã xem; bố cục đúng sau khi sửa các lỗi dưới đây |

Số liệu hiển thị khi chạy mock (586 review mẫu, 88 review cần xem lại, v.v.) chỉ để thử giao diện, không phải kết quả nghiên cứu. Từ v3.2 màn hình không còn nhãn nào nói rõ điều này, nên không dùng ảnh chụp màn hình mock như kết quả nghiên cứu.

## Lỗi đã tìm thấy và sửa trong lúc làm v3.2

- Thẻ "Số sao theo chủ đề" bị vỡ ở bản v3.1 (chỉ thấy 3 trong 5 chủ đề, chữ bị cắt): lỗi do mình thêm ở v3.1, đặt trùng tên lớp CSS .lk-dots với khung của biểu đồ này nên các hàng bị xếp ngang. Đã đổi lớp của thẻ bộ phận thành .lk-dept-dots và thêm test chặn.
- Chữ và biểu tượng đen trên nền đen (mục đang chọn ở thanh bên, biểu tượng trong thẻ đầu trang): Gradio ép màu chữ của nền lên mọi phần tử con trong HTML, kể cả hình bên trong biểu tượng, nên màu trắng đặt ở phần tử cha không có tác dụng. Đã ép thừa kế màu cho các ô nền đen; phép quét tương phản dùng màu nét vẽ thực tế để bắt trường hợp này.
- Theme Gradio trong app/app.py còn màu cam và màu chữ ấm cũ (#1c1b19): đã đổi sang thang xám đen, thêm test quét màu cũ.
- Ô bảng nhiệt ở khoảng xám giữa (khoảng 70% giá trị) chỉ đạt 4,2–4,3:1 với chữ trắng hoặc gần đen: màu chữ nay là trắng hoặc đen thuần, chọn bên tốt hơn, luôn từ 4,58:1.
- Dòng chữ phụ mặc định của Gradio (ví dụ "Ngưỡng 0,50 là cấu hình nghiên cứu", nhãn 0 và 1 của thanh trượt) chỉ đạt 2,5:1: đã đổi sang #666666 (khoảng 5,7:1).

## Chưa kiểm thử và chưa sửa

| Hạng mục | Tình trạng |
|---|---|
| Ghép Predictor thật và models/ của nhóm; điểm của SVM và LightGBM | CHƯA CHẠY: chưa có src/predictor.py và artifacts |
| Colab và tùy chọn --share | CHƯA CHẠY |
| Chạy mã trên Python 3.10–3.12 và trên Windows | CHƯA CHẠY: chỉ chạy thật trên Python 3.13 (Linux); Python 3.10 mới chỉ phân tích cú pháp |
| Trình duyệt Firefox, Safari, Edge; trình đọc màn hình; in trang | CHƯA CHẠY: chỉ thử Chromium |
| Gradio 5.0–5.48 và 6.35 trở lên | CHƯA CHẠY: chỉ thử đúng hai bản 5.49.1 và 6.34.0 |
| Chữ trong các ô thả xuống bị cắt ở bộ lọc trên điện thoại ("Tất cả bộ ph…", "Cần xem lại …") | CHƯA SỬA: lỗi xuất hiện từ khi v3.1 thêm ô Bộ phận |
| Tooltip của thanh biểu đồ có thể chồng lên dòng phụ đề của thẻ khi rê chuột | CHƯA SỬA: lỗi cũ từ v3, không gặp trong ảnh chụp lần này vì không rê chuột |
| Favicon | CHƯA CÓ: cần bản vuông chính thức; logo chữ ngang không thu nhỏ vừa tab |
| Logo ở nền không phải trắng | KHÔNG ÁP DỤNG: logo chữ đen nền trong suốt, chỉ đặt trên thanh bên và thanh trên màu trắng |
| So sánh nhiều thuật toán, danh sách 1–2 sao ưu tiên xử lý, chuyển review thật sang bộ phận | CHƯA LÀM |

---

## Phụ lục A: kết quả kiểm thử của v3.1 (trước v3.2)

Ghi chú: báo cáo này viết khi v3.1 còn lỗi bố cục ở thẻ "Số sao theo chủ đề" (chi tiết ở phần v3.2 phía trên); các phép kiểm tra lúc đó không bắt được lỗi này.

Phạm vi: v3.1 thêm cờ "cần xem lại", ánh xạ chủ đề → bộ phận, bộ lọc Bộ phận và "Cần xem lại", sắp xếp "Cần xem lại trước", nút "Tải danh sách đang lọc", nút "Xem review cần xem lại" cùng các thẻ mới ở Tổng quan và Phân tích một review. Predictor contract, cách đọc CSV, công thức thống kê và quy tắc 6.4 không đổi; cờ không bao giờ đổi nhãn được chọn.

Môi trường kiểm thử (ngày 21/12/2026): máy Linux, Python 3.13.18, scikit-learn 1.9.1, Chrome headless điều khiển bằng Playwright, mô hình mock TF-IDF + Logistic Regression huấn luyện trên data/du_lieu_gan_nhan.csv. Ba cấu hình thư viện: (A) pandas 3.0.5 + Gradio 6.34.0, (B) pandas 2.3.3 + Gradio 6.34.0, (C) pandas 2.3.3 + Gradio 5.49.1.

### Đã chạy và đạt

| Kiểm thử | Kết quả |
|---|---|
| 50 unit test (27 của v3 ở tests/test_core.py và 23 mới ở tests/test_flags.py) | PASS trên cả ba cấu hình A, B, C |
| scripts/smoke_test.py với dữ liệu thật 2.937 review: 2.937 review hợp lệ, 5 nhãn, ba cột xuất mới, số review cần xem lại khớp tổng cột can_xem_lai, đủ bộ phận, xuất CSV UTF-8 BOM, dựng Blocks | PASS trên A, B, C |
| Phân tích cú pháp mọi file .py ở app/, src/, scripts/, tests/ theo ngữ pháp Python 3.10 | PASS (chỉ phân tích cú pháp, chưa chạy trên Python 3.10) |
| Kiểm tra đột biến: tạm sửa sai năm chỗ trong mã rồi chạy lại bộ test (đổi "<" thành "<=" ở luật sát ngưỡng; bỏ bước làm tròn khi so với ngưỡng; đổi "≤ 3 từ" thành "< 3 từ"; đảo chiều sắp xếp theo độ sát ngưỡng; để bộ lọc bộ phận không làm gì) | Cả năm lần đều bị test bắt (lần lượt 3, 3, 2, 1, 1 test thất bại); đã khôi phục mã gốc và bộ 50 test đạt lại |
| Bộ 27 phép kiểm tra trình duyệt cho tính năng mới: nút "Xem review cần xem lại" khóa khi chưa có dữ liệu; thẻ "Bộ phận cần xử lý" và "Review cần xem lại"; KPI "Cần xem lại" thay thẻ fallback; nhảy sang danh sách, số review sau khi nhảy bằng số trên thẻ (88 = 88) và mọi dòng đều có cờ; file tải về có UTF-8 BOM, đủ số dòng đang lọc, can_xem_lai = 1, có cột bo_phan_lien_quan và ly_do_xem_lai, không có cột phụ; lọc bộ phận Vận chuyển (160 review, file tải về 160/160 đúng bộ phận); sắp "Cần xem lại trước"; chọn nguồn Shopee ở Tổng quan rồi nhảy giữ đúng nguồn; CSV lỗi vẫn giữ dữ liệu cũ ở Tổng quan và danh sách; kết quả một review có dòng bộ phận và ghi chú xem lại; không tràn ngang ở 4 trang; không có lỗi JavaScript | 27/27 PASS ở 1440 px và 390 px trên Gradio 6.34.0; 27/27 PASS ở 1440 px và 390 px trên Gradio 5.49.1 |
| Bộ 17 phép kiểm tra hồi quy cho danh sách (vì v3.1 đổi bố cục bộ lọc và số đầu ra của các hàm lọc): 586 review và 25 dòng mỗi trang; tìm "giao hàng" ra 134, gõ hoa không dấu cho cùng kết quả, từ không có cho trạng thái rỗng, xóa ô tìm kiếm hoặc Ctrl+A rồi Backspace về 586; lọc Giá cả (95), nguồn Tiki (159), nhóm Bình giữ nhiệt (143); sắp điểm cao nhất giảm dần đúng thứ tự; phân trang (Trước khóa ở trang 1, Sau sang "26–50", cỡ trang 50 ra 50 dòng); nhấn review để mở rộng; thu gọn rồi mở lại thanh bên; không có lỗi JavaScript | 17/17 PASS ở 1440 px trên Gradio 6.34.0 và 5.49.1. Ở 390 px trên 6.34.0: 15/15 PASS cho phần danh sách (hai phép kiểm tra còn lại không chạy ở 390 px, xem mục Chưa kiểm thử) |
| Ảnh chụp: Tổng quan, danh sách đã lọc "Cần xem lại", kết quả một review ở 1440 px trên Gradio 6.34.0; danh sách đã lọc ở 1440 px trên Gradio 5.49.1; các thẻ ở 390 px | Đã xem; bố cục đúng sau khi sửa các lỗi tìm thấy |

Số liệu từ dữ liệu mẫu 586 review (chỉ để thử giao diện): 88 review (15,0%) bị đánh dấu cần xem lại, gồm 4 dùng fallback, 83 sát ngưỡng và 3 quá ngắn (một review có thể có nhiều lý do); số review theo bộ phận: Sản phẩm & QC 475, Vận chuyển 160, Kho & đóng gói 120, Chăm sóc khách hàng 108, Kinh doanh 95. Mô hình mock được huấn luyện trên chính các review này nên quá tự tin; các con số trên không phải kết quả nghiên cứu. Với toàn bộ 2.937 review và mock, mốc ±0,05 đánh dấu khoảng 15,7% (fallback 0,6%, từ 3 từ trở xuống 0,3%), còn mốc ±0,10 đánh dấu khoảng 30%, nên mốc mặc định là ±0,05.

### Lỗi đã tìm thấy và sửa trong lúc làm v3.1

Bộ lọc có thêm ô Bộ phận khiến chữ trong các ô thả xuống bị cắt khi cả sáu ô nằm trên một hàng; nay ô tìm kiếm chiếm một hàng riêng và năm ô thả xuống chia đều. Các cột số trong bảng lý do ở thẻ "Review cần xem lại" dính vào nhau ("8314,2%"); nay có khoảng đệm ở cả tiêu đề lẫn ô dữ liệu. Phép kiểm tra "số review sau khi nhảy" lúc đầu lấy nhầm con số của thẻ khác trên Tổng quan (lỗi của script kiểm thử, không phải lỗi ứng dụng) và đã sửa script.

### Chưa kiểm thử

| Hạng mục | Tình trạng |
|---|---|
| Ghép Predictor thật và models/ của nhóm | CHƯA CHẠY: chưa có src/predictor.py và artifacts; do đó mốc 0,05 và 3 từ chưa được đối chiếu với lỗi dự đoán thật |
| Điểm của SVM và LightGBM | CHƯA CHẠY: cờ "sát ngưỡng" dựa trên điểm mô hình chưa hiệu chỉnh, đặc biệt SVM sau sigmoid |
| Colab và tùy chọn --share | CHƯA CHẠY |
| Chạy mã trên Python 3.10–3.12 và trên Windows | CHƯA CHẠY: chỉ chạy thật trên Python 3.13 (Linux); Python 3.10 mới chỉ phân tích cú pháp |
| Nút thu gọn thanh bên ở 390 px | KHÔNG ÁP DỤNG: chân thanh bên (gồm nút này) được ẩn có chủ đích khi màn hình dưới 900 px (styles.css, .lk-side-foot); phép kiểm tra thu gọn thanh bên chỉ chạy ở 1440 px |
| Trình duyệt Firefox, Safari, Edge; trình đọc màn hình; in trang | CHƯA CHẠY: chỉ thử Chromium |
| Gradio 5.0–5.48 và 6.35 trở lên | CHƯA CHẠY: chỉ thử đúng hai bản 5.49.1 và 6.34.0 |
| So sánh nhiều thuật toán, danh sách 1–2 sao ưu tiên xử lý | CHƯA LÀM, không thuộc v3.1 |
| Chuyển review thật sang bộ phận (email, ticket) | CHƯA LÀM: v3.1 chỉ xuất file CSV theo bộ lọc |

Ghi chú: kiểm thử chạy trong môi trường không truy cập được Google Fonts, huggingface.co và api.gradio.app; Gradio ghi vài cảnh báo kết nối về các địa chỉ này, không ảnh hưởng kết quả.

Số liệu hiển thị khi chạy mock chỉ để kiểm tra giao diện, không phải kết quả nghiên cứu.

---

## Phụ lục B: kết quả kiểm thử của v3 (trước khi thêm v3.1)

Phần này giữ nguyên báo cáo của v3 để tham khảo. Bộ 44 phép kiểm tra tương tác ở đây chạy trên v3 trước khi thêm v3.1 và không được chạy lại nguyên bộ (script không còn); các luồng quan trọng của nó được kiểm lại bằng hai bộ ở phần v3.1 phía trên.

Phạm vi: bản v3 chỉ làm lại lớp hiển thị (thanh bên và bốn trang). Predictor contract, xử lý CSV, công thức thống kê và quy tắc 6.4 giữ nguyên so với v2; các phần này được kiểm lại bằng bộ test và smoke test bên dưới.

Môi trường kiểm thử: máy Linux, Python 3.13.18, pandas 2.3.3, scikit-learn 1.10.0, Chrome headless điều khiển bằng Playwright, mô hình mock TF-IDF + Logistic Regression huấn luyện trên data/du_lieu_gan_nhan.csv (2.916 review có nhãn). Gradio được thử ở hai phiên bản: 6.34.0 (mới nhất tại thời điểm làm) và 5.49.1 (giới hạn dưới của requirements-ui.txt).

### Đã chạy và đạt

| Kiểm thử | Kết quả |
|---|---|
| python -m compileall cho app/, src/, scripts/, tests/ | PASS |
| 27 unit test (adapter và quy tắc 6.4, CSV, định dạng số Việt Nam, tìm kiếm / lọc / sắp xếp / phân trang, cấu trúc số chủ đề, số sao theo chủ đề, chống chèn mã HTML, bố cục Tổng quan) | PASS trên Gradio 6.34.0 và 5.49.1 |
| scripts/smoke_test.py với dữ liệu thật 2.937 review: 2.937 review hợp lệ, 5 nhãn, xuất CSV UTF-8 BOM, dựng Blocks | PASS trên cả hai phiên bản |
| Chạy lại 27 unit test trên chính thư mục ui-v3 đã chép vào máy bạn (Python 3.10.12, pandas 2.3.3, máy ảo Linux của ứng dụng) và phân tích cú pháp cả 12 file .py bằng Python 3.10 | PASS |
| Chạy Gradio thật ở chế độ --mock và thao tác bằng trình duyệt: 44 phép kiểm tra tương tác | 44/44 PASS trên 6.34.0 và 44/44 PASS trên 5.49.1 |
| Không có dòng chảy ngang (scrollWidth = clientWidth) ở cả 4 trang tại 390, 640, 760, 820, 1024, 1280 và 1440 px | 28/28 PASS trên 6.34.0; 16/16 PASS trên 5.49.1 (390, 820, 1024, 1440 px) |
| Ảnh chụp 5 màn hình (Tổng quan trống, Nhập dữ liệu, Tổng quan có dữ liệu, Danh sách review, Phân tích một review) tại 1440 px trên cả hai phiên bản, tại 390 px trên 6.34.0; xem thêm 760, 820 và 1024 px | Đã xem, bố cục đúng sau khi sửa các lỗi tìm thấy |
| Bảng màu năm chủ đề chạy qua validate_palette của kỹ năng dataviz; thang ba bậc cho cấu trúc số chủ đề chạy qua kiểm tra --ordinal | PASS: ΔE lân cận khi mù màu ≥ 11,8 (ngưỡng 8), ΔE thị lực thường ≥ 23,0 (ngưỡng 15); thang ba bậc đạt ΔL ≥ 0,06 |

Nội dung 44 phép kiểm tra tương tác: điều hướng bằng thanh bên và thuộc tính aria-current; thu gọn rồi mở lại thanh bên; thông báo lỗi khi CSV thiếu cột text (giữ nguyên trang Nhập dữ liệu) và khi phân tích review trống; "Dùng dữ liệu mẫu" cho 586 review hợp lệ và 4 lựa chọn nguồn; lọc nguồn Shopee ra 269 review, ẩn thẻ "Chủ đề theo nguồn", chọn lại Tất cả ra 586; nút "Xem danh sách review"; danh sách hiện 25 dòng và nhãn "1–25 / 586 review"; mở rộng review dài; tìm kiếm "giao hàng" ra 134 review chứa đủ mọi từ, gõ hoa không dấu cho cùng kết quả, từ không có cho trạng thái rỗng, xóa ô tìm kiếm quay về 586, dán nội dung và nhấn Backspace đều cập nhật danh sách; lọc chủ đề Giá cả (95 review, dòng nào cũng có nhãn Giá cả); lọc nguồn Tiki (159) và nhóm Bình giữ nhiệt (143); sắp xếp điểm cao nhất giảm dần đúng thứ tự; phân trang (nút Trước khóa ở trang 1, Sau sang "26–50", đổi cỡ trang 50 dòng); kết quả một review có 5 dòng điểm, 5 đoạn thanh ngưỡng và trục ghi "Ngưỡng 0,50"; tải trang không phát sinh yêu cầu tới máy chủ và một lần phân tích chỉ phát sinh đúng một yêu cầu; không có lỗi console ngoài việc tải phông.

### Lỗi đã tìm thấy và sửa trong lúc kiểm thử

Các lỗi chủ yếu nằm ở lớp hiển thị và đã được sửa trước khi giao: ô tìm kiếm không cập nhật khi xóa, cắt hoặc dán (sự kiện input của Gradio chỉ phát khi gõ ký tự, nay dùng sự kiện change); nút thu gọn thanh bên và bấm mở rộng review không chạy do bộ bắt sự kiện nhận nhầm thẻ body; mục đang chọn ở thanh bên không được tô sáng vì CSS bị Gradio thêm bản sao có độ ưu tiên cao hơn; viền đen và lề thừa trên các bảng do kiểu .prose của Gradio; thẻ giãn dọc trên màn hình cao; khoảng trống 16 px thừa ở đầu trang; nhãn trục sai vị trí ở kết quả một review; nút "Tải CSV kết quả" bị ép hẹp và ô lọc bị cắt chữ trên điện thoại; tiêu đề cột "Điểm cao nhất" bị cắt khi khung dưới khoảng 900 px; trang Phân tích một review chật cột tên chủ đề ở màn hình dưới 1040 px; riêng Gradio 5 thì nội dung bị thu hẹp ở giữa (khung main.fillable giới hạn 1280 px), ô kéo thả file và ô chọn danh sách không nhận kiểu.

### Chưa kiểm thử

| Hạng mục | Tình trạng |
|---|---|
| Ghép Predictor thật và models/ của nhóm | CHƯA CHẠY: chưa có src/predictor.py và artifacts |
| Colab và tùy chọn --share | CHƯA CHẠY |
| Lệnh py trên Windows; Gradio và scikit-learn trên Python 3.10–3.12 | CHƯA CHẠY: Gradio và mô hình mock chỉ chạy thử trên Python 3.13 (máy ảo trên máy bạn chưa cài Gradio và scikit-learn) |
| Phông dự phòng Segoe UI khi máy bạn không có mạng | CHƯA XEM: máy kiểm thử không tải được Google Fonts nhưng có sẵn phông Inter cài trong hệ thống nên ảnh chụp đã hiển thị bằng Inter; khi không có Inter, giao diện dùng Segoe UI và có thể lệch vài pixel |
| Trình duyệt Firefox, Safari, Edge; trình đọc màn hình; in trang | CHƯA CHẠY: chỉ thử Chromium |
| Gradio 5.0–5.48 và 6.35 trở lên | CHƯA CHẠY: chỉ thử đúng hai bản 5.49.1 và 6.34.0 |

Ghi chú: trên Gradio 5.49.1, khi tải file lên, console có một dòng 404 tới /gradio_api/upload_progress?upload_id=undefined. Đây là yêu cầu nội bộ của Gradio, không ảnh hưởng kết quả và không xuất hiện ở 6.34.0.

Số liệu hiển thị khi chạy mock chỉ để kiểm tra giao diện, không phải kết quả nghiên cứu.
