# Danh sách kiểm tra phần cứng trước khi làm

Tài liệu này gom những điểm **chưa được xác minh trên phần cứng thật** và cách kiểm tra từng điểm. Mọi con số trong báo cáo (sai số cân, độ trễ, công suất) hiện chỉ là mục tiêu hoặc ước tính; chỉ được coi là đạt khi đã đo và ghi lại ở cột "Kết quả" dưới đây.

Quy ước trạng thái: ☐ chưa làm · ☑ đã làm và đạt · ✗ đã làm nhưng không đạt (ghi cách xử lý).

## A. Trước khi đặt mua (không cần phần cứng, làm ngay)

| # | Việc | Cách kiểm tra | Kết quả |
|---|---|---|---|
| A1 | Thẻ sinh viên có đọc được bằng RC522 không | Dùng điện thoại Android có NFC, cài ứng dụng đọc thẻ (ví dụ NFC Tools hoặc MIFARE Classic Tool) và áp thẻ vào: thẻ phải là **13,56 MHz, ISO/IEC 14443A**. Thẻ 125 kHz thì RC522 không đọc được, phải đổi sang RDM6300 (UART). Nếu thẻ không đọc được, cần mua thêm thẻ MIFARE để thử. | ☐ |
| A2 | Board ESP32 đúng loại | Phải là **ESP32-WROOM-32** (DevKit 38 chân: 2 hàng × 19; GPIO6-11 in trên board là CLK, SD0-SD3, CMD, không dùng). Không dùng WROVER (GPIO 16, 17 bị PSRAM chiếm, mà Node B dùng GPIO 16, 17) và không dùng ESP32-S3/C3 (khác sơ đồ chân). Đối chiếu sơ đồ chân của đúng board với Bảng 4, 5 trong báo cáo. | ☐ |
| A3 | Module HX711 | Hỏi người bán hoặc xem ảnh: chân RATE nối GND (10 mẫu/s) hay nối VCC (80 mẫu/s). Với board xanh phổ biến, RATE thường nối GND qua một đường mạch nhỏ giữa hai điểm hàn; nếu bản của bạn khác thì cắt hoặc hàn lại cho đúng 10 mẫu/s (80 mẫu/s nhiễu hơn). | ☐ |
| A4 | Load cell 1 kg | Loại thanh 4 dây, ghi rõ kích thước và cỡ ren vít bắt (M4 hay M5) **trước khi cắt tấm đế**. Hỏi chiều dài dây (thường ngắn, đặt HX711 sát load cell). Cần 2 tấm đế mỗi load cell, một đầu cố định, một đầu chịu tải, có khe hở để thanh uốn. | ☐ |
| A5 | Module LCD 1602 I2C | Địa chỉ I2C là 0x27 (PCF8574) hay 0x3F (PCF8574A); ghi lại để firmware dùng đúng. Module BSS138 phải có điện trở kéo lên ở cả hai phía (3,3 V và 5 V). | ☐ |
| A6 | Camera | Cáp CSI 15 chân đúng cho Raspberry Pi 4 (không phải loại 22 chân của Pi Zero). OV5647 lấy nét cố định ở xa; ở khoảng cách khay (khoảng 25–35 cm) cần xoay vòng lấy nét. Hỏi người bán loại có vòng chỉnh lấy nét. | ☐ |
| A7 | Pin AA | Các viên cùng một loại (cân đếm theo khối lượng 1 viên; đã đo 13,7 g/viên ngày 26/12), không phồng, không chảy nước, đầu cực không rỉ. Khay đựng phải vừa kích thước thật. | ☐ |
| A8 | Dụng cụ nhóm đã có | Mỏ hàn + thiếc, đồng hồ VOM, dao rọc, keo dán hoặc súng bắn keo (danh sách linh kiện không có keo), tua vít, thước, cân tiểu ly của lab. Thiếu món nào thì bổ sung vào danh sách mua. | ☐ |

