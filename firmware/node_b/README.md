# Firmware ESP32 - phần hộp chứa đồ

Trạng thái: mã của phần này nằm trong `firmware/station/` (bản 3, T29; mới biên dịch và thử logic cân, bản tin trên máy tính, chưa chạy trên board thật). Cùng một ESP32 với `node_a` (xem README ở đó). Hộp chứa đồ chỉ có **một load cell, một servo**, không còn 3 ngăn như thiết kế cũ.

Người viết: TV1 (Claude hỗ trợ), dựng mạch và thử: TV3. Việc liên quan: T12, T20, T24, T29, T25/T26 (hiệu chuẩn cân).

Phần cứng của hộp: HX711 hộp (DOUT 35, SCK 33, cấp 3,3 V), servo SG90 khóa nắp (GPIO 13, PWM 50 Hz bằng LEDC, nguồn 5 V riêng, GND chung với ESP32), LED đỏ (16) và LED xanh (17) qua 330 Ω, DHT11 (GPIO 14, module 3 chân). Bảng chân đầy đủ: `README.md` gốc, mục 3.2.

Yêu cầu chính: publish `lab/cabB/slot/1/state` (retained, có trường `n` ước lượng số cell pin), deadband 1 g và bù trôi điểm 0, lệnh mở hộp không hoàn tất trong 30 s thì khóa lại, Last Will `lab/ctrl/status`. Tổng khối lượng trong hộp kể cả tấm đỡ phải dưới khoảng 0,9 kg.
