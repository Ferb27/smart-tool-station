# Đặc tả bản tin MQTT (task T01, đã chốt cho thiết kế 1 ESP32)

Cập nhật 5/12/2026: hiện chỉ có **một ESP32** điều khiển cả quầy trả và hộp chứa đồ, nên chỉ có **một client MQTT**. Hai nhóm topic `lab/kioskA/*` (quầy) và `lab/cabB/*` (hộp) giữ nguyên theo chức năng. Hộp chỉ có một khoang nên chỉ dùng `slot/1`.

Broker: Mosquitto trên Raspberry Pi 4 tại `192.168.4.1:1883`, MQTT 3.1.1, xác thực user/password + ACL, không TLS (mạng Wi-Fi kín). Mạng: Pi phát Wi-Fi `TramDungCu` (2,4 GHz, WPA2-PSK, kênh 6); ESP32 `192.168.4.11` (giữ IP theo MAC), điện thoại camera `192.168.4.12`. Không dùng Wi-Fi của trường.

## Phân quyền người dùng MQTT (ACL)

| User | Quyền ghi (publish) | Quyền đọc (subscribe) |
|---|---|---|
| `esp32` | `lab/kioskA/card`, `lab/kioskA/tray`, `lab/kioskA/button`, `lab/kioskA/ack`, `lab/cabB/ack`, `lab/cabB/slot/1/state`, `lab/cabB/env`, `lab/ctrl/status` | `lab/kioskA/cmd`, `lab/cabB/cmd`, `lab/ctrl/ota` |
| `backend` | `lab/#` | `lab/#` |

Mật khẩu của hai user đặt trong `/etc/tram/env` và file passwd của Mosquitto, không đưa vào repo.

## Quy ước chung

- Mọi bản tin dùng **QoS 1**. QoS 1 có thể giao một bản tin nhiều lần nên bên nhận tự loại trùng.
- **`eid`** (sự kiện từ ESP32) có dạng `E<lần khởi động>-<số thứ tự>`, ví dụ `E12-345`: số lần khởi động lưu trong NVS (tăng 1 mỗi lần bật nguồn), số thứ tự tăng trong RAM từ 1. Cách này không ghi NVS mỗi bản tin, và `eid` không bị trùng lại sau khi khởi động lại hay xóa flash (backend lưu `eid` đã xử lý, nếu bộ đếm quay về 0 thì sự kiện mới bị bỏ nhầm). Backend lưu `eid` trong bảng `processed_events` và bỏ bản tin trùng.
- **`cid`** (lệnh từ backend) có dạng `C-<giờ khởi động backend>-<số thứ tự>`, ví dụ `C-1796000000-88` (không trùng sau khi backend khởi động lại). ESP32 trả `ack` kèm đúng `cid` đó; nhận lại lệnh có `cid` đã xử lý thì chỉ trả lại `ack`, không làm lại.
- Keepalive 30 s. Khi kết nối, ESP32 khai báo Last Will `lab/ctrl/status = "offline"` (retained) và publish `"online"` (retained) ngay khi kết nối xong. Broker phát hiện mất kết nối sau tối đa 45 s (1,5 × keepalive).
- Khối lượng tính bằng gam, kiểu số thực, làm tròn 0,1 g.
- Dung sai khối lượng của từng dụng cụ = min(10 g, ½ khối lượng phụ kiện nhẹ nhất), lưu trong CSDL, không dùng phần trăm.
- Pin AA: `n = round(|Δm| / m_unit)` (`m_unit` ≈ 13,7 g); chỉ chấp nhận khi `|Δm − n·m_unit| ≤ 2 g + 0,5 g × n`.
- **Khi khởi động**: ESP32 đưa servo về vị trí khóa và bật LED đỏ **trước khi vào Wi-Fi**; sau mỗi lần kết nối MQTT (kể cả kết nối lại) publish lại `lab/cabB/slot/1/state` với trạng thái thật để ghi đè bản tin retained cũ. Cân hộp chưa hiệu chuẩn thì publish payload rỗng (retained) lên topic này để xóa bản cũ; backend bỏ trạng thái hộp và không cho mượn.
- Lệnh `unlock` không hoàn tất trong **30 s** (hộp không được mở, hoặc mở rồi không đóng) thì ESP32 tự khóa lại và gửi `ack` với `"ok":false`.

## Danh sách topic