## B. Thử từng module trước khi hàn (cắm tạm lên breadboard hoặc dây nối)

Làm theo thứ tự này. Chưa đạt mục nào thì chưa hàn mục sau.

| # | Việc | Tiêu chí đạt | Kết quả |
|---|---|---|---|
| B1 | Đo thông mạch nguồn trên tấm hàn: 5 V, 3,3 V, GND đôi một | Không chập; điện trở giữa 5 V và GND không bằng 0 | ☐ |
| B2 | ESP32 nạp code nhấp nháy LED, đo chân 3V3 | 3,3 V ± 0,1 V | ☐ |
| B3 | HX711 + load cell: đọc giá trị thô khi để yên | Dao động ổn định; hiệu chuẩn hai điểm (rỗng và vật mẫu đã cân) cho sai số ≤ ±2 g | ☐ |
| B4 | RC522: đọc UID | Đọc được thẻ ở 3–5 cm, UID ổn định; module chỉ cấp 3,3 V | ☐ |
| B5 | LCD qua mạch BSS138 | Hiện chữ rõ; đo SDA/SCL phía ESP32 không vượt 3,3 V | ☐ |
| B6 | Servo SG90: mở/khóa từng cái | Quay đủ góc; không giật khi vừa cấp nguồn (firmware đưa về vị trí khóa trước khi vào Wi-Fi) | ☐ |
| B7 | DHT11 (module 3 chân) đọc nhiệt độ, độ ẩm | Cách nhau ≥ 1 s giữa hai lần đọc; giá trị hợp lý (thử hà hơi vào cảm biến thấy độ ẩm tăng) | ☐ |
| B8 | Transistor S8050 cho đèn khay và còi (điện trở nền 1 kΩ) | Đèn sáng/tắt đúng theo GPIO; còi kêu khi GPIO lên mức cao | ☐ |
| B9 | Nguồn: chỉ cấp **một** nguồn cho ESP32 tại một thời điểm | Không cắm USB nạp code khi đã cấp 5 V ngoài vào chân VIN, trừ khi đã có diode Schottky nối tiếp (nhiều board không chặn dòng chảy ngược lên cổng USB của máy tính) | ☐ |

## C. Rủi ro đo lường và cơ khí (làm khi đã có load cell và khay)

| # | Việc | Cách kiểm tra | Tiêu chí đạt | Kết quả |
|---|---|---|---|---|
| C1 | **Sai số theo vị trí đặt vật (eccentric load)** | Một load cell dưới khay lớn đọc khác nhau tùy chỗ đặt. Đặt cùng một vật mẫu (khoảng 1/3 tải) ở 5 vị trí: bốn góc và giữa khay, đọc lại | Chênh lệch giữa các vị trí ≤ ±2 g; nếu lớn thì thu nhỏ khay, hoặc bỏ bớt vùng đặt (xốp định vị), hoặc đổi sang khay nhỏ hơn | ☐ |
| C2 | Trôi theo thời gian | Để khay có vật mẫu 10 phút, theo dõi giá trị | Trôi ≤ 1 g | ☐ |
| C3 | Servo, cửa và dây không tác động lên phần cân | Mở/đóng cửa, servo kéo chốt trong lúc đo | Giá trị cân không đổi quá 1 g; servo và bản lề bắt vào khung cố định, không bắt vào tấm đặt vật | ☐ |
| C4 | Quá tải | Ốc chặn dưới tấm đế cách khoảng 1 mm | Thả nhẹ một dụng cụ nặng nhất từ 5 cm không làm lệch điểm 0 | ☐ |
| C5 | Đếm pin | Cân 10 viên lấy khối lượng trung bình; thử mượn/trả 1, 2, 3, 4 viên, mỗi mức 20 lần | Đếm đúng 100 % theo công thức dung sai `2 g + 0,5 g × n` | ☐ |
| C6 | Lấy nét camera | Đặt camera ở độ cao thật so với khay, chụp ảnh dụng cụ | Chữ khắc và cạnh dụng cụ rõ nét ở ảnh 640 × 480; nếu mờ thì chỉnh vòng lấy nét | ☐ |
| C7 | Ánh sáng | Chụp với đèn khay bật, trong phòng sáng và phòng tối | Hai ảnh có độ sáng và bóng đổ gần nhau | ☐ |

