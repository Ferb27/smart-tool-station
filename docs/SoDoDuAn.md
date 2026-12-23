---
title: Smart Tool Station
markmap:
  initialExpandLevel: 3
  maxWidth: 340
  colorFreezeLevel: 2
---

# Smart Tool Station

## Mục tiêu
- Trạm mượn - trả dụng cụ thông minh, Edge AI, phòng thực hành điện tử
- Môn Kiến trúc và giao thức IoT, ĐH SPKT TP.HCM, GVHD PGS-TS Phan Văn Ca
- Nhóm 5 người (TV1 nhóm trưởng, viết toàn bộ code)
- Cho mượn
  - 4 dụng cụ không dùng điện: kìm cắt 112 g, kìm bấm cos (chưa cân), bộ tua vít 236 g, nhíp 18,5 g
  - Pin 18650 (khoảng 46 g/cell), tối đa 4 cell mỗi người, kho 6 cell

## Luồng sử dụng
- Mượn
  - Quẹt thẻ RFID 13,56 MHz
  - Phiên 60 s, chọn món trên web (`POST /api/borrow`)
  - Backend mở hộp (servo)
  - Chờ khối lượng hộp giảm đúng món, tối đa 30 s
  - Khóa hộp, ghi giao dịch, hạn trả 2 giờ
- Trả
  - Quẹt thẻ, đặt một loại vật lên khay
  - Khay ổn định > 5 g thì bật đèn, chụp ảnh
  - Điều kiện 1: AI đúng loại, độ tin cậy ≥ 0,8
  - Điều kiện 2: cân khớp dung sai
    - Dụng cụ: ± min(10 g; ½ phụ kiện nhẹ nhất)
    - Pin: n = round(Δm / 46), sai số ≤ 2 + 1,5·n g
  - Mở hộp, chờ khối lượng hộp tăng đúng món
  - Trả thiếu pin thì ghi nợ, chặn mượn, báo quản lý
- Báo hỏng
  - Nút ở quầy, món bị khóa chờ quản lý kiểm tra
  - Telegram báo ngay
- Cảnh báo
  - Sắp hết pin (còn ≤ 2 cell)
  - Quá hạn (quét 5 phút, nhắc 1 lần/ngày)
  - Bất thường khối lượng, AI không dùng được, nợ pin
  - Độ ẩm > 70 %

## Phần cứng
- Một ESP32 DevKit (WROOM-32, 38 chân), mạch hàn trên tấm đồng đục lỗ 9 × 15 cm
- Quầy trả
  - MFRC522 (SPI): SCK 18, MISO 19, MOSI 23, SS 5, RST 27
  - LCD 1602 + PCF8574 (I2C 21/22, qua BSS138)
  - HX711 khay: DOUT 34, SCK 32
  - Còi 25 và đèn khay 26 (S8050)
  - Nút báo hỏng GPIO 4
  - Camera: điện thoại dư (xem nhánh Camera)
- Hộp chứa đồ
  - HX711 hộp: DOUT 35, SCK 33, load cell 1 kg
  - Servo SG90 GPIO 13 (khóa nắp)
  - LED đỏ 16 (khóa), LED xanh 17 (mở)
  - DHT11 GPIO 14
  - Tổng khối lượng trong hộp < 0,9 kg
- Nguồn
  - Củ sạc 65 W → jack USB-C có dây → domino
  - 3 nhánh: servo (tụ 1000 µF), thanh 5 V, VIN ESP32 qua 1N5819
  - Polyfuse 2 A; GND servo nối chung GND ESP32
  - Jack USB-C: đo VOM, không ra 5 V thì hàn 2 điện trở 5,1 kΩ vào CC
  - Pi 4 nguồn riêng 5,1 V - 3 A
  - Ước tính: chờ 168 mA, làm việc 616 mA, đỉnh 1184 mA
