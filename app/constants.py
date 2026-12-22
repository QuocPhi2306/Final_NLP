"""UI constants; independent of the research project's src/config.py."""
LABELS = {
    "giao_hang": "Giao hàng",
    "chat_luong": "Chất lượng",
    "gia_ca": "Giá cả",
    "dong_goi": "Đóng gói",
    "cskh": "CSKH",
}
# Màu chủ đề dùng để nhận diện (categorical), chỉ gắn với DỮ LIỆU, không dùng cho nút hay khung.
# Đã chạy validate_palette (nền #fff, thứ tự giao_hang → cskh): ΔE lân cận khi mù màu ≥ 11,8
# (ngưỡng 8), ΔE thị lực thường ≥ 23,0 (ngưỡng 15). Aqua, vàng và hồng thấp hơn 3:1 so với nền
# trắng nên mọi thanh/chấm màu đều đi kèm nhãn chữ hiển thị sẵn; chữ không bao giờ mang màu chủ đề.
COLORS = {
    "giao_hang": "#257de0", "chat_luong": "#00b894", "gia_ca": "#f2a600",
    "dong_goi": "#6a4ce2", "cskh": "#ee7fac",
}
# Gam xám một sắc độ cho ĐỘ LỚN (heatmap): 8 bước sáng → tối; độ sáng OKLCH giảm đơn điệu (ΔL giữa các bước 0,045 → 0,152).
SEQ_RAMP = ("#f5f5f5", "#e6e6e6", "#d2d2d2", "#b9b9b9", "#9a9a9a", "#767676", "#4d4d4d", "#262626")
# Thang thứ tự cho nhóm "1 / 2 / từ 3 chủ đề": độ sáng OKLCH 0,757 → 0,528 → 0,218 (ΔL ≥ 0,229), bước sáng nhất so với nền trắng 2,17:1.
ORDINAL = ("#b0b0b0", "#6b6b6b", "#1a1a1a")
MODEL_NAMES = {"lr": "Logistic Regression", "svm": "SVM (LinearSVC)",
               "lgbm": "LightGBM", "phobert": "PhoBERT (học sâu)", "mock": "TF-IDF + LR (mock)"}
THRESHOLD = 0.5
MAX_ROWS = 5000
MAX_FILE_BYTES = 25 * 1024 * 1024
MAX_TEXT_CHARS = 12000
MIN_GROUP_N = 15
BATCH_SIZE = 64
UNKNOWN = "(Không rõ)"
CATEGORIES = ["Đồ điện gia dụng nhà bếp", "Bình giữ nhiệt", "Nồi chảo",
              "Chăm sóc nhà cửa", "Dụng cụ nhà bếp", "Hộp cơm văn phòng",
              "Air Fryer", "Hộp đựng thực phẩm", "Chăm sóc cá nhân", "Sản phẩm cho bé"]
# Thứ tự cũng là thứ tự các ô chọn sàn trên trang Nhập dữ liệu
SOURCES = {"shopee": "Shopee", "tiktok": "TikTok Shop", "lazada": "Lazada", "tiki": "Tiki"}

# Ánh xạ chủ đề → bộ phận phụ trách. ĐÂY LÀ GIẢ ĐỊNH KINH DOANH của nhóm, không phải kết quả mô hình.
# Muốn đổi tên hoặc gộp nhiều chủ đề vào một bộ phận, chỉ cần sửa bảng này (mọi nơi khác tự cập nhật).
DEPARTMENTS = {
    "giao_hang": "Vận chuyển",
    "chat_luong": "Sản phẩm & QC",
    "gia_ca": "Kinh doanh",
    "dong_goi": "Kho & đóng gói",
    "cskh": "Chăm sóc khách hàng",
}
# Cờ "cần xem lại": tham số của GIAO DIỆN dùng để xếp thứ tự xem, KHÔNG phải kết quả nghiên cứu và không đổi
# nhãn được chọn (quy tắc 6.4 giữ nguyên). Điểm mô hình chưa hiệu chỉnh nên không đọc là xác suất.
# Mặc định ±0,05 quanh ngưỡng: trên dữ liệu 2.937 review với mô hình mock, ±0,10 đánh dấu khoảng 30% review
# (quá nhiều để ưu tiên). Tỉ lệ thật phụ thuộc mô hình; nên chọn mốc bằng tập validation có nhãn.
REVIEW_NEAR_MARGIN = 0.05
REVIEW_SHORT_WORDS = 3