## D. Điện

| # | Việc | Cách đo | Tiêu chí đạt | Kết quả |
|---|---|---|---|---|
| D1 | Dòng đỉnh Node A và Node B | Đồng hồ đo dòng hoặc đồng hồ USB, chụp lúc Wi-Fi phát và lúc servo mở | Tổng hai node dưới 2 A (adapter 3 A); ghi số thực vào Bảng 14 | ☐ |
| D2 | Điện áp 5 V khi servo chạy | Đo tại chân VIN của ESP32 và tại servo | Không tụt dưới 4,7 V; ESP32 không tự khởi động lại | ☐ |
| D3 | Nhiệt độ bộ điều áp trên board ESP32 | Chạm tay hoặc nhiệt kế sau 30 phút chạy | Ấm, không nóng đến mức không chạm được | ☐ |
| D4 | Pi 4 khi vừa chạy AI vừa phát Wi-Fi và cấp điện cho điện thoại, USB flash | Theo dõi `vcgencmd get_throttled` và nhiệt độ | Không báo thiếu điện hoặc tự hạ xung | ☐ |

## E. Raspberry Pi

| # | Việc | Tiêu chí đạt | Kết quả |
|---|---|---|---|
| E1 | Camera được nhận | `rpicam-hello --list-cameras` thấy OV5647. Nếu không thấy: kiểm tra cáp, `dmesg`, và cấu hình trong `config.txt` (chưa xác minh dòng cấu hình cần thêm cho OV5647 trên bản Raspberry Pi OS đang dùng) | ☐ |
| E2 | Môi trường chạy mô hình | Xác nhận phiên bản Python của bản Raspberry Pi OS đang dùng có gói `tflite-runtime` (hoặc gói thay thế LiteRT) cho kiến trúc aarch64; chạy thử một mô hình mẫu và đo thời gian suy luận (việc T10) | ☐ |
| E3 | Wi-Fi AP | Laptop nối được `TramDungCu`, hai ESP32 nhận IP đã giữ chỗ | ☐ |
| E4 | Chia sẻ mạng USB | Thử cả điện thoại Android và iPhone, ghi lại giao diện mạng (`usb0` hay khác) và việc có ra Internet không (việc T49) | ☐ |
| E5 | Tên miền nội bộ và QR | `http://tram.local:8000` mở được trên Android và iPhone; thử xem điện thoại có tự thoát Wi-Fi khi không có Internet | ☐ |

## F. Quyết định còn mở (TV1 chốt trong việc T01)

Bốn mục trong `docs/mqtt_spec.md` còn chưa được đánh dấu. Đề xuất mặc định để nhóm duyệt nhanh:

1. **Nội dung LCD**: mỗi dòng tối đa 16 ký tự, chỉ ký tự ASCII không dấu (LCD 1602 không hiển thị tiếng Việt có dấu); web hiển thị đầy đủ có dấu.
2. **`action` của lệnh Node B**: chỉ có `unlock` và `lock`.
3. **Node A có `ack` riêng không**: đề xuất có (`lab/kioskA/ack`, kèm `cid`), để backend biết lệnh LCD/đèn/còi/đăng ký thẻ đã tới nơi.
4. **Ngưỡng `stable`**: dao động dưới 1 g trong 1 s.

## G. An toàn khi dùng pin

- Chỉ dùng pin AA cùng một loại, không phồng, không chảy nước, không rỉ đầu cực.
- Khay đựng bằng nhựa, chia ngăn từng cell, không để lẫn kim loại (vít, kìm) trong hộc pin.
- Không cho mượn pin đã rơi, móp hoặc nóng bất thường; quản lý kiểm tra định kỳ.
