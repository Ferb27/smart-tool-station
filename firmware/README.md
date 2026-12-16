# Firmware ESP32

Hai project PlatformIO, dùng chung bảng chân `common/pins.h`:

- `test_modules/`: **sketch kiểm tra từng module** (việc T12). TV2, TV3 nạp để thử trước khi hàn, theo mục B của [docs/hardware_checklist.md](../docs/hardware_checklist.md).
- `station/`: **firmware chính** của một ESP32 (quầy trả + hộp), hiện là **bản 3 (T29)** = bản 1 (T20) + hai cân HX711 (T24) + Wi-Fi/MQTT; vẫn thử được bằng lệnh Serial. Xem các mục "Firmware bản 1", "Cân HX711 (bản 2)", "Wi-Fi + MQTT (bản 3)" bên dưới.

`node_a/` và `node_b/` chỉ còn README ghi yêu cầu của từng phần; mã nằm trong `station/`.

## Chuẩn bị

1. Cài **VS Code** và extension **PlatformIO IDE** (hoặc `pip install platformio`).
2. Mở thư mục `firmware/test_modules` (lần đầu PlatformIO tự tải thư viện, cần Internet).
3. Cắm ESP32 DevKit bằng cáp micro USB (cáp có truyền dữ liệu, không phải cáp chỉ sạc). Nếu máy không nhận cổng COM, cài driver CP210x hoặc CH340 tùy board.

**Nguồn:** khi nạp bằng USB thì không cấp 5 V ngoài vào VIN cùng lúc, trừ khi đã có diode 1N5819 nối tiếp (mục B9). Servo và đèn khay nên dùng nguồn 5 V ngoài, nhớ nối GND chung với ESP32.

## Nạp và xem kết quả

Chạy trong thư mục `firmware/test_modules` (thay `rc522` bằng tên sketch):

```powershell
pio run -e rc522 -t upload
```

```powershell
pio device monitor
```

Thoát màn hình Serial bằng Ctrl+C. Nếu nạp báo lỗi "Failed to connect", giữ nút **BOOT** trên board lúc PlatformIO hiện "Connecting...", rồi thả ra. Nếu có nhiều cổng, thêm `--upload-port COM5` (xem cổng trong Device Manager).

Biên dịch thử tất cả sketch: `pio run`.

## Các sketch

Làm theo thứ tự này (khớp mục B của checklist). Chưa đạt thì chưa hàn mục sau.

| Env | Thử gì | Chân | Đạt khi | Mục B |
|---|---|---|---|---|
| `led` | LED đỏ, LED xanh | 16, 17 | Hai LED sáng luân phiên mỗi 1 s | B2 |
| `i2c_scan` | Dò địa chỉ I2C | SDA 21, SCL 22 | In ra địa chỉ OLED (0x3C hoặc 0x3D), ghi lại để dùng cho firmware | B5 |
| `lcd` | OLED 1.3 inch SH1106 (cấp 3,3 V, nối thẳng, không BSS138) | 21, 22 | Dòng 1 "Tram dung cu", dòng 2 đếm giây | B5 |
| `rc522` | RFID | 18, 19, 23, 5, 27 | In `RC522 version = 0x91` hoặc `0x92`; quẹt thẻ in UID và loại thẻ, quẹt lại trong 2 s không in lặp | B4 |
| `hx711_tray` | HX711 khay | DOUT 34, SCK 32 | In `raw`, `lech`, `nhieu`; đặt vật nặng thì `lech` đổi rõ; tốc độ khoảng 10 mẫu/s | B3 |
| `hx711_box` | HX711 hộp | DOUT 35, SCK 33 | Như trên | B3 |
| `servo` | Servo SG90 | 13 | Gõ `l`, `o` hoặc góc 0 - 180 rồi Enter; quay đủ góc, không giật khi cấp nguồn. Ghi lại góc khóa và mở thật trên hộp | B6 |
| `dht11` | DHT11 | 14 | In nhiệt độ, độ ẩm mỗi 2 s; hà hơi vào cảm biến thì độ ẩm tăng | B7 |
| `buzzer` | Còi qua S8050 | 25 | Kêu bíp ngắn mỗi 2 s | B8 |
| `lamp` | Đèn khay qua S8050 | 26 | Sáng 2 s, tắt 2 s; đo 5 V lúc đèn sáng | B8 |
| `button` | Nút báo hỏng | 4 | Mỗi lần nhấn in đúng một dòng, không in lặp do dội | B8 |

## Cách đọc kết quả HX711

- `raw`: số thô 24 bit từ HX711. `lech`: hiệu giữa số hiện tại và số lúc vừa bật máy. `nhieu`: chênh lệch lớn nhất - nhỏ nhất của 10 mẫu gần nhất; khi cân để yên mà số này lớn thì kiểm tra dây load cell, nguồn 3,3 V và nhiễu từ servo, Wi-Fi.
- Ghi vài số `raw` khi khay rỗng và khi đặt một vật đã cân, báo cho TV1 để viết bước hiệu chuẩn hai điểm (T24).
- Nếu "Toc do" ra khoảng 80 mẫu/giây thì chân RATE của module đang nối lên 3,3 V; cần 10 mẫu/giây (RATE nối GND, xem README gốc mục 7).
- Nếu báo "Khong thay HX711" thì kiểm tra dây DOUT, SCK, nguồn 3,3 V và GND.

