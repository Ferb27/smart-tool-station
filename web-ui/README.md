# Giao diện web (Smart Tool Station)

HTML + CSS + JavaScript thuần, không cần npm hay bước build. Do backend FastAPI (`pi/backend`) phục vụ tại `/`, nên mở `http://localhost:8000/` (máy phát triển) hoặc `http://tram.local:8000/` (trên Pi). **Không mở trực tiếp bằng file://** vì trang gọi API cùng địa chỉ và dùng cookie đăng nhập.

Trạng thái (T28): đã nối với backend thật. Đã thử trong trình duyệt với backend thật, broker giả lập (amqtt) và ESP32 giả: đăng nhập hai vai trò, đăng ký thẻ, quẹt thẻ, mượn rồi trả một dụng cụ (luồng trả chạy với `AI_OPTIONAL=1`, camera không nối), trang tự cập nhật không cần tải lại. **Chưa thử trên Pi, điện thoại Android/iPhone (T36) và ESP32 thật.**

## File

- `index.html`: chọn vai trò. `login.html` + `login.js`: đăng nhập sinh viên (MSSV + PIN) hoặc quản lý (mật khẩu).
- `student.html` + `student.js`: thông tin, dụng cụ đang mượn và đếm ngược hạn trả, danh sách dụng cụ có nút Mượn (hiện khi đã quẹt thẻ ở quầy), mượn pin 1 - 4 cell, lịch sử, báo hỏng.
- `manager.html` + `manager.js`: 5 tab. Tổng quan (số liệu, thiết bị, cảnh báo, nhật ký sự kiện), Cảm biến (khối lượng khay và hộp, nhiệt độ, độ ẩm, biểu đồ 5 phút), Giao dịch, Kho (gắn / gỡ cờ chờ kiểm tra), Thiết lập (thêm sinh viên, đăng ký thẻ, khóa tài khoản).
- `api.js`: phần dùng chung (gọi API, kiểm tra đăng nhập, WebSocket tự nối lại sau 3 giây, hàm `esc` chống chèn HTML).
- `style.css`: định dạng chung.

## Quyết định cần biết

- **Không dùng CDN:** Wi-Fi `TramDungCu` không có Internet, nên đã bỏ Chart.js và Google Fonts (font hệ thống thay thế). Biểu đồ vẽ tay bằng canvas, **chỉ giữ trong bộ nhớ trình duyệt**, tải lại trang là mất lịch sử (lịch sử cảm biến lâu dài chưa có).
- **Phân quyền ở backend**, trang chỉ ẩn / chuyển trang cho tiện: sinh viên mở `manager.html` bị đưa về `student.html`; gọi thẳng API quản lý trả 403.
- **Cache:** backend gửi `Cache-Control: no-cache` cho file web, nên sau khi cập nhật trình duyệt tự lấy bản mới.
- **Bản mẫu cũ** (hai node, tủ 2 ngăn + hộc pin, dữ liệu giả `data.js`, `app.js`) đã bỏ; xem lịch sử Git nếu cần tham khảo.

## Chưa có

- Nút "Tắt hệ thống" nằm ở tab Thiết lập (T33). Các khối mạng, sao lưu của bản mẫu cũ đã bỏ vì chưa có dữ liệu thật; nhắc quá hạn và sao lưu chạy ở backend, báo lỗi qua mục Cảnh báo.
- Tên dụng cụ lấy từ CSDL (đang không dấu, như dữ liệu mẫu `Kim cat`); đổi sang có dấu thì LCD vẫn tự bỏ dấu.
- Giờ trên trang tính theo múi giờ trình duyệt, backend ghi giờ của Pi; hai bên cùng múi giờ Việt Nam thì khớp.
