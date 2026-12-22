Chép thư mục app/ của gói này vào repo nhóm (thay app/ cũ) và chỉ chép thêm src/predictor_mock.py. Không chép src/__init__.py và models/README.md của gói này vì repo đã có. Repo cần có src/ đầy đủ (predictor.py, config.py, preprocess.py, phobert_model.py, ml_models.py, evaluate.py, utils.py…) và thư mục models/ đã huấn luyện (model_card.json, phobert_finetuned/, ml/*.joblib). Không cần đổi sang FastAPI.

Thư viện: requirements.txt của repo ghi `gradio>=4.0`, nhưng giao diện này cần `gradio>=5.49,<7` và `openpyxl>=3.1` (đọc XLSX). Sửa dòng gradio và thêm openpyxl vào requirements.txt, hoặc cài thêm `pip install -r requirements-ui.txt` sau requirements.txt. Nên ghi cố định phiên bản đã chạy thành công trên Colab (`pip freeze | grep -iE "torch|transformers|underthesea|scikit-learn|lightgbm|gradio|pandas|numpy"`), nhất là transformers, underthesea và scikit-learn: file .joblib đọc được tốt nhất với đúng phiên bản scikit-learn lúc huấn luyện.

# Lock&Lock – Review Topic Explorer (giao diện v3.7)

Ứng dụng minh họa Chương 8 của đồ án NLP: phân loại đa nhãn review tiếng Việt thành 5 chủ đề (Giao hàng, Chất lượng, Giá cả, Đóng gói, CSKH). Các trang Tổng quan, Danh sách review và Nhập dữ liệu dùng chung một PredictionService, trang So sánh mô hình chỉ đọc số liệu; giao diện không huấn luyện lại hoặc triển khai riêng pipeline PhoBERT.

Bản v3 chỉ làm lại lớp hiển thị so với v2: thanh bên cố định cùng bốn trang (Tổng quan, Danh sách review, Nhập dữ liệu, Phân tích một review). Predictor contract, xử lý CSV, công thức thống kê và quy tắc 6.4 không đổi. Bố cục tham khảo kiểu bảng điều khiển Voice-of-Customer; thương hiệu, logo, mã nguồn và hình ảnh đều là của riêng Lock&Lock, không sao chép từ mẫu.

Bản v3.1 thêm ba việc dựa trên kết quả dự đoán sẵn có: cờ "cần xem lại", ghép chủ đề với bộ phận phụ trách và xuất danh sách đang lọc (ví dụ theo bộ phận). Không việc nào đổi Predictor contract, cách đọc CSV đầu vào hay quy tắc 6.4; chi tiết ở mục 8.

Bản v3.2 đổi giao diện sang trắng đen, bỏ các thông báo "chế độ mock" khỏi màn hình, thêm chỗ gắn logo Lock&Lock (mục 9) và sửa một lỗi bố cục của v3.1 ở thẻ "Số sao theo chủ đề".

Bản v3.3 thêm trang thứ năm "So sánh mô hình": bảng chỉ số 4 mô hình trên tập test 438 review của nhóm (mục 10). Trang chỉ đọc số liệu đã tính sẵn, không đổi Predictor contract, cách dự đoán hay các trang cũ.

Bản v3.4 thêm vào đầu trang So sánh mô hình một thẻ "Trên file bạn vừa nạp": file vừa nạp có nhãn chủ đề thật thì app tự chạy 4 mô hình trên các review mô hình chưa từng học và hiện chỉ số ngay trên dữ liệu đó (mục 10). v3.4 cũng sửa một lỗi có từ trước: đổi mô hình ở Nhập dữ liệu làm Gradio chạy lại file hai lần.

Bản v3.5 bỏ mọi đoạn chữ do người viết code soạn khỏi trang So sánh mô hình: câu kết luận, khuyến nghị tự động, khoảng tin cậy bootstrap, hai thẻ "Điều rút ra từ số liệu" và "Cách đọc và nguồn số liệu", nút "Dùng <mô hình> để chạy toàn bộ file" và nhãn "Mặc định" trên bảng. Trang chỉ còn số do mô hình và công thức của nhóm tính ra, cộng một dòng ghi nguồn. Người dùng tự đọc bảng rồi tự chọn mô hình ở ô Mô hình trong Nhập dữ liệu; thẻ chỉ có nút chuyển sang trang đó.

Bản v3.6 bỏ trang "Phân tích một review" (và nút "Thử một review" ở màn hình Tổng quan khi chưa có dữ liệu) theo quyết định của nhóm. Thanh bên còn bốn trang: Tổng quan, Danh sách review, Nhập dữ liệu, So sánh mô hình. Predictor contract, xử lý file, quy tắc 6.4, ngưỡng và số liệu không đổi; muốn phân loại vài review riêng lẻ thì nạp một file CSV nhỏ (kể cả một dòng) ở Nhập dữ liệu.

Bản v3.7 đổi thứ tự thanh bên theo luồng làm việc: Nhập dữ liệu, So sánh mô hình, Tổng quan, Danh sách review (hằng `PAGES` trong app/components.py). Chỉ đổi thứ tự các mục; nội dung các trang, luồng tự chạy sau khi nạp file (vẫn chuyển sang Tổng quan) và trang mở đầu (vẫn là Tổng quan khi chưa có dữ liệu) không đổi.

Cập nhật 21/12/2026: trang Nhập dữ liệu chạy tự động và có hàng ô chọn sàn (Shopee, TikTok Shop, Lazada, Tiki) theo kiểu trang Import của Guardian Palm. Nhân viên chỉ cần tải file lên (CSV, XLSX, JSON hoặc JSONL); app tự nhận cột, chuẩn hóa dữ liệu, phân tích và chuyển sang Tổng quan, không có ô nào bắt buộc phải điền hay nút nào phải bấm. Mỗi sàn xuất file một kiểu (tên cột khác nhau, có cột có cột không, số sao ghi "5 sao"), nên bước chuẩn hóa nằm trong app/importer.py; chi tiết ở mục 5.

## 1. Chạy thử giao diện (MODEL MOCK)

Mở VS Code tại thư mục này. Khuyến nghị Python 3.10–3.12. Mở terminal và chạy:

    py -m pip install -r requirements-ui.txt
    py app/app.py --mock

Nếu lệnh py không có, thay bằng python. Mở http://127.0.0.1:7860. Nếu cổng bận, thêm --port 7861.

File data/du_lieu_gan_nhan.csv (dữ liệu gán nhãn của nhóm) đã nằm sẵn trong thư mục data/ nên lệnh trên chạy ngay. Nếu để file ở chỗ khác, thêm --data "đường dẫn đến du_lieu_gan_nhan.csv".

Mock train TF-IDF + OneVsRest Logistic Regression trên toàn bộ review có ít nhất 1 trong 5 nhãn. Nó không phải mô hình thực nghiệm, không dùng kết quả để báo cáo. Từ v3.2 giao diện không còn dải vàng hay thẻ MOCK; dấu hiệu còn lại là dòng [MOCK ONLY] khi khởi động trong terminal, chữ (mock) trong tên mô hình "TF-IDF + LR (mock)" và trường prediction_mode=mock trong file xuất. Mock không có underthesea nên phần tách từ ghi rõ chưa cung cấp, thay vì giả lập kết quả.

Hai nút trên trang Nhập dữ liệu giúp thử nhanh mà không cần file riêng. Nút "Dùng dữ liệu mẫu" nạp fixtures/demo_reviews.csv, gồm 586 review (khoảng 20%) lấy ngẫu nhiên có phân tầng theo sàn và nhóm sản phẩm từ file gán nhãn, đủ để thấy mọi biểu đồ. File này chỉ giữ các cột review_id, source, category, product, rating, text, không kèm nhãn thật. Nút "Tải CSV mẫu" tải fixtures/sample_reviews.csv, file nhỏ minh họa đúng định dạng cột. Với CSV thật, có thể tải thẳng file gán nhãn 2.937 dòng; nó được xử lý như dữ liệu đầu vào để dự đoán, không phải tập test. Hệ thống không đọc nhãn thật để dựng biểu đồ, mọi số liệu đều tính từ dự đoán của mô hình.

## 2. Bốn trang của giao diện

Tổng quan hiển thị tóm tắt chủ đề nổi bật, bốn thẻ chỉ số (review hợp lệ, review đa chủ đề, cần xem lại, dòng bị loại), biểu đồ tròn tỷ trọng lượt nhắc theo chủ đề (kèm bảng số review, % review và tỷ trọng), mức độ đa chủ đề, bộ phận cần xử lý, review cần xem lại, bảng nhiệt theo nhóm sản phẩm, bảng nhiệt theo nguồn và số sao trung bình theo chủ đề. Bộ chọn nguồn (Tất cả và từng sàn có trong file) lọc lại toàn bộ trang. Thẻ theo nguồn chỉ hiện khi file có từ hai nguồn trở lên, thẻ số sao chỉ hiện khi có cột rating dùng được cho ít nhất một nửa số dòng.

Danh sách review cho tìm kiếm, lọc theo chủ đề hoặc trạng thái (gồm Fallback và Cần xem lại), nguồn, nhóm sản phẩm, bộ phận, sắp xếp (gồm "Cần xem lại trước") và phân trang (25, 50 hoặc 100 dòng mỗi trang). Nút "Tải danh sách đang lọc" xuất toàn bộ các dòng đang lọc (không chỉ trang hiện tại) ra CSV. Ô tìm kiếm không phân biệt hoa thường và dấu, và một review khớp khi chứa mọi từ đã gõ ở bất kỳ vị trí nào trong nội dung hoặc tên sản phẩm (không cần liền nhau). Nhấn vào nội dung để mở rộng hoặc thu gọn review dài.

Nhập dữ liệu chạy tự động: tải file lên (CSV, XLSX, JSON hoặc JSONL, mỗi lần một file, tối đa 5.000 dòng và 25 MB) là app tự nhận cột, chuẩn hóa, phân tích rồi chuyển sang Tổng quan. Không có bước chọn cột hay bấm "Phân tích". Đầu trang là hàng bốn ô sàn (Shopee, TikTok Shop, Lazada, Tiki); mỗi ô ghi "Lần nhập gần nhất" (giờ và số review của lần nhập trước trong phiên này, hoặc "Chưa có") và tự cập nhật sau mỗi lần nạp cho đúng các sàn có trong file. Chọn ô sàn là tùy chọn: chỉ cần khi file không có cột nguồn (dòng thiếu nguồn sẽ lấy sàn đã chọn); nút "Bỏ chọn sàn" để quay lại tự nhận. Logo từng sàn do nhóm đặt vào app/assets/platforms (xem app/assets/README.md); chưa có file thì ô hiện tên sàn dạng chữ. Trước khi nạp trang không hiện thẻ trạng thái nào. Sau khi nạp xong mới hiện thẻ xanh tóm tắt số review hợp lệ, các cột app đã tự nhận (ví dụ "Nội dung review ← reviewContent"), những điều chỉnh đã làm (điền sàn, bỏ số sao không đọc được...) và cảnh báo khi file thiếu cột nào đó (kèm phần nào của app sẽ không dùng được). Bên cạnh vùng thả file là một box "Dữ liệu gồm những gì" mô tả 6 trường dữ liệu để người xem hiểu file cần có gì. Hai ô Mô hình (mặc định "Tự động", tức mô hình tốt nhất) và Ngưỡng quyết định (khóa ở 0,50, chỉ chỉnh được khi chạy với --allow-threshold) luôn hiện cạnh nhau dưới vùng thả file; đổi mô hình thì app tự chạy lại dữ liệu đang xem. Lỗi như file hỏng, thiếu cột nội dung hoặc sai mã hóa hiện thành thẻ lỗi ngay trên trang (kèm danh sách cột có trong file), dữ liệu đang xem được giữ nguyên.

Việc chuyển trang diễn ra hoàn toàn ở trình duyệt nên không gọi lại máy chủ. Có thể thu gọn thanh bên bằng nút "Thu gọn". Trên màn hình nhỏ hơn 900 px thanh bên chuyển thành thanh điều hướng ngang ở đầu trang.

## 3. Chạy bản chính thức

Ghép app/ và src/predictor_mock.py vào repo nhóm đối chiếu trước khi ghi đè file sẵn có. Nhóm mô hình cần cung cấp src/predictor.py (lớp TopicPredictor, xem mục 4), src/config.py, toàn bộ models/ và dependencies huấn luyện/inference, bao gồm preprocess.py, underthesea và model card chứa mô hình được chọn theo validation Macro-F1. Không cần đổi sang FastAPI.

    py app/app.py

Thiếu mô hình sẽ dừng với thông báo lỗi, KHÔNG chuyển sang mock.

Trên Colab, làm đúng thư mục gốc repo, cài requirements của nhóm và requirements-ui.txt rồi:

    !python app/app.py --share

Đường link share là công khai; không dùng dữ liệu cá nhân hoặc bí mật.

Có thể giảm batch PhoBERT khi thiếu RAM: --batch-size 16. Tùy chọn --allow-threshold chỉ dùng khảo sát/nghiên cứu bổ sung; mặc định ngưỡng 0,50 khóa cố định để phù hợp đề án (thanh trượt hiển thị nhưng mờ đi và không kéo được).

## 4. Nối với TopicPredictor của repo nghiên cứu

Giao diện gọi `TopicPredictor(Config(), model).predict(texts)` trong src/predictor.py (đúng cách main.py gọi) qua `app/repo_predictor.py` (lớp `RepoPredictor`), không sửa src/:

- Đọc `models/model_card.json` (thư mục lấy từ `Config().model_dir`): ô "Tự động" là `best_model`, mô hình có Macro-F1 val cao nhất (hiện là SVM (LinearSVC)). Ô Mô hình có 4 mô hình thật theo thứ tự trong README: Logistic Regression, SVM (LinearSVC), LightGBM, PhoBERT (học sâu). Chỉ mô hình có trong `val_macro_f1` của model_card.json mới hiện.
- PhoBERT chỉ nạp một lần, khi có người dự đoán lần đầu (mở app không tốn thời gian nạp). `TopicPredictor.__init__` nạp cả PhoBERT (~540 MB) cho mỗi mô hình; để 4 mô hình không giữ 4 bản trong RAM, `RepoPredictor` tạo một `TopicPredictor` đầu tiên rồi các mô hình còn lại dùng chung bộ mã hóa và tokenizer đó, chỉ nạp thêm `models/ml/<khóa>.joblib` và kiểu điểm (`proba` hoặc `decision`) từ `ML_SPECS`. Đổi mô hình vì vậy không nạp lại PhoBERT, nhưng vẫn chạy lại cả bước PhoBERT trên toàn bộ review (xem "Thời gian chạy" bên dưới).
- `predict()` trả về bảng gồm `text`, `chu_de_du_doan`, 5 cột cờ 0/1 (`giao_hang`…) và 5 cột xác suất `p_giao_hang`… (làm tròn 4 chữ số). `RepoPredictor` lấy 5 cột `p_*`, không lấy cột 0/1. Thứ tự ưu tiên ở `COLUMN_PATTERNS` (app/repo_predictor.py): các mẫu xác suất (`p_{k}`, `prob_{k}`…) trước, cột trần `{k}` chỉ dùng khi bảng không có cột xác suất nào. Nếu không nhận ra cột, app báo lỗi kèm danh sách cột thật.
- `predict()` không trả `text_clean` và `text_seg`. `RepoPredictor` vẫn gọi lại `src.preprocess.clean_text` và `segment` (đúng hàm TopicPredictor dùng, `lowercase` lấy từ model_card.json) để điền hai trường này; việc này tốn thêm khoảng 1 ms mỗi review. Từ v3.6 giao diện không còn hiển thị hai trường đó (chỉ trang Phân tích một review từng dùng), code vẫn giữ để không đổi Predictor contract.
- Quy tắc 6.4 do giao diện áp dụng lại từ điểm từng chủ đề (ngưỡng 0,5, không nhãn nào đạt thì lấy nhãn cao nhất). Hàm này cho kết quả giống `src.evaluate.decide`.
- SVM: điểm là sigmoid của `decision_function`, chưa hiệu chuẩn, không đọc là xác suất.
- `max_len` của PhoBERT do `TopicPredictor` đọc từ model_card.json (128), không đọc từ `Config.max_len`.
- Thiếu `models/model_card.json`, thiếu `src/predictor.py` hoặc `src/config.py`, thiếu thư viện (torch, transformers, underthesea, lightgbm…) hoặc thiếu file mô hình đều dừng với thông báo nói rõ thiếu gì, KHÔNG chuyển sang mock.

**Đã kiểm tra với code thật của nhóm.** Chạy đúng 10 file src/ nhóm gửi, cùng `model_card.json`, `head.pt`, `lr/svm/lgbm.joblib` và embedding của lần chạy seed 42, trên 876 review val và test:
- Với cả 4 mô hình, xác suất qua `TopicPredictor` và qua giao diện khớp file `probs_<mô hình>_<tập>.npy` đã lưu lúc huấn luyện (lệch tối đa 5×10⁻⁵, do `predict()` làm tròn 4 chữ số; không có điểm nào đổi nhãn vì làm tròn). Nhãn cuối trùng `src.evaluate.decide`, kể cả trường hợp fallback.
- Tiền xử lý thật (`clean_text` rồi underthesea 9.5.0) tái tạo đúng 2.916/2.916 dòng của `text_clean` và `text_seg` trong reviews_processed.csv.
- Dựng lại PhoBERT bằng numpy từ `model.safetensors` (tokenizer BPE của PhoBERT, 12 tầng RoBERTa, mean pooling): embedding trong val.npy khớp ở sai số khoảng 10⁻⁶ với `max_len = 128` (kể cả 8 review dài hơn 128 token); với 256 thì lệch 0,1 đến 0,46. Vậy model và embedding đều được tạo với `max_len = 128`.

**Chưa kiểm tra:** chạy torch và transformers thật (sandbox làm việc không có torch; trong phép thử trên, phần PhoBERT được thay bằng embedding đã lưu), chạy trên GPU hoặc CPU của nhóm, thời gian chạy thật, và các bộ trọng số của seed 43 đến 46.

**Thời gian chạy.** Mỗi lần dự đoán chạy PhoBERT trên toàn bộ review trong file, không lưu đệm theo từng review. Trên CPU, 5.000 review có thể mất nhiều phút; đổi mô hình hoặc nạp lại file đều chạy lại từ đầu. Nếu cần, có thể lưu đệm embedding theo nội dung review để đổi giữa LR, SVM, LightGBM gần như tức thì.

**Lệch cấu hình cần thống nhất trong báo cáo.** `src/config.py` đặt mặc định `max_len = 256` và `batch_size = 16`, trong khi lần chạy đã lưu dùng `max_len = 128` (model_card.json và phép kiểm tra embedding ở trên), và README ví dụ lệnh `--batch-size 8 --max-len 128`. Chạy lại `python main.py all` với cấu hình mặc định sẽ cho kết quả khác báo cáo. Giao diện không bị ảnh hưởng vì đọc 128 từ model_card.json; nên sửa mặc định trong config.py cho khớp lần chạy, hoặc ghi rõ lệnh đã dùng.

Với bộ dự đoán tự viết khác, `PredictionService` (app/prediction.py) chỉ cần một đối tượng có `available_models()`, `default_model()` và `predict(texts, model, threshold)` trả về một dict cho mỗi text theo đúng thứ tự, dạng `{"probs": {5 nhãn → điểm trong [0, 1]}, "clean": "...", "seg": "..."}` (có thể thêm `labels` và `fallback`; nếu có, adapter kiểm tra chúng khớp quy tắc 6.4).

## 5. Cấu trúc mã và quy ước

- app/app.py: Gradio Blocks và các callback. Ba trang đầu gọi app/prediction.py; trang So sánh mô hình chỉ đọc file số liệu.
- app/prediction.py: kiểm tra hợp đồng, quy tắc 6.4, chọn model, nạp thật hoặc mock rõ ràng.
- src/predictor_mock.py: mô hình tạm, độc lập với research pipeline.
- app/importer.py (mới): đọc và chuẩn hóa file nhập, xem mục "Chuẩn hóa dữ liệu nhập" bên dưới.
- app/csv_handler.py: gọi importer, bỏ dòng rỗng, kiểm tra dữ liệu, loại trùng thận trọng, inference theo lô 64 mặc định, xuất CSV.
- app/analytics.py: tính % review có nhãn trên mẫu số review hợp lệ, theo category và source; thống kê review đa nhãn, fallback, cần xem lại, số review theo bộ phận, cấu trúc số chủ đề và số sao trung bình theo chủ đề.
- app/review_list.py (mới ở v3): tìm kiếm, lọc, sắp xếp, phân trang cho Danh sách review; thuần pandas, không phụ thuộc Gradio.
- app/review_flags.py (mới ở v3.1): cờ cần xem lại, ánh xạ chủ đề → bộ phận và ba cột xuất thêm; thuần pandas, không phụ thuộc Gradio.
- app/model_compare.py (mới ở v3.3): trang So sánh mô hình; phần "Tham chiếu từ báo cáo" (kết quả cố định của nhóm, không đổi theo file nạp) chỉ đọc app/assets/test_metrics.json (scripts/make_test_metrics.py tạo file này từ kết quả đã lưu của nhóm), phần "Trên file bạn vừa nạp" (v3.4) dựng thẻ (mục 10).
- app/model_eval.py (mới ở v3.4): chọn tập test từ file có nhãn và tính chỉ số của từng mô hình (không xếp hạng, không khuyến nghị); thuần numpy/pandas, không phụ thuộc Gradio.
- app/components.py và app/styles.css: HTML/CSS dựng phía máy chủ, mọi nội dung động đều đi qua e() để escape.
- app/assets/: nơi đặt logo.* và favicon.* của Lock&Lock (có sẵn logo.png; xem app/assets/README.md).
- fixtures/: sample_reviews.csv (định dạng mẫu) và demo_reviews.csv (dữ liệu demo 586 dòng).
- fixtures/import_samples/: 5 file cùng nội dung nhưng khác định dạng và tên cột (Label Studio JSON, CSV chấm phẩy tiêu đề tiếng Việt, XLSX không có cột nguồn, JSONL phẳng, tên cột lạ) để thử bước chuẩn hóa; tạo lại bằng scripts/make_import_samples.py.

File bắt buộc có một cột chứa nội dung review (tên text hoặc tên đồng nghĩa); category, source, product, review_id (hoặc id) và rating là tùy chọn. Thiếu category hoặc source thì giữ nhóm (Không rõ). Mỗi review có thể thuộc nhiều nhãn, nên tổng tỉ lệ chủ đề không nhất thiết bằng 100%. Đây là phân loại chủ đề, không phải sentiment analysis. Fallback vẫn được tính trong chủ đề theo quy tắc 6.4. Nhóm n<15 giữ số liệu nhưng làm mờ. Bảng nhiệt dùng thang màu tuyệt đối từ 0 đến 100% để so sánh các ô. Số sao trung bình theo chủ đề chỉ để so với mức trung bình chung, không phải điểm hài lòng của chủ đề.

Dedupe ưu tiên source + review_id/id. Nếu không có ID, chỉ dedupe theo source + product + text khi đủ thông tin. Nếu thiếu metadata định danh, giữ review giống chữ để tránh loại nhầm người khác. Các cột prob_*, pred_*, chu_de_du_doan, fallback, model_used, threshold, prediction_mode, bo_phan_lien_quan, can_xem_lai, ly_do_xem_lai được thay bằng kết quả mới khi tái upload. File xuất giữ cột nguồn, thêm cột dự đoán và UTF-8 BOM. Chuỗi có thể được Excel diễn giải như công thức được thêm dấu nháy đơn để mở an toàn. Số hiển thị trên giao diện theo định dạng Việt Nam (2.937 và 81,3%), còn file CSV xuất ra giữ dấu chấm thập phân để Excel và pandas đọc đúng.

### Chuẩn hóa dữ liệu nhập (app/importer.py)

App chỉ dùng quy tắc, không dùng AI để đoán cột (AI cần khóa API và phải gửi dữ liệu ra ngoài máy). Các bước theo thứ tự:

1. Đọc file theo đuôi: CSV (tự nhận dấu phân cách phẩy, chấm phẩy, tab hoặc |; UTF-8 hoặc UTF-8 BOM), XLSX (sheet đầu tiên có dữ liệu), JSON (danh sách, hoặc object bọc danh sách trong khóa như reviews, data, items, results), JSONL (mỗi dòng một object, bỏ dòng trống). File xuất từ Label Studio được nhận ra và lấy phần "data" của từng dòng. Object lồng nhau được làm phẳng (data.text thành cột data.text); danh sách được nối bằng " | ".
2. Tự nhận cột: so tên cột với bảng tên đồng nghĩa (text, review_text, content, noi_dung_danh_gia...; category, nhom_hang...; source, platform, san...; rating, so_sao, stars...; review_id, id...; product, ten_san_pham...), không phân biệt dấu, chữ hoa thường, dấu gạch hay camelCase. Mỗi cột chỉ dùng cho một trường. Nếu không có tên nào khớp, cột có nội dung dài nhất (trung bình từ 25 ký tự) được đoán là nội dung review và thẻ trạng thái nhắc người dùng kiểm tra.
3. Chuẩn hóa giá trị: số sao đọc được "5", "4,5", "5 sao", "4/5", "★★★★☆" (ngoài khoảng 0–5 hoặc không đọc được thì để trống và báo số dòng); tên sàn "Shopee VN", "shopee_vn", "SHOPEE" thành Shopee (tương tự TikTok Shop, Lazada, Tiki); nhóm sản phẩm khớp không phân biệt dấu với 10 nhóm chuẩn của dự án, giá trị ngoài 10 nhóm (ví dụ "Shopee - Ấm đun nước siêu tốc" trong file crawl thô) được giữ nguyên và có ghi chú.
4. Thiếu cột nguồn: dòng chưa có nguồn được điền bằng sàn người dùng đã chọn ở hàng ô sàn; nếu không chọn thì bằng sàn đoán từ tên file khi tên file nhắc đúng một sàn (lazada_800.json thành Lazada). Cả hai đều có ghi chú trong thẻ trạng thái; nếu không đoán được thì giữ (Không rõ) và cảnh báo bộ lọc nguồn không dùng được. Cột nguồn trong file luôn được ưu tiên hơn tên file.
5. Giới hạn: 5.000 dòng và 25 MB mỗi file. File lớn hơn bị từ chối bằng thông báo tiếng Việt, không cắt bớt âm thầm.

Hàm prepare_import(file, mapping=None, default_source="", infer_source=False) trong app/csv_handler.py vẫn cho ghép cột thủ công qua mapping khi gọi từ code (ví dụ trong notebook); giao diện không dùng đường này.

## 6. Kiểm thử

    py -m unittest discover -s tests -v

Bộ test gồm 212 trường hợp (1 tự bỏ qua). 41 trường hợp ở tests/test_model_eval.py (1 trường hợp tự bỏ qua khi thư mục không có src/evaluate.py của nhóm) kiểm tra việc chọn tập test (nhận cột nhãn có dấu hay không dấu, bỏ dòng nhãn hỏng hoặc không có chủ đề, cột split, bỏ review mô hình đã học, lấy mẫu cố định theo seed, quá ít dòng), chỉ số khớp sklearn với 30 ma trận ngẫu nhiên (kể cả chủ đề không có review dương), việc kết quả không chứa xếp hạng hay khuyến nghị nào, các trạng thái của thẻ trên trang (chưa có dữ liệu, một mô hình, chưa có nhãn, chờ chạy, có kết quả, lỗi, đổi ngưỡng) và chống chèn mã HTML. 11 trường hợp thêm ở tests/test_repo_predictor.py kiểm tra đường chạy chung một lượt PhoBERT cho 4 mô hình (xác suất trùng khi chạy từng mô hình, quay về chạy từng mô hình khi đường nhanh lỗi) và việc đọc tập review train/val của nhóm. 19 trường hợp ở tests/test_model_compare.py kiểm tra trang So sánh mô hình: số liệu khớp bảng đã kiểm chứng, kiểm tra cấu trúc file số liệu (thiếu mô hình, giá trị ngoài 0 đến 1, chủ đề thiếu), chỉ số tốt nhất theo cột (Hamming loss tính theo thấp nhất), trang không còn nhãn Mặc định, câu nhận xét hay khuyến nghị nào, dòng ghi nguồn số liệu, chống chèn mã HTML, thông báo lỗi khi thiếu file. 25 trường hợp ở tests/test_repo_predictor.py kiểm tra lớp nối với TopicPredictor bằng bộ dự đoán giả có đúng cách gọi và bố cục cột của src/predictor.py (4 mô hình theo thứ tự báo cáo, Tự động = best_model, nạp từng mô hình khi cần, dùng chung một bản PhoBERT, lấy cột p_* thay cho cờ 0/1, điền text_clean và text_seg, danh sách rỗng, các kiểu đặt tên cột, báo lỗi có danh sách cột thật hoặc thiếu thư viện, kiểm tra model_card.json, thiếu src hoặc models). Phép đối chiếu với src/ và mô hình thật ở mục 4 chạy ngoài bộ test này vì cần các file mô hình của nhóm. 37 trường hợp ở tests/test_core.py gồm: adapter và quy tắc 6.4, CSV, định dạng số, tìm kiếm/lọc/sắp xếp/phân trang, thống kê cấu trúc và số sao, chống chèn mã HTML ở mọi bảng và thẻ kết quả, bố cục Tổng quan thay đổi theo cột có sẵn. 24 trường hợp ở tests/test_flags.py kiểm tra cờ cần xem lại (kể cả biên 0,05 và sai số dấu phẩy động), ánh xạ bộ phận, bộ lọc và sắp xếp mới, cột xuất thêm và nội dung HTML. 22 trường hợp ở tests/test_theme.py kiểm tra giao diện không còn nội dung mock (nhưng file xuất vẫn ghi prediction_mode), chỗ gắn logo, bảng màu xám (độ sáng đơn điệu, tương phản) và chặn lỗi trùng tên lớp CSS. 35 trường hợp ở tests/test_importer.py kiểm tra bước chuẩn hóa và hàng ô chọn sàn (thứ tự và nhãn bốn ô, lịch sử lần nhập, CSS gắn logo chỉ khi có file): chuẩn hóa tên cột, bảng tên đồng nghĩa không trùng, đọc CSV (dấu phân cách, BOM), XLSX nhiều sheet, JSON bọc, Label Studio, JSONL, thông báo lỗi tiếng Việt, số sao, tên sàn, nhóm sản phẩm, điền sàn theo tên file, đoán cột theo nội dung, cách viết số và dấu câu trong ghi chú, thẻ tóm tắt (chip cột đã nhận, cảnh báo thiếu cột, chống chèn mã HTML) và box mô tả dữ liệu.

Smoke test với dữ liệu thật của nhóm:

    py scripts/smoke_test.py --data data/du_lieu_gan_nhan.csv

Smoke test chạy thật mô hình mock, kiểm tra số dòng, tổng hợp, xuất file (không đánh giá chất lượng mô hình) và dựng Blocks nếu có Gradio. Không chạy browser hoặc public share tự động. Dữ liệu mock dùng toàn bộ file nên không được lấy kết quả để đánh giá khoa học. Chi tiết những gì đã và chưa kiểm thử nằm trong TEST_REPORT.md.

## 7. Ghi chú thiết kế

Toàn bộ token giao diện (màu nền, chữ, viền, bo góc, màu nhấn cam) nằm đầu app/styles.css. Màu cam chỉ dành cho hành động chính và điểm nhấn; màu từng chủ đề lấy từ app/constants.py và chỉ gắn với dữ liệu, chữ không bao giờ mang màu chủ đề. Bảng màu năm chủ đề đã chạy kiểm tra mù màu: độ chênh lân cận khi mù màu ≥ 11,8 và khi thị lực thường ≥ 23,0. Vì aqua, vàng và hồng nhạt hơn nền trắng, mọi thanh và chấm màu đều đi kèm nhãn chữ hiển thị sẵn. Bảng nhiệt dùng một sắc cam 8 bậc, chữ trong ô tự chọn màu đen hoặc trắng theo độ tương phản.

Biểu đồ vẽ bằng HTML và CSS thuần, có tooltip khi rê chuột hoặc focus bàn phím, nên không phụ thuộc thư viện biểu đồ. Giao diện luôn ở chế độ sáng, không theo chế độ tối của hệ điều hành, để màu chủ đề đọc đúng. Phông chữ Inter nạp từ Google Fonts; khi không có mạng giao diện tự dùng Segoe UI hoặc phông hệ thống.

requirements-ui.txt cho phép Gradio từ 5.49 đến dưới 7. Hai nhánh này khác nhau ở nơi nhận theme, css và js (Blocks ở Gradio 5, launch ở Gradio 6); hàm build() trong app/app.py tự phát hiện và xử lý, nên không cần chỉnh tay.

## 8. Cần xem lại và bộ phận (v3.1)

Cờ "cần xem lại" giúp chọn review nên đọc trước. Nó không đổi nhãn được chọn: quy tắc 6.4 vẫn quyết định nhãn như cũ. Một review được đánh dấu khi có ít nhất một lý do (một review có thể có nhiều lý do):

- Không chủ đề nào đạt ngưỡng (fallback, quy tắc 6.4).
- Có chủ đề sát ngưỡng: điểm lệch ngưỡng dưới 0,05, tức từ 0,45 đến dưới 0,55 khi ngưỡng là 0,50 (đúng 0,45 và 0,55 không tính).
- Review rất ngắn: từ 3 từ trở xuống.

Hai mốc 0,05 và 3 từ là tham số của giao diện (REVIEW_NEAR_MARGIN và REVIEW_SHORT_WORDS trong app/constants.py), không phải kết quả nghiên cứu. Mốc 0,05 được chọn vì trên 2.937 review với mô hình mock, mốc ±0,10 đánh dấu khoảng 30% review, quá nhiều để ưu tiên; tỉ lệ thật phụ thuộc mô hình. Điểm mô hình chưa hiệu chỉnh (đặc biệt SVM sau sigmoid) nên không đọc 0,48 là "48% xác suất". Mốc chưa được kiểm chứng bằng tập validation có nhãn; khi có Predictor thật, nên tính tỉ lệ dự đoán sai của nhóm bị cờ so với nhóm không bị cờ rồi mới chốt mốc.

Bộ phận phụ trách lấy từ bảng DEPARTMENTS trong app/constants.py. Đây là giả định kinh doanh của nhóm, không phải kết quả mô hình; sửa tên hoặc gộp nhiều chủ đề vào một bộ phận bằng cách sửa bảng này, mọi nơi khác tự cập nhật. Review nhắc nhiều chủ đề được tính cho mọi bộ phận liên quan, mỗi bộ phận một lần.

Cách dùng:

- Tổng quan có thẻ Bộ phận cần xử lý, thẻ Review cần xem lại và nút "Xem review cần xem lại". Nút này nhảy sang Danh sách review đã lọc, sắp xếp "Cần xem lại trước" (nhiều lý do hơn trước, rồi sát ngưỡng hơn trước) và giữ nguồn đang chọn ở Tổng quan.
- Danh sách review có thêm bộ lọc Bộ phận và lựa chọn "Cần xem lại" ở ô Chủ đề / trạng thái. Nút "Tải danh sách đang lọc" xuất đúng các dòng đang lọc, nên chọn bộ phận rồi tải là có danh sách cho bộ phận đó.
- Thứ tự ô lọc ở Danh sách review (cập nhật 21/12/2026): Bộ phận (viền đậm), Sắp xếp theo, Chủ đề / trạng thái, Nguồn, Nhóm sản phẩm, rồi Tìm kiếm ở hàng dưới. Bộ phận đứng đầu vì mỗi phòng ban chỉ cần xem hàng đợi của mình; test chặn việc đổi thứ tự ngoài ý muốn (tests/test_theme.py, FilterOrderTests). Nút Duyệt / Chuyển bộ phận mới là bản mô phỏng để duyệt thiết kế, chưa có trong code.
- Ô "Sắp xếp theo" chỉ có 2 mục, đều theo **Điểm đánh giá** (số sao khách chấm, cột `rating`): "Điểm từ thấp đến cao" (mặc định, đánh giá tệ lên đầu) và "Điểm từ cao đến thấp". Review không có số sao (cột trống, thiếu hoặc ngoài 1 đến 5) xuống cuối; cùng số sao thì giữ thứ tự trong file. Review cần xem lại lọc ở ô Chủ đề / trạng thái, và nút "Xem review cần xem lại" ở Tổng quan dùng cách sắp xếp mặc định này.
- Bảng review có hai cột điểm đứng cạnh nhau, đừng nhầm: **Điểm đánh giá** là số sao khách chấm (biểu tượng sao); **Điểm mô hình** là điểm mô hình dành cho chủ đề nó tin nhất (kèm thanh màu của chủ đề đó), không nói lên khách hài lòng hay không và chưa hiệu chỉnh nên không đọc là xác suất. Các kiểu sắp xếp cũ (theo điểm mô hình, nhiều chủ đề, review dài, cần xem lại trước) còn trong `review_list.apply_filters` và có test nhưng không hiện trên giao diện.
- File CSV xuất thêm ba cột: bo_phan_lien_quan, can_xem_lai (0 hoặc 1) và ly_do_xem_lai.

Không có review nào được gửi đi đâu: giao diện chỉ tạo file CSV. Việc chuyển review cho bộ phận thật (email, ticket) cần tích hợp riêng và là hướng phát triển.

## 9. Giao diện trắng đen, logo và thông báo mock (v3.2)

Màu giao diện: khung, nút, mục đang chọn ở thanh bên và thẻ tóm tắt đầu trang dùng đen, trắng và xám. Chỉ còn hai nhóm màu khác: màu 5 chủ đề (COLORS trong app/constants.py, chỉ gắn với dữ liệu) và màu trạng thái (cảnh báo vàng, lỗi đỏ, thành công xanh). Bảng nhiệt dùng thang xám 8 bậc (SEQ_RAMP) và biểu đồ "mức độ đa chủ đề" dùng thang xám 3 bậc (ORDINAL); cả hai đều đổi được trong constants.py. Màu chữ trong ô bảng nhiệt là trắng hoặc đen, chọn bên có tương phản cao hơn nên luôn từ 4,5:1 trở lên.

Thông báo mock: dải vàng đầu trang, thẻ MOCK ở thanh bên, nhãn "MOCK · KHÔNG PHẢI KẾT QUẢ NGHIÊN CỨU" ở thẻ tóm tắt, huy hiệu Mock ở kết quả một review và chữ "chế độ mock" ở thông báo nhập file đã bị bỏ. Vì vậy khi chạy với mô hình mock, số liệu trên màn hình trông giống kết quả thật; chỉ dấu hiệu ở mục 1 còn lại. Không chụp màn hình mock đưa vào báo cáo như kết quả nghiên cứu. Khi nối Predictor thật, thanh bên hiện thẻ "Mô hình nghiên cứu" cùng tên mô hình và kết quả một review hiện huy hiệu tương ứng.

Logo: thanh bên hiện logo Lock&Lock từ app/assets/logo.png, file do nhóm cung cấp (đã cắt phần trắng thừa, nền trong suốt). Muốn đổi logo hoặc thêm favicon, đặt logo.svg/png/webp/jpg và favicon.png/ico/svg vào app/assets/ theo app/assets/README.md rồi chạy lại ứng dụng. Ứng dụng không tự vẽ lại hay tải logo từ internet; khi xóa file logo, giao diện dùng biểu tượng chung màu đen kèm chữ "Lock&Lock". Khi thanh bên thu gọn hoặc màn hình hẹp (dưới 900 px), giao diện vẫn dùng logo ở thanh trên nhưng quay về biểu tượng chung ở thanh bên thu gọn. Chưa có favicon vì cần bản vuông chính thức.

Biểu đồ tròn "Chủ đề được nhắc nhiều nhất": đây là bài toán đa nhãn nên tỉ lệ "% review nhắc đến từng chủ đề" cộng lại vượt 100% (mẫu: 163%, trung bình 1,63 chủ đề mỗi review) và không vẽ được thành lát tròn. Các lát chia tổng lượt nhắc (mỗi chủ đề mà một review nhắc đến tính một lượt) nên cộng đúng 100%; bảng bên cạnh giữ cột % review để so với thẻ tóm tắt đen. Hai con số này khác nhau có chủ ý (ví dụ Chất lượng: 81,1% review, 49,6% lượt nhắc), khi báo cáo cần nói rõ đang dùng số nào.

## 10. Trang So sánh mô hình (v3.3, thẻ trên file ở v3.4, bỏ chữ nhận xét ở v3.5)

Trang thứ năm ở thanh bên, đặt cạnh nhau 4 mô hình trên đúng một thứ: **tập test của nhóm** (438 review, seed 42, ngưỡng 0,5, quy tắc 6.4). Gồm bảng chỉ số (Macro-F1, Micro-F1, Macro-P, Macro-R, Hamming loss, Subset accuracy, Val Macro-F1, ô tốt nhất mỗi cột có nền xám), biểu đồ F1 từng chủ đề kèm số review có nhãn, và dòng ghi nguồn số liệu. Trang không có câu nhận xét hay khuyến nghị nào: mọi con số đều do công thức của nhóm tính ra.

Nguồn số liệu: file app/assets/test_metrics.json. Trang không tính lại gì khi mở và không phụ thuộc mô hình đang nạp, nên mở được cả khi chạy `--mock` (khi đó số liệu vẫn là kết quả đã lưu của nhóm, không phải kết quả của mô hình mock).

Tạo hoặc cập nhật file số liệu, chạy trong repo của nhóm (thư mục có src/, models/, data/processed/):

    python scripts/make_test_metrics.py

Script đọc data/processed/reviews_processed.csv (cột split), models/embeddings/probs_{lr,svm,lgbm,phobert}_{test,val}.npy và models/model_card.json, rồi tính chỉ số bằng chính `compute_metrics` và `decide` của src/evaluate.py. Script dừng và báo lỗi nếu Macro-F1 tính lại lệch `test_macro_f1` trong model_card.json quá 1e-4 (thường do lẫn file probs của seed khác), và cảnh báo nếu `best_model` trong model_card khác mô hình có Val Macro-F1 cao nhất. Chạy lại script mỗi khi huấn luyện lại.

### Phần "Trên file bạn vừa nạp" (v3.4)

Thẻ đầu trang, theo luồng nhân viên: nạp file ở Nhập dữ liệu, sang So sánh mô hình xem chỉ số của 4 mô hình trên dữ liệu đó, rồi tự chọn mô hình ở ô Mô hình trong Nhập dữ liệu để xem kết quả ở Tổng quan và Danh sách review. App không đề xuất mô hình nào và không đặt mô hình mặc định nào lên trang này.

Mô hình đã huấn luyện sẵn và không huấn luyện lại trên file nạp vào: việc chia train/val/test (70/15/15, phân tầng, seed 42) đã làm một lần khi huấn luyện. Khi nạp file, app chỉ nhận ra phần test: mọi review có nhãn mà mô hình chưa từng học đều dùng làm tập test được, và thẻ ghi rõ "Đã tách N review test từ M dòng của file" kèm số review train/val đã loại. App không giả lập việc chia hay huấn luyện. Phần bên dưới thẻ là "Tham chiếu từ báo cáo": kết quả cố định của nhóm để đối chiếu, không đổi theo file nạp. Có ba tình huống:

1. **File có đủ 5 cột nhãn 0/1** (`giao_hang, chat_luong, gia_ca, dong_goi, cskh`, chấp nhận tên có dấu): mở trang là tự chạy (nút ẩn được trình duyệt tự bấm; nếu không tự chạy thì hiện nút). App lấy tập test theo thứ tự: bỏ dòng nhãn không đọc được và dòng không có chủ đề nào; nếu file có cột `split` (train/val/test) thì chỉ giữ dòng test; bỏ review có nội dung đã làm sạch trùng với train hoặc val trong data/processed/reviews_processed.csv của nhóm (tránh điểm cao giả); nếu còn hơn 1.000 dòng thì lấy ngẫu nhiên 1.000 (seed 42); ít hơn 30 dòng thì báo lý do chứ không tính. Sau đó chạy 4 mô hình (chỉ mã hóa PhoBERT một lần cho cả bốn) và hiện hai bảng: chỉ số bằng công thức của src/evaluate.py, và F1 từng chủ đề kèm số review (dưới 30 review dương thì ghi "mẫu nhỏ"). Ô nền xám đậm là giá trị tốt nhất trong cột; ngoài ra không có câu nhận xét nào. Có cảnh báo khi không kiểm tra được review trùng dữ liệu huấn luyện, khi tập test dưới 200 review và khi chủ đề có ít review dương. Dưới bảng có nút "Chọn mô hình ở Nhập dữ liệu", chỉ chuyển trang, không tự chọn mô hình.
2. **File chưa có nhãn** (ví dụ file xuất thẳng từ sàn): không tính được Precision, Recall hay F1 trên file này. Thẻ chỉ nói điều đó và hướng dẫn thêm 5 cột nhãn để so sánh ngay trên dữ liệu của mình; không nêu mô hình nào.
3. **Chưa có dữ liệu hoặc app chỉ nạp một mô hình** (ví dụ `--mock`): thẻ hướng dẫn tương ứng, phần "Tham chiếu từ báo cáo" bên dưới vẫn xem được.

Kết quả so sánh được nhớ theo nội dung file và ngưỡng, nên đổi mô hình ở Nhập dữ liệu rồi quay lại không phải chạy lại 4 mô hình; nạp file khác hoặc đổi ngưỡng thì chạy lại.

Giới hạn cần nói khi dùng: (a) kết quả chỉ đúng cho đúng file đó; tập test dưới vài trăm review thì chênh lệch giữa các mô hình dễ chỉ do mẫu (ở tập test chính thức 438 review, Macro-F1 của 4 mô hình chỉ cách nhau 0,010), nên app không xếp hạng hay đề xuất mô hình; (b) việc loại review trùng chỉ so được khi tìm thấy data/processed/reviews_processed.csv; (c) nhãn trong file phải do người gán theo cùng quy ước 5 chủ đề của nhóm, nếu khác quy ước thì điểm không phản ánh mô hình.

Lưu ý khi dùng số liệu vào báo cáo: đây là một lần chạy (seed 42). Nếu bảng 7.4 trong báo cáo là trung bình nhiều seed thì con số sẽ khác vài phần nghìn; hãy đối chiếu với bảng 7.4 và ghi rõ "lần chạy seed 42" nếu dùng số của trang này. Không có phần "nhập dữ liệu ngẫu nhiên để lấy chỉ số": review không có nhãn thật thì không tính được Precision, Recall hay F1, và chọn riêng một bộ test "thuận tiện" sẽ làm số liệu lệch khỏi báo cáo. Vì vậy thẻ "Trên file bạn vừa nạp" chỉ tính chỉ số khi file có nhãn thật.