## Firmware bản 1 (`station/`, T20)

Nạp: đứng trong `firmware/station`, chạy `pio run -t upload` rồi `pio device monitor`. Chưa chạy trên board thật, chỉ mới biên dịch thành công.

Việc firmware làm:

- **Vừa bật nguồn:** đưa servo về vị trí khóa, bật LED đỏ ngay (trước khi khởi tạo gì khác), sau khi quay xong thì tắt PWM servo.
- **Quẹt thẻ:** in `CARD <UID>` ra Serial, hiện UID trên LCD 3 s, bíp 1 tiếng; cùng UID trong 2 s thì bỏ.
- **Nút báo hỏng:** in `BUTTON fault`, LCD báo, bíp 2 tiếng; ngắt + chống dội 50 ms.
- **DHT11:** đọc mỗi 2 s, in dòng `ENV t=.. rh=..` mỗi 10 s; đọc lỗi thì báo lỗi, không dùng số cũ.
- **Hộp:** `unlock` mở (LED xanh), `lock` khóa (LED đỏ); mở quá 30 s thì tự khóa lại.
- **LCD:** thiếu LCD thì chỉ cảnh báo, các phần khác vẫn chạy.

Lệnh Serial (gõ rồi Enter): `help`, `status`, `unlock`, `lock`, `lamp on`, `lamp off`, `beep [n]`, `lcd dong1|dong2`.

Kiểm tra theo tiêu chí của T20: quẹt thẻ thấy UID; `lamp on/off`, `beep`, `unlock/lock` tác động đúng; `status` hiện nhiệt độ, độ ẩm. Hai góc servo `LOCK_ANGLE` và `OPEN_ANGLE` trong `station/src/outputs.cpp` đang là **giá trị tạm** (0 và 90), sửa sau khi TV3 thử trên hộp thật.

## Cân HX711 (bản 2, T24)

Logic lọc và báo nằm trong `common/scale_logic.h` (C++ thuần, thử được trên máy tính). Kiểm tra trên máy (không cần ESP32), đứng trong `firmware/tests`:

```powershell
g++ -std=c++17 -Wall -I../common test_scale_logic.cpp -o test_scale_logic.exe
```

```powershell
./test_scale_logic.exe
```

**Cách xử lý số cân:** HX711 10 mẫu/s, trung vị 5 mẫu thô, trung bình trượt 4 giá trị, rồi đổi ra gam bằng hiệu chuẩn hai điểm (hệ số lưu trong NVS, mất điện vẫn còn). `stable` = dao động dưới 1 g trong 10 mẫu liên tiếp (1 s). Bù trôi điểm 0: nếu số đọc gần 0 g (dưới 2 g) và ổn định liên tục 10 s thì đặt lại điểm 0.

**Khi nào báo ra Serial (sau này là MQTT, T29):**
- Khay: `TRAY m=.. stable=..` khi có vật trên 5 g và đổi từ 1 g trở lên hoặc đổi trạng thái ổn định (tối đa 2 lần/s); nhấc vật đi thì báo một lần `m=0`.
- Hộp: `BOX g=.. stable=1 lock=..` chỉ khi số đã ổn định và đổi từ 1 g trở lên (deadband), và báo lại sau mỗi lần khóa/mở.

**Hiệu chuẩn (làm cho từng cân, `tray` hoặc `box`):**
1. Cân trống: `cal zero tray` (lấy trung bình 20 mẫu, khoảng 2 s).
2. Đặt vật mẫu đã biết khối lượng (ví dụ 100 g, nên 100 - 500 g): `cal span tray 100`.
3. Kiểm tra: `watch on` rồi đặt thêm vật khác; `watch off` để tắt. `cal show` xem hệ số, `cal clear tray` xóa hiệu chuẩn.
Chưa hiệu chuẩn thì cân không báo gì. Chạy lại `cal zero` khi đã hiệu chuẩn là lấy lại điểm 0 (tare), giữ nguyên hệ số.

Lưu ý hộp: hộp luôn có đồ nên bù trôi điểm 0 hầu như không chạy; việc mượn/trả so **độ đổi** khối lượng giữa hai lần ổn định nên trôi chậm không ảnh hưởng. Các con số lọc (5, 4, 10 mẫu, 1 g, 5 g, 2 g, 10 s) là giá trị đề xuất chưa kiểm trên cân thật; T25 và T26 đo sai số, trôi, thời gian ổn định để chốt.

## Wi-Fi + MQTT (bản 3, T29)