- Thiết kế và hàn
  - KiCad (Duy), `Duy_tra_ket_qua/`, ERC báo không lỗi
  - Hình bố trí 1:1 `docs/BoTriTamDong.pdf`
  - Hướng dẫn hàn `docs/HuongDanHanTamDong.pdf`
  - Tính linh kiện nhỏ `docs/TinhToanLinhKienNho.xlsx`
  - Phải đo lại ESP32, HX711, BSS138 và đếm lỗ tấm thật trước khi hàn

## Raspberry Pi 4 (4 GB)
- Hệ điều hành
  - Raspberry Pi OS Lite 64-bit, Debian 13 Trixie, Python 3.13
  - SSH bằng khóa, IP hiện tại 192.168.1.2 (Wi-Fi nhà, chưa phát Wi-Fi trạm)
- Mạng (thiết kế, chưa làm)
  - Wi-Fi riêng `TramDungCu` (hostapd + dnsmasq), 192.168.4.0/24
  - Pi .1, ESP32 .11, điện thoại camera .12
  - Internet qua điện thoại tethering USB, chrony + fake-hwclock
- Mosquitto
  - Đã cài, chạy, tự khởi động; mới nghe localhost
  - Còn: user `esp32` / `backend`, ACL, mở cổng 1883
- Backend FastAPI (cổng 8000)
  - Luật mượn / trả, đăng nhập 2 vai trò, đăng ký thẻ
  - SQLite WAL, `synchronous=FULL`
  - Thông báo Telegram / Email, sao lưu 02:00 ra USB, OTA
  - Đã thử trên Pi: 133 test pass, chạy với Mosquitto thật và ESP32 giả
  - systemd `tram-backend` tự chạy khi bật Pi, Mosquitto có user + ACL (đã chạy thật)
  - Đã đặt mật khẩu quản lý (`MANAGER_PASSWORD_HASH`)
- Dịch vụ AI
  - `ai-edge-litert` (Trixie không có `tflite-runtime`)
  - Chưa có `model.tflite`

## Camera
- Điện thoại dư, IP Webcam, 192.168.4.12 cổng 8080
- Cố định trên khay, Pi lấy JPEG qua HTTP
- Ảnh huấn luyện phải chụp bằng đúng điện thoại, độ cao, góc khi demo
- Pi Camera OV5647 bỏ (hàng nghi giả)

## MQTT 3.1.1
- Mosquitto 192.168.4.1:1883, QoS 1, không TLS (mạng kín)
- Quầy: `lab/kioskA/card|tray|button|cmd|ack`
- Hộp: `lab/cabB/cmd|ack|slot/1/state|env`
- Trạng thái: `lab/ctrl/status` (Last Will, retained)
- OTA: `lab/ctrl/ota`
- Loại trùng `eid` (sự kiện) và `cid` (lệnh)
- Keepalive 30 s, phát hiện mất kết nối ≤ 45 s
- Đặc tả: `docs/mqtt_spec.md`

## Firmware ESP32
- `firmware/station` (PlatformIO, bản 3)
  - Cân HX711, lọc trung vị + trung bình trượt
  - Wi-Fi + MQTT, khóa servo trước khi vào Wi-Fi
  - OTA: SHA-256, rollback
- `firmware/test_modules`: sketch kiểm tra từng module (T12)
- `firmware/common`: bảng chân, bản tin, logic cân
- Mới biên dịch và thử logic trên máy tính

## AI nhận diện
- Phân loại 7 lớp
  - kìm cắt, kìm bấm cos, bộ tua vít, mỏ lết, nhíp, pin 18650
  - khay trống / vật lạ
- MobileNetV2 1.0, ảnh 224 × 224, TFLite INT8
- Mục tiêu ≥ 90 % và ≤ 0,5 s trên Pi
- Không đạt mới thử EfficientNet-Lite0 hoặc 320
- Dữ liệu: ≥ 150 ảnh/lớp, chia 70/15/15 theo phiên chụp
- `pi/ai/train_colab.ipynb`, `evaluate.py` (chưa chạy)

## Web (`web-ui/`)
- Trang sinh viên (điện thoại)
  - Đang mượn, hạn trả, trạng thái dụng cụ, số pin, lịch sử, báo hỏng