| Topic | Chiều | Retain | Ví dụ payload |
|---|---|---|---|
| `lab/kioskA/card` | ESP32 → Pi | không | `{"eid":"E12-1","uid":"04A1B2C3"}` |
| `lab/kioskA/tray` | ESP32 → Pi | không | `{"eid":"E12-2","m":352.4,"stable":true}` |
| `lab/kioskA/button` | ESP32 → Pi | không | `{"eid":"E12-3","btn":"fault"}` (nút báo hỏng) |
| `lab/kioskA/cmd` | Pi → ESP32 | không | `{"cid":"C-88","lcd":["Dat dung cu","len khay"],"lamp":1,"beep":1}`<br>Chế độ đăng ký thẻ: `{"cid":"C-90","mode":"enroll","lcd":["Quet the moi","tai quay"]}`<br>Hiệu chuẩn cân từ xa: gửi chữ thường `weights` hoặc `cal ...` (như trên Serial), hoặc `servo <góc 0-180>` để quay thử servo khi lắp hộp, `temp` (nhiệt độ chip, xung CPU) và `eco on\|off` (bật/tắt tiết kiệm điện để đo so sánh); ESP32 trả lời ở `lab/kioskA/ack` với `"cid":"can"` và trường `msg`. |
| `lab/kioskA/ack` | ESP32 → Pi | không | `{"cid":"C-88","ok":true}` |
| `lab/cabB/cmd` | Pi → ESP32 | không | `{"cid":"C-89","action":"unlock"}` (`action` ∈ `unlock`, `lock`) |
| `lab/cabB/ack` | ESP32 → Pi | không | `{"cid":"C-89","ok":true}` |
| `lab/cabB/slot/1/state` | ESP32 → Pi | **có** | `{"eid":"E12-4","g":352.1,"stable":true,"lock":"locked","n":0}` |
| `lab/cabB/env` | ESP32 → Pi | không | `{"t":29.4,"rh":72.5}` (DHT11 mỗi 2 s; `rh` > 70 % cảnh báo thay gói hút ẩm) |
| `lab/ctrl/status` | ESP32 → Pi | **có** | `"online"` hoặc `"offline"` (Last Will) |
| `lab/ctrl/ota` | Pi → ESP32 | không | `{"version":"0.3.2","url":"http://192.168.4.1:8000/ota/esp32.bin?t=<mã dùng một phiên>","sha256":"<64 ký tự hex>"}` |
| `lab/ctrl/ota/status` | ESP32 → Pi | **có** (chỉ `boot`) | `{"state":"boot","version":"0.3.1","boot":12,"err":""}` mỗi lần nối MQTT; `{"state":"failed","version":"0.3.0","boot":12,"err":"sha256"}` khi từ chối hoặc tải lỗi (vẫn chạy bản cũ) |

Ý nghĩa các trường:

- `lcd`: mảng 1 - 2 chuỗi, mỗi chuỗi tối đa **16 ký tự ASCII không dấu** (LCD 1602 không hiện được tiếng Việt có dấu). ESP32 cắt bớt nếu dài hơn, thay ký tự ngoài ASCII bằng `?`.
- `lamp`: `1` bật, `0` tắt đèn khay. `beep`: số tiếng bíp ngắn (0 - 5).
- Trong `cmd` của quầy, mọi trường trừ `cid` đều tùy chọn; trường nào không có thì giữ nguyên trạng thái cũ.
- `tray.m`: khối lượng khay (g). `stable` = `true` khi dao động dưới **1 g trong 1 s**. ESP32 publish khi `stable` đổi trạng thái hoặc khối lượng đổi từ 1 g trở lên, tối đa 2 bản tin mỗi giây. Dưới 5 g coi là khay trống nên không gửi; riêng lúc vật vừa được nhấc đi, ESP32 gửi đúng một bản tin `m` = 0, `stable` = `true` để backend biết khay đã trống.
- `slot/1/state.g`: khối lượng hộp (g) gồm cả tấm đỡ. `lock` ∈ `"locked"`, `"open"`. `n`: số cell pin ước lượng của lượng thay đổi so với lần khóa gần nhất = `round(|g − g_lần_khóa| / 46)`; chỉ là gợi ý, backend tự tính lại khi xử lý giao dịch.
- `env` không có `eid` vì là số đo định kỳ, nhận trùng cũng vô hại.
- OTA (T34): backend chỉ gửi `lab/ctrl/ota` khi ESP32 online, không có phiên/giao dịch đang mở, và `version` khác bản đang chạy. `url` có mã `t` dùng một phiên (10 phút) vì file `.bin` chứa mật khẩu Wi-Fi/MQTT. ESP32 tải, tính SHA-256 trong lúc tải, khớp mới đổi phân vùng và khởi động lại; lỗi thì gửi `failed` với `err` ∈ `bad_cmd`, `same_version`, `busy`, `url`, `http`, `size`, `space`, `short`, `write`, `sha256`, `end`. Bản mới phải nối được MQTT trong 2 phút (lúc đó gửi `boot` và xác nhận bản mới), nếu không bootloader quay về bản cũ. `boot` là số lần khởi động: backend thấy `boot` tăng và `version` khác bản yêu cầu thì báo rollback.

## Đã chốt (T01)

- [x] `lcd`: mỗi phần tử tối đa 16 ký tự, ASCII không dấu.
- [x] `action`: chỉ có `unlock` và `lock`.
- [x] Quầy có topic `ack` riêng: `lab/kioskA/ack`.
- [x] Ngưỡng `stable`: dao động dưới 1 g trong 1 s.

## Đề xuất thêm khi sửa cho 1 ESP32 (TV1 xem lại)

- Một user MQTT `esp32` thay cho `kioska` và `cabb`.
- Một topic OTA `lab/ctrl/ota` thay cho `lab/{node}/ota`.
- Định dạng `eid` mới như trên (có số lần khởi động) và bỏ `eid` khỏi `env`.
- Trường `n` định nghĩa theo độ đổi so với lần khóa gần nhất, vì hộp chỉ có một load cell chung cho dụng cụ và pin.
