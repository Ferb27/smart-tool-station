# Firmware ESP32 - phần quầy trả

Trạng thái: mã của phần này nằm trong `firmware/station/` (bản 3, T29; mới biên dịch và thử logic cân, bản tin trên máy tính, chưa chạy trên board thật). Thiết kế hiện tại chỉ dùng **một ESP32** cho cả quầy trả và hộp chứa đồ, nên `node_a` và `node_b` là hai phần của cùng một chương trình (hai nhóm topic MQTT `kioskA` và `cabB`). Nếu sau này tách hai board thì mỗi thư mục là một firmware.

Người viết: TV1 (Claude hỗ trợ). Việc liên quan (mã trong `docs/PhanCongNhiemVu.xlsx`): T12 sketch kiểm tra từng module, T20 firmware bản 1, T24 firmware bản 2 (HX711), T29 firmware bản 3 (Wi-Fi + MQTT). Dựng mạch và thử: TV2.

Phần cứng của quầy: RC522 (SPI: SCK 18, MISO 19, MOSI 23, SS 5, RST 27), LCD 1602 + PCF8574 (I2C: SDA 21, SCL 22, qua BSS138), HX711 khay (DOUT 34, SCK 32), còi (25) và đèn khay (26) qua S8050, nút báo hỏng (4). Bảng chân đầy đủ và các lưu ý: `README.md` gốc, mục 3.2.

Yêu cầu chính: quẹt thẻ chống lặp 2 s, nút báo hỏng chống dội 50 ms, khởi động xong đưa servo về vị trí khóa **trước khi vào Wi-Fi**, MQTT QoS 1 với `eid` lưu NVS (đặc tả: `docs/mqtt_spec.md`).