- Trang quản lý (5 tab)
  - Tổng quan, cảm biến, giao dịch, kho, thiết lập
- Cập nhật tức thời qua WebSocket
- Đăng nhập: MSSV + PIN 6 số, quản lý bằng mật khẩu, cookie 8 giờ

## Tiến độ
- Đã xong
  - Đề tài được duyệt, thiết kế chốt
  - Danh sách linh kiện + link rẻ nhất, cần mua thêm 340.229 đồng
  - Thẻ sinh viên 13,56 MHz, KiCad
  - Hình bố trí và hướng dẫn hàn
  - Firmware, backend, web, notebook AI (mới thử trên máy tính)
  - Pi cài OS, SSH, Mosquitto, backend thử được
- Đang làm / kế tiếp
  - Mua linh kiện, hàn mạch
  - Thử jack USB-C bằng VOM
  - Cấu hình Mosquitto thật, hotspot, systemd
  - Thử camera điện thoại
  - Chụp ảnh huấn luyện
- Chưa làm
  - Huấn luyện AI (cần ảnh)
  - Nạp firmware lên board thật
  - Hiệu chuẩn cân
  - Kiểm thử và đo đạc, báo cáo cuối, slide, video demo

## Kế hoạch 6 tuần
- Tuần 1: mua linh kiện, cài Pi và Wi-Fi riêng, cơ khí, thử camera
- Tuần 2: hàn mạch, gia công quầy và hộp, nạp firmware
- Tuần 3: thu ảnh và gán nhãn, huấn luyện, hiệu chuẩn cân
- Tuần 4: thử backend với Mosquitto và Pi thật, ghép đầu - cuối
- Tuần 5: kiểm thử và đo (cân, AI, độ trễ, công suất, điện)
- Tuần 6: báo cáo cuối, slide, video demo

## Phân công
- TV1 (18 việc): code firmware, backend, web, AI; huấn luyện; đặc tả MQTT; tích hợp
- TV2 (7): kiểm tra thẻ, KiCad, hàn mạch, nguồn, hiệu chuẩn cân khay
- TV3 (7): hộp chứa đồ, cơ khí hộp, cân hộp, đếm pin, đo điện
- TV4 (7): cơ khí quầy, giá đỡ điện thoại, IP camera, thu ảnh huấn luyện
- TV5 (10): Pi và mạng, mua hàng, gán nhãn ảnh, Telegram, đo độ trễ và công suất, báo cáo, slide
- Theo dõi: Google Sheet phân công (49 việc T01 - T49)

## Rủi ro chưa kiểm chứng
- Kích thước module và số lỗ tấm đồng là giá trị điển hình
- Jack USB-C có điện trở CC sẵn không
- VIN ESP32 ở dòng đỉnh sát mức tối thiểu 4,4 V
- Tải load cell hộp sát 1 kg
- Sai số cân theo vị trí đặt vật trên khay
- Độ trễ camera điện thoại qua Wi-Fi, điện thoại nóng và hao pin
- Chưa có model AI nên chưa có số đo độ chính xác
- DHT11 sai số lớn hơn thông số báo cáo (±2 °C)
- Mọi con số hiệu năng mới là mục tiêu hoặc ước tính

## Tài liệu và công cụ
- `README.md`: tổng quan, thiết kế chuẩn
- `docs/`
  - `HANDOFF.md`, `mqtt_spec.md`, `KiemThuLoi.md`
  - `HuongDanChupAnh.md`, `hardware_checklist.md`
  - Báo cáo: `BaoCaoRutGon`, `BaoCaoYTuong`
  - Bảng tính: linh kiện, phân công, ngân sách dòng điện
- `tools/`
  - `parts.json` → Excel / Google Sheet
  - `tasks.py` → phân công
  - `perfboard_layout.py`, `perfboard_guide.py` → hình mạch và hướng dẫn hàn
- `pi/backend` (app, tests, tools, config mẫu), `pi/ai`
