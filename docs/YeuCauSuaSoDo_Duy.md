# Yêu cầu sửa sơ đồ nguyên lý KiCad (việc T07, gửi Duy)

Mình (TV1) đã đối chiếu file `TramDungCu_T07.net` với thiết kế chốt. Các chân GPIO, mức 3,3 V / 5 V, mạch BSS138, S8050 + diode còi, nối load cell, CC1/CC2 và polyfuse đều **đúng, giữ nguyên**. Cần sửa các mục dưới đây rồi gửi lại **file `.kicad_sch` (cả thư mục dự án)** cùng PDF mới. Lần trước chỉ có `.net` và `.pdf` nên bên mình không sửa tiếp được.

## A. Sửa bắt buộc

| # | Chỗ | Hiện tại | Sửa thành |
|---|---|---|---|
| 1 | Tiêu đề (title block, comment 1) | "1x ESP32-WROOM-32 (30P) + Breadboard 830" | "ESP32 DevKit (WROOM-32, 30 chân), hàn trên tấm đồng đục lỗ (perfboard)" |
| 2 | S1 và net `DHT22_DATA` | DHT22 | DHT11 (module 3 chân), đổi tên net thành `DHT11_DATA` |
| 3 | R11 (4,7 kΩ giữa 3V3 và DATA của DHT) | Có | **Xóa**: module DHT11 3 chân đã có sẵn điện trở kéo lên |
| 4 | R4 (nền Q2, đèn khay) | 220 Ω | **470 Ω**. Với 220 Ω dòng ra GPIO26 khoảng 11,8 mA, sát giới hạn; 470 Ω còn 5,5 mA mà S8050 vẫn đủ cho khoảng 120 mA |
| 5 | Domino J2 | Các chân `5V_IN`, `+5V_SERVO`, `+5V_BB`, `+5V_ESP` là 4 net rời nhau, nguồn không nối tới ba nhánh | Cho cả 4 chân là **một net 5 V** trong sơ đồ (đúng như domino nối bên trong). Chân GND thì `GND_IN` và `GND_STAR` cùng net GND như đang làm. Sửa xong chạy ERC phải không còn cảnh báo nguồn chưa cấp |
| 6 | Chân ESP32 để trống: EN, GPIO0, 2, 12, 15, 36, 39, TX0, RX0 | Chưa có cờ | Gắn cờ **no connect (X)** cho các chân này |

## B. Nên thêm

| # | Việc | Lý do |
|---|---|---|
| 7 | Thêm tụ **10 µF** (điện phân hoặc gốm) song song với 100 nF ở chân VCC của mỗi HX711 (U3 và U5) | HX711 lấy 3,3 V từ ESP32 nên chịu nhiễu khi Wi-Fi phát; thêm tụ để giảm nhiễu lên số cân |
| 8 | Ghi chú trên sơ đồ ở nhánh nguồn, cạnh R1 và R2: "chỉ gắn nếu jack USB-C chưa có sẵn 5,1 kΩ; đo trước khi hàn" | Nếu jack đã có sẵn mà gắn thêm thì CC bị hai điện trở song song (khoảng 2,55 kΩ), củ sạc có thể không ra 5 V |
| 9 | Ghi chú: "GND servo nối chung GND ESP32; servo chỉ nhận tín hiệu từ GPIO13; PWM tắt sau khi quay xong" | Cho TV2 khi hàn (nhắc lại README mục 3.3) |
| 10 | Chạy ERC trong KiCad, sửa hết lỗi, chụp màn hình báo cáo ERC (không còn lỗi hoặc chỉ còn cảnh báo đã giải thích) | Thầy yêu cầu có bước kiểm chứng trước khi hàn |

## C. Nộp lại

1. Thư mục dự án KiCad (có `.kicad_sch`, `.kicad_pro`).
2. PDF sơ đồ mới, `.net` mới (hoặc để mình tự sinh từ `.kicad_sch`).
3. Bảng chân `TramDungCu_T07_GPIO_Map.csv` cập nhật (đổi DHT22 thành DHT11, đúng với bảng 3.2 trong README).
4. Một dòng ghi những mục đã sửa và mục nào chưa làm được.

Chú thích: số liệu dòng điện ở mục 4 là tính từ datasheet, chưa đo.