**Chuẩn bị:** chép `station/src/secrets.h.example` thành `station/src/secrets.h`, điền mật khẩu Wi-Fi `TramDungCu` và mật khẩu MQTT của user `esp32` (file này nằm trong `.gitignore`, không đưa lên Git). Địa chỉ broker mặc định `mqtt://192.168.4.1:1883`.

**Hành vi (theo `docs/mqtt_spec.md`):**
- Bật nguồn: servo khóa và LED đỏ trước, Wi-Fi nối ở nền, cân/thẻ/nút vẫn chạy trong lúc chờ mạng.
- esp-mqtt, mọi bản tin QoS 1, keepalive 30 s, Last Will `lab/ctrl/status` = `offline` (retained). Nối xong gửi `online` (retained) và gửi lại số cân hộp để ghi đè bản retained cũ.
- `eid` dạng `E<lần khởi động>-<số thứ tự>`, số lần khởi động lưu trong NVS.
- Gửi: `kioskA/card`, `kioskA/tray`, `kioskA/button`, `cabB/slot/1/state` (retained, có `lock` và `n`), `cabB/env` mỗi 2 s.
- Nhận `kioskA/cmd` (lcd, lamp, beep) và `cabB/cmd` (unlock, lock), trả `ack` kèm `cid`. Lệnh trùng `cid` chỉ ack lại, không làm lại. Hộp mở quá 30 s thì tự khóa và gửi `ack` với `ok:false`. Chữ LCD từ backend giữ 10 s rồi về màn hình chờ.
- Lệnh Serial `net` in IP, trạng thái MQTT và số lần khởi động.

**Thử trên máy tính:** `tests/test_protocol.cpp` kiểm tra tạo payload, đọc lệnh, `eid`, loại `cid` trùng, đếm cell. Cùng với nó, `pi/backend/tests/test_firmware_payloads.py` biên dịch chính file `common/protocol.h` rồi đưa payload firmware tạo ra cho backend và lệnh backend gửi cho firmware đọc, để chắc hai bên hiểu nhau (cần g++ và đã build `station` một lần để PlatformIO tải ArduinoJson).

**Chưa thử trên phần cứng:** kết nối Wi-Fi và broker thật, ACL của Mosquitto, Last Will khi rút nguồn, nhận lệnh khi đang mất mạng. Thẻ quẹt hoặc bản tin phát sinh **trước khi Wi-Fi nối xong thì bị bỏ** (không xếp hàng). Flash đã dùng khoảng 74 % phân vùng ứng dụng mặc định; nếu làm OTA (T34) cần theo dõi con số này.

## Cập nhật qua Wi-Fi (OTA, T34)

Lần đầu vẫn nạp bằng USB. Từ đó có thể cập nhật không cần cắm cáp.

1. Sửa mã, **tăng số trong `station/src/version.h`** (ví dụ `0.3.1`), rồi build: `pio run` (đứng trong `firmware/station`). File ra: `.pio/build/station/firmware.bin` (hiện khoảng 1,0 MB; giới hạn 1.310.720 byte).
2. Chép lên Pi: `scp .pio/build/station/firmware.bin pi@192.168.4.1:/var/lib/tram/ota/esp32.bin` (thư mục `OTA_DIR`).
3. Web quản lý, tab Thiết lập, mục "Firmware ESP32": nhập số phiên bản vừa đặt, bấm Cập nhật. Quầy tạm ngừng khoảng 30 giây, LCD hiện "Dang cap nhat". Xong thì web báo "Đã cập nhật" và có cảnh báo `ota_ok` (cả `ota_failed` đều đi qua Telegram/Email).

Cách hoạt động: backend chỉ gửi lệnh khi ESP32 online, không có ai đang dùng trạm và số phiên bản khác bản đang chạy. ESP32 tải file, tính SHA-256 lúc tải, **khớp** mới ghi xong và khởi động lại; sai thì vẫn chạy bản cũ và báo `failed`. Bản mới phải nối được MQTT trong 2 phút mới được giữ; nếu không (hoặc treo rồi tự khởi động lại), bootloader quay về bản cũ và backend báo `ota_failed` kèm "rollback". File `.bin` chứa mật khẩu Wi-Fi/MQTT nên chỉ tải được bằng mã dùng một phiên mà backend cấp lúc bấm Cập nhật.

**Thử rollback (cần ESP32 thật):** đổi `MQTT_PASSWORD` trong `secrets.h` thành giá trị sai, đặt `version.h` lên số mới, build, chép, cập nhật. Kỳ vọng: ESP32 khởi động lại bản mới, không nối được MQTT, sau 2 phút tự khởi động lại về bản cũ (Serial in "quay ve ban cu"), web báo thất bại do rollback. Thử xong nhớ bỏ thay đổi trong `secrets.h`.

## Ghi kết quả

Mỗi sketch thử xong, đánh dấu vào cột "Kết quả" của mục B trong `docs/hardware_checklist.md` và gửi TV1 số liệu quan trọng: địa chỉ I2C của LCD, góc khóa và mở của servo, số `raw` của hai cân. Chưa thử trên phần cứng thật: các sketch mới được biên dịch thử, chưa chạy trên board.
