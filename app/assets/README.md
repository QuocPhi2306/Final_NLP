# Logo và biểu tượng tab của Lock&Lock

`logo.png` trong thư mục này là logo Lock&Lock do nhóm cung cấp (đã cắt phần trắng thừa, nền trong suốt, không chỉnh sửa gì khác). Logo là tài sản của thương hiệu: muốn đổi, nhóm thay bằng file chính thức khác (lấy từ bộ nhận diện thương hiệu hoặc trang chính thức của Lock&Lock). Ứng dụng không tự vẽ lại hay tải logo từ internet.

Đặt file rồi chạy lại ứng dụng (không cần sửa code):

| File | Dùng ở đâu | Ghi chú |
|---|---|---|
| `logo.svg` (hoặc `logo.png`, `logo.webp`, `logo.jpg`) | Đầu thanh bên, thay cho biểu tượng chung và chữ "Lock&Lock" | Tối đa 512 KB. Nên là bản ngang, nền trong suốt, hiển thị cao khoảng 34 px. Khi thanh bên thu gọn hoặc màn hình hẹp, giao diện dùng lại biểu tượng chung nếu cần |
| `favicon.png` (hoặc `favicon.ico`, `favicon.svg`) | Biểu tượng trên tab trình duyệt | Nên vuông, 32 hoặc 64 px |
| `platforms/shopee.png`, `platforms/tiktok.png`, `platforms/lazada.png`, `platforms/tiki.png` (cũng nhận svg, webp, jpg) | Logo trong bốn ô chọn sàn ở trang Nhập dữ liệu | Tối đa 256 KB mỗi file, hiển thị cao 72 px. Chưa có file thì ô chỉ hiện tên sàn dạng chữ |

Nếu có nhiều định dạng, thứ tự ưu tiên của logo là svg, png, webp, jpg. Xóa file thì giao diện vẫn chạy bình thường với biểu tượng chung màu đen. Chưa có favicon: nhóm nên cung cấp bản vuông chính thức, vì logo chữ ngang không thu nhỏ vừa tab trình duyệt.

## Logo bốn sàn (thư mục platforms)

Bốn file logo Shopee (bản có chữ Shopee), TikTok Shop, Lazada và Tiki do nhóm cung cấp. Mình chỉ cắt phần viền trắng thừa và tách nền thành trong suốt (logo TikTok Shop và Shopee gốc có nền ô caro dính vào ảnh, đã bỏ phần caro), không đổi màu hay hình dạng. Logo sàn là nhãn hiệu của từng sàn: muốn đổi, nhóm thay bằng bản chính thức khác cùng tên file; ứng dụng không tự vẽ hay tải logo từ internet.

Cách ô sàn hiển thị: logo ở trên, dòng "Lần nhập gần nhất" ở dưới. Cả bốn logo đã có chữ tên sàn nên ô không in lại tên; sàn nào chưa có file logo thì ô hiện tên sàn bằng chữ.
