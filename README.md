# Smart Tool Station

**Trạm mượn - trả dụng cụ thông minh ứng dụng Edge AI** cho phòng thực hành điện tử.
Đồ án nhóm 5 người, môn *Kiến trúc và giao thức IoT* (lý thuyết), trường ĐH Sư phạm Kỹ thuật TP. HCM, GVHD PGS-TS Phan Văn Ca.
Repo: <https://github.com/Ferb27/smart-tool-station> (đang công khai, xem mục "Lưu ý khi đẩy lên GitHub").

> **Cập nhật lần cuối: 7/12/2026.** Thiết kế đã chốt, báo cáo tóm tắt đã gửi và thầy đã duyệt đề tài. **Phần mềm đã viết trước phần cứng:** firmware ESP32 bản 3 (cân HX711, Wi-Fi + MQTT, OTA), backend FastAPI (luật mượn/trả, đăng nhập, thông báo, sao lưu, OTA, dịch vụ AI), web nối backend thật, notebook huấn luyện và script đánh giá. Tất cả mới chạy trên máy tính (backend: 136 test đạt với broker giả lập và ESP32 giả; firmware: biên dịch được và thử logic cân, bản tin trên máy tính). **Chưa chạy trên board, camera hay ảnh thật** (backend đã chạy thử trên Pi với Mosquitto thật ngày 9/12, chưa có user/ACL), chưa có dữ liệu ảnh nên **chưa có mô hình AI**, chưa lắp mạch hàn. Mọi con số hiệu năng, độ trễ, công suất và giá trong tài liệu là **mục tiêu hoặc ước tính, chưa đo**.

Mục lục: [1. Làm đến đâu](#1-làm-đến-đâu-và-việc-kế-tiếp) · [2. Hệ thống làm gì](#2-hệ-thống-làm-gì) · [3. Thiết kế hiện tại](#3-thiết-kế-hiện-tại-chuẩn) · [4. Linh kiện và chi phí](#4-linh-kiện-và-chi-phí) · [5. Phân công](#5-phân-công-và-kế-hoạch-6-tuần) · [6. Quyết định và lý do](#6-các-quyết-định-chính-và-lý-do) · [7. Chưa kiểm chứng](#7-chưa-kiểm-chứng-và-rủi-ro) · [8. Cấu trúc thư mục](#8-cấu-trúc-thư-mục-và-tài-liệu) · [9. Sinh lại tài liệu](#9-sinh-lại-tài-liệu) · [10. Quy ước làm việc](#10-quy-ước-làm-việc-và-lưu-ý)

## 1. Làm đến đâu và việc kế tiếp

- [x] Báo cáo tóm tắt đã gửi, thầy đã duyệt đề tài
- [x] Thiết kế chốt (quầy trả + 1 hộp chứa đồ, 1 ESP32, camera điện thoại, 2 load cell, nguồn USB-C), xem mục 3
- [x] Danh sách linh kiện đã đối chiếu giá 4 shop, **link sản phẩm và giá rẻ nhất kiểm lại ngày 7/12/2026, cần mua thêm 340.229 đồng**, chọn tấm đồng đục lỗ 1 mặt ([Excel](docs/DanhSachLinhKien.xlsx) hoặc [Google Sheet](https://docs.google.com/spreadsheets/d/1jxe7KYoajD4tbULfkbwj0lyRBEHPHdZ-VVd3OV9FmpE/edit), cùng nội dung), phân công 49 việc ([Excel](docs/PhanCongNhiemVu.xlsx) hoặc [Google Sheet](https://docs.google.com/spreadsheets/d/1H0jkMN80PzStsE3qExCUpDWDRg_--ve17otElM6tJnI/edit))
- [x] Đặc tả MQTT cho 1 ESP32 đã chốt (T01, [docs/mqtt_spec.md](docs/mqtt_spec.md))
- [x] Thẻ sinh viên là 13,56 MHz (T06, Duy ghi "Xong" trên Sheet phân công), RC522 dùng được
- [x] Sơ đồ nguyên lý KiCad T07 của Duy đã sửa theo yêu cầu (6/12), Duy báo ERC không lỗi; **chưa có file hoặc ảnh báo cáo ERC** trong repo
- [x] Hình bố trí linh kiện trên tấm đồng đục lỗ 9 × 15 cm, tỉ lệ 1:1 ([docs/BoTriTamDong.pdf](docs/BoTriTamDong.pdf), 8 trang: mặt trên, mặt dưới đi dây, 4 trang phóng to, bảng lỗ, danh sách dây); **dựa trên kích thước điển hình, TV2 và TV3 phải đo lại ESP32, HX711, BSS138 và đếm lỗ tấm thật trước khi hàn** (các giả định ghi ở trang 7)
- [x] Hướng dẫn hàn từng bước ([docs/HuongDanHanTamDong.pdf](docs/HuongDanHanTamDong.pdf), 10 trang): hàn linh kiện từ thấp lên cao theo 6 bước, rồi đi dây theo 7 nhóm, mỗi nhóm có danh sách dây theo thứ tự, điểm đo bằng VOM và sketch kiểm tra trong `firmware/test_modules`
- [x] Tính toán chọn điện trở, tụ, diode, transistor, polyfuse có công thức và nguồn ([docs/TinhToanLinhKienNho.xlsx](docs/TinhToanLinhKienNho.xlsx)); số "giả định" trong đó phải đo lại trên mạch thật
- [x] **Phần mềm, mới thử trên máy tính** (chưa phần cứng thật): sketch kiểm tra từng module (T12), firmware bản 3 gồm cân, Wi-Fi + MQTT và OTA (T20, T24, T29, T34, [firmware/README.md](firmware/README.md)); backend gồm luật mượn, luồng trả, đăng nhập, thông báo, sao lưu, dịch vụ AI (T19, T27, T28, T30, T31, T33, [pi/backend/README.md](pi/backend/README.md)); web nối backend (`web-ui/`); kế hoạch kiểm thử lỗi ([docs/KiemThuLoi.md](docs/KiemThuLoi.md), T43)
- [x] Notebook huấn luyện và script đánh giá model (`pi/ai/train_colab.ipynb`, `evaluate.py`), **chưa chạy lần nào** vì chưa có ảnh
- [x] **Pi 4 đã cài (9/12/2026):** Raspberry Pi OS Lite 64-bit (Debian 13 Trixie, Python 3.13), SSH bằng khóa, Mosquitto chạy, venv `~/tram-venv` có backend + `ai-edge-litert`; backend chạy trên Pi với Mosquitto thật và ESP32 giả: 133 test đạt, API và loại trùng `eid` đúng. Script [pi/backend/config/cai_dat_pi.sh](pi/backend/config/cai_dat_pi.sh) đã chạy thật trên Pi (5 kiểm tra đạt): Mosquitto có user `esp32`/`backend` + ACL, tắt truy cập ẩn danh, backend chạy bằng systemd (`tram-backend`) và tự khởi động; ESP32 giả qua ACL thật vẫn quẹt thẻ, nhận lệnh đúng. Mật khẩu quản lý đã đặt (`MANAGER_PASSWORD_HASH`, đăng nhập sai trả 401). **Chưa có:** hotspot `TramDungCu` (Pi đang chỉ có Wi-Fi nhà, bật AP sẽ mất SSH nếu không cắm dây mạng), ufw, camera điện thoại, model AI
- [x] Sơ đồ tư duy toàn dự án: [docs/SoDoDuAn.html](docs/SoDoDuAn.html) (mở bằng trình duyệt, nguồn `docs/SoDoDuAn.md`)
- [ ] Tuần 1: đặt mua linh kiện (danh sách và link đã sẵn, chưa biết đã đặt chưa), cài Pi và Wi-Fi riêng, thiết kế cơ khí, thử camera điện thoại; đã xong thẻ sinh viên (T06) và KiCad (T07)
- [ ] Tuần 2: hàn mạch trên tấm đồng đục lỗ, gia công quầy và hộp, nạp và thử firmware trên board thật
- [ ] Tuần 3: thu ảnh và gán nhãn, huấn luyện chọn model (T21 - T23), hiệu chuẩn cân (T25, T26)
- [ ] Tuần 4: thử backend với Mosquitto và Pi thật, ghép đầu - cuối trên phần cứng (T35)
- [ ] Tuần 5: kiểm thử và đo đạc (cân, AI, độ trễ, công suất, điện)
- [ ] Tuần 6: báo cáo cuối, slide, video demo

**Việc kế tiếp:** phần cứng và dữ liệu là chỗ nghẽn. TV5 đặt mua linh kiện theo link trong Sheet và cài Pi 4 + Wi-Fi riêng; **trước khi hàn, thử jack USB-C với củ sạc bằng VOM (cần ra khoảng 5 V; không ra thì hàn 2 điện trở 5,1 kΩ vào CC, hoặc dùng cáp USB-A cắt dây làm dự phòng)**; TV2 nộp file báo cáo ERC rồi hàn mạch khi có linh kiện; TV3 bố trí linh kiện trên tấm đồng đục lỗ và dựng hộp; TV4 dựng quầy, thử camera điện thoại và **chụp ảnh huấn luyện** (theo [docs/HuongDanChupAnh.md](docs/HuongDanChupAnh.md)); TV1 nạp thử sketch và firmware khi có mạch, huấn luyện khi có ảnh. Trạng thái từng việc ghi ở `docs/PhanCongNhiemVu.xlsx` (cột "Trạng thái"); không rõ đã mua hàng chưa nên các mục phần cứng vẫn để chưa xong. Các mã T01 - T34 đánh dấu xong ở trên chỉ là phần mã nguồn, **tiêu chí "xong" của từng việc (đo trên phần cứng) chưa đạt**.

## 2. Hệ thống làm gì

Sinh viên quẹt thẻ RFID rồi chọn vật phẩm trên web:

- **Dụng cụ cầm tay không dùng điện** (4 loại: kìm cắt 112 g, kìm bấm cos (chưa cân), bộ tua vít 236 g, nhíp 18,5 g), đặt trong **một hộp chứa đồ có khóa**.
- **Pin 18650 có mạch bảo vệ** (khoảng 46 g/cell), cho mượn theo số lượng, tối đa 4 cell mỗi người, đặt trong ngăn pin riêng của hộp (có vách ngăn nhựa tách khỏi dụng cụ kim loại). Kho hiện có 6 cell.

Khi trả, vật phẩm đặt lên khay ở quầy (có load cell, đèn, camera phía trên). Hệ thống kiểm tra hai điều kiện rồi mới mở hộp:

1. **Đúng loại:** camera + mô hình TFLite INT8 (7 lớp) chạy trên Raspberry Pi 4, ảnh không rời mạng nội bộ.
2. **Đủ số lượng, đủ phụ kiện:** load cell cân khối lượng. Với pin, số cell n = làm tròn(|Δm| / m_unit), m_unit ≈ 46 g, dung sai 2 g + 1,5 g × n.

Khi mở hộp, hệ thống so độ đổi khối lượng của hộp với món đã chọn trên web (một dụng cụ hoặc n cell pin), vì hộp chỉ có một load cell. Dụng cụ có vấn đề thì người trả bấm nút báo hỏng: món bị khóa chờ quản lý kiểm tra và Telegram báo ngay.

![Kiến trúc hệ thống](docs/images/kientruc2.png)

## 3. Thiết kế hiện tại (chuẩn)

Khi tài liệu khác trong repo nói khác phần này thì lấy phần này, [báo cáo tóm tắt](docs/BaoCaoRutGon.pdf) (chỉ khác ở DHT11) và danh sách linh kiện làm chuẩn.

### 3.1 Cấu hình phần cứng

- **Một ESP32 DevKit (ESP32-WROOM-32, 38 chân)** điều khiển cả quầy trả và hộp chứa đồ, đặt sát nhau (dây tới hộp chỉ gồm tín hiệu số của HX711, servo, LED, DHT11). Mạch **hàn trên tấm đồng đục lỗ (perfboard)**, không dùng breadboard: ESP32 cắm vào hai hàng header cái hàn trên tấm; RC522, LCD, 2 HX711 nối bằng header hoặc dây; servo, DHT11, LED hộp nối ra hộp bằng dây. Nguyên lý do TV2 (Duy) vẽ trên KiCad, xem `Duy_tra_ket_qua/`. Nếu hai thiết bị đặt xa nhau thì tách thành hai ESP32 (đang có sẵn board thứ hai).
- **Quầy trả:** RC522 (RFID 13,56 MHz, SPI), LCD 1602 + PCF8574 (I2C, qua mạch đổi mức BSS138 vì LCD cần 5 V), load cell 1 kg + HX711 dưới khay, còi active và đèn khay (6 LED trắng, mỗi LED 100 Ω, khoảng 120 mA) qua transistor S8050, nút báo hỏng. Camera là điện thoại dư (mục 3.4).
- **Hộp chứa đồ:** load cell 1 kg + HX711 dưới tấm đỡ, 1 servo SG90 khóa nắp (một nắp bản lề, chốt servo), LED đỏ (khóa) và xanh (mở) qua 330 Ω, DHT11 (nhiệt độ, độ ẩm). Tổng khối lượng trong hộp kể cả tấm đỡ phải dưới khoảng 0,9 kg để không vượt tải 1 kg (4 dụng cụ khoảng 512 g, 6 cell khoảng 276 g, nên tấm đỡ cần nhẹ).
- **Raspberry Pi 4 (4 GB):** gateway và Edge AI: Mosquitto, FastAPI + SQLite, dịch vụ AI, phát Wi-Fi riêng.

### 3.2 Bảng chân ESP32 (đề xuất, chưa thử trên phần cứng thật)

| Nhóm | Linh kiện | Chân ESP32 | Giao tiếp |
|---|---|---|---|
| Quầy | MFRC522 | SCK 18, MISO 19, MOSI 23, SS 5, RST 27 | SPI, 3,3 V |
| Quầy | LCD 1602 + PCF8574 (qua BSS138) | SDA 21, SCL 22 | I2C, địa chỉ 0x27 hoặc 0x3F (kiểm tra) |
| Quầy | HX711 khay | DOUT 34, SCK 32 | 2 dây, cấp 3,3 V |
| Quầy | Còi, đèn khay | GPIO 25, 26 | S8050, điện trở nền 1 kΩ |
| Quầy | Nút báo hỏng | GPIO 4 | kéo lên nội, ngắt, chống dội 50 ms |
| Hộp | HX711 hộp | DOUT 35, SCK 33 | 2 dây, cấp 3,3 V |
| Hộp | Servo SG90 | GPIO 13 | PWM 50 Hz (LEDC) |
| Hộp | LED đỏ, LED xanh | GPIO 16, 17 | 330 Ω |
| Hộp | DHT11 | GPIO 14 | 1-wire, module 3 chân có sẵn điện trở kéo lên |

Không dùng GPIO 6 - 11 (flash); GPIO 5 chỉ làm SS của RC522 (strapping); DOUT của HX711 dùng chân chỉ vào (34, 35). Cần board WROOM-32, không dùng WROVER (GPIO 16, 17 bị PSRAM chiếm). GPIO 14 phát xung PWM ngắn lúc khởi động, thường vô hại với DHT11. Bảng chân trùng với `Duy_tra_ket_qua/TramDungCu_T07_GPIO_Map.csv` (sơ đồ nguyên lý KiCad). Với DevKit 38 chân (2 hàng × 19), GPIO6 - 11 in trên board là CLK, SD0 - SD3, CMD, không hàn dây vào; GPIO0, 2, 12, 15 (strapping) cũng không dùng. Header cái phải đủ hai hàng 19 chân.

![Sơ đồ khối phần cứng](docs/images/khoi_phancung.png)

### 3.3 Nguồn

- **Pi 4:** nguồn USB-C 5,1 V - 3 A riêng (đã có). Mass của Pi tách riêng, hai bên chỉ nói chuyện qua Wi-Fi.
- **ESP32, servo, tấm hàn:** 5 V lấy từ **cổng USB-C của củ sạc 65 W** qua **jack USB-C có dây** (đỏ +5 V, đen GND), vào domino rồi chia ba nhánh: (1) **servo, nguồn riêng**, tụ 1000 µF sát chân nguồn servo; (2) thanh nguồn 5 V trên tấm hàn (LCD, đèn khay, còi); (3) VIN của ESP32 qua diode 1N5819. Đầu vào 5 V có polyfuse 2 A. **GND servo nối chung GND ESP32** (bắt buộc, nếu quên servo giật hoặc không chạy); servo chỉ nhận tín hiệu từ ESP32.
- **3,3 V** cho RC522, 2 HX711, DHT11 lấy từ chân 3V3 của ESP32.
- **Củ sạc PD** chỉ ra 5 V khi thấy điện trở 5,1 kΩ ở chân CC của thiết bị: jack USB-C có thể đã có sẵn, nếu cắm vào không ra 5 V thì hàn 2 điện trở 5,1 kΩ từ CC1 và CC2 xuống GND. **Không dùng mạch PD trigger.** Đo 5 V đúng cực bằng VOM trước khi nối. Loại jack "Type-C 2P" không có chân CC nên không dùng được.
- Điện thoại camera sạc riêng bằng cổng USB-C còn trống của củ sạc.

**Ngân sách dòng điện** (nhánh 5 V từ củ sạc, ước tính từ datasheet, chưa đo; bảng đầy đủ có công thức và nguồn số liệu ở [docs/NganSachDongDien.xlsx](docs/NganSachDongDien.xlsx), sinh bằng `tools/ngan_sach_dong_dien.py`):

| Nhánh | Chờ (mA) | Làm việc (mA) | Đỉnh (mA) | Gồm |
|---|---|---|---|---|
| VIN ESP32 (cả tải 3,3 V) | 128 | 186 | 334 | ESP32, RC522, 2 HX711 + load cell, DHT11, LED, dòng nền S8050 |
| Thanh nguồn 5 V | 30 | 180 | 200 | LCD (đèn nền), đèn khay 6 LED, còi |
| Servo | 10 | 250 | 650 | SG90: chờ, quay, kẹt |
| **Tổng** | **168** | **616** | **1184** | 0,84 W, 3,08 W, 5,92 W ở 5 V |

- Polyfuse 2 A (giảm còn khoảng 1,6 A khi nóng) còn dự trữ 1,35 lần ở dòng đỉnh; cổng USB-C 5 V / 3 A dự trữ 2,5 lần.
- Điện áp VIN của ESP32 ở dòng đỉnh khoảng 4,53 V (sau polyfuse và 1N5819), chỉ hơn mức tối thiểu cho bộ điều áp 3,3 V (khoảng 4,4 V) 0,13 V. Servo kẹt có thể làm ESP32 sụt nguồn nên cần tụ 1000 µF, dây nguồn ≥ 0,5 mm² ngắn, và ngắt PWM servo sau khi quay xong.
- Công suất toàn hệ thống (cộng Pi 4, không tính điện thoại camera): chờ khoảng 4,8 W, đang xử lý ảnh khoảng 8,8 W, mở khóa khoảng 7,1 W. Mục tiêu dưới 10 W còn dự trữ khoảng 1,2 W ở kịch bản xấu nhất thực tế; con số "khoảng 6 W" trong báo cáo đã duyệt thấp hơn các giá trị này.
- Điện trở nền transistor đèn khay: bản đầu là 220 Ω (11,8 mA, vượt mức thiết kế 10 mA của GPIO), đã đổi 470 Ω trong sơ đồ KiCad (5,5 mA, S8050 vẫn bão hòa sâu ở 126 mA). Tính toán chọn điện trở, tụ, diode, transistor và công thức nằm ở [docs/TinhToanLinhKienNho.xlsx](docs/TinhToanLinhKienNho.xlsx) (sinh bằng `tools/tinh_toan_linh_kien.py`).

### 3.4 Camera: điện thoại dư làm camera IP (thầy cho phép dùng cho bản demo)

- Điện thoại cố định phía trên khay trả, bắt Wi-Fi `TramDungCu` (IP cố định **192.168.4.12**), chạy ứng dụng IP camera cục bộ (ví dụ IP Webcam trên Android, cổng 8080). Pi 4 lấy từng khung hình JPEG qua HTTP khi cần chụp. Tắt khóa màn hình và tiết kiệm pin, giữ ứng dụng ở nền trước, cắm sạc.
- Lý do: camera Pi OV5647 mua được là hàng nghi giả; điện thoại có tự lấy nét và ảnh rõ hơn camera Pi lấy nét cố định ở khoảng cách khay, không chiếm cổng CSI. Bản hoàn chỉnh có thể thay bằng Pi Camera qua MIPI CSI-2.
- **Ảnh huấn luyện phải chụp bằng đúng điện thoại, độ cao và góc dùng khi demo.** Ảnh không đi ra ngoài mạng nội bộ miễn là dùng ứng dụng chạy cục bộ, không dùng app đẩy lên cloud.
- Trigger chụp: load cell khay đo được hơn 5 g và ổn định (dao động dưới 1 g trong 1 s) thì Pi bật đèn khay, lấy ảnh và suy luận.

### 3.5 Mạng và triển khai

- Pi 4 tự phát Wi-Fi **`TramDungCu`** (2,4 GHz, WPA2-PSK, kênh 6, `hostapd` + `dnsmasq`), `192.168.4.0/24`, Pi `192.168.4.1`; ESP32 `192.168.4.11`, điện thoại camera `192.168.4.12` (giữ IP theo MAC); DHCP `.13 - .50` cho điện thoại sinh viên và laptop. Tên `tram.local` do dnsmasq trả về. Không phụ thuộc Wi-Fi của trường.
- Internet (Telegram, Email, NTP) lấy qua **điện thoại chia sẻ mạng bằng USB (`usb0`)**, không bật NAT, nên điện thoại sinh viên nối vào Wi-Fi của Pi sẽ không có Internet (Android có thể tự chuyển về 4G, chưa kiểm chứng). Giờ hệ thống: chrony + fake-hwclock, múi giờ Asia/Ho_Chi_Minh.
- Web do **FastAPI (uvicorn, systemd `Restart=always`)** phục vụ ở cổng 8000: `http://tram.local:8000` hoặc `http://192.168.4.1:8000`, kèm mã QR dán trên hộp; chỉ dùng HTTP trong mạng kín. Cổng mở trên `wlan0` (ufw): 22, 53, 67, 1883, 8000. SSH chỉ khóa công khai. Bí mật (mật khẩu MQTT, token Telegram) đặt trong `/etc/tram/env` quyền 600, **không đưa lên Git**.
- Dữ liệu: **SQLite (chế độ WAL, synchronous=FULL)** tại `/var/lib/tram/tram.db`; ảnh vùng khay giữ 30 ngày; sao lưu 02:00 hằng ngày ra USB flash giữ 7 bản (`sqlite3 .backup`); nút "Tắt hệ thống an toàn" trên web.
- Cấu hình mẫu cho Pi (hostapd, dnsmasq, Mosquitto, systemd, sao lưu) trong [pi/backend/config/](pi/backend/config/README.md). Phần Mosquitto (user, ACL) và systemd đã chạy thật trên Pi qua `cai_dat_pi.sh`; hostapd, dnsmasq, ufw vẫn là bản mẫu chưa chạy thử. `dnsmasq.conf.example` đã đặt ESP32 `.11` và điện thoại camera `.12`.

![Sơ đồ mạng](docs/images/so_do_mang.png)

### 3.6 MQTT 3.1.1 (đặc tả đầy đủ: [docs/mqtt_spec.md](docs/mqtt_spec.md))

- Broker Mosquitto trên Pi `192.168.4.1:1883`, user/password + ACL, không TLS trong mạng kín. Mọi bản tin **QoS 1**; loại trùng bằng `eid` (sự kiện từ ESP32, ví dụ `A-1024`) và `cid` (lệnh từ backend, ESP32 trả `ack` kèm `cid`). Keepalive 30 s, broker phát hiện mất kết nối sau tối đa 45 s.
- **Một ESP32 là một client MQTT** nhưng phát hai nhóm topic theo chức năng: quầy `lab/kioskA/card|tray|button|cmd`, hộp `lab/cabB/cmd|ack|slot/1/state|env`. Hộp chỉ dùng **slot 1**; `slot/1/state` là retained và có trường `n` (số cell pin ước lượng). **Last Will ở `lab/ctrl/status`** (retained `online`/`offline`) thay cho `lab/{node}/status` trong spec cũ.
- Sau mỗi lần kết nối, ESP32 đưa servo về vị trí khóa **trước khi vào Wi-Fi**, rồi publish lại trạng thái thật của hộp để ghi đè bản tin retained cũ. Lệnh mở hộp không hoàn tất trong 30 s thì hủy và khóa lại.
- 4 mục từng để mở đã chốt (T01, 5/12/2026): nội dung LCD chỉ ASCII 16 ký tự; `action` chỉ `unlock`/`lock`; có `lab/kioskA/ack` riêng; ngưỡng `stable` là dao động dưới 1 g trong 1 s. Spec đã viết lại cho 1 ESP32 (user MQTT `esp32`, `eid` dạng `E<lần khởi động>-<số thứ tự>`, OTA ở `lab/ctrl/ota`).
- OTA (T34): Pi phục vụ file `.bin` qua HTTP (mã dùng một phiên), ESP32 kiểm tra SHA-256, rollback nếu bản mới không nối được MQTT; chỉ cập nhật khi không có phiên đang mở. Cách dùng: `firmware/README.md` mục OTA.

### 3.7 AI nhận diện (mặc định MobileNetV2 1.0 @ 224 INT8, chốt bằng số đo)

- Bài toán **phân loại ảnh 7 lớp**: kìm cắt, kìm bấm cos, bộ tua vít, mỏ lết, nhíp, pin 18650, khay trống / vật lạ (lớp cuối để chặn việc gán nhầm điện thoại, ví thành dụng cụ). Mỗi lần trả chỉ đặt một loại vật phẩm. TFLite INT8 trên Pi 4 (`ai-edge-litert`; Pi chạy Debian 13 Trixie, Python 3.13 nên không có `tflite-runtime`; `ai.py` nạp `ai_edge_litert`, rồi `tflite_runtime`, rồi `tensorflow`). Chỉ nhận kết quả khi độ tin cậy ≥ 0,8 **và** khối lượng khớp dung sai.
- **Model mặc định MobileNetV2 hệ số 1,0, ảnh 224 × 224, INT8; chọn cuối cùng bằng số đo (T23):** đạt ≥ 90 % và suy luận ≤ 0,5 s trên Pi thì dừng ở đây; chỉ khi không đạt mới thử EfficientNet-Lite0 hoặc ảnh 320 × 320 (hai con số này là mục tiêu, chưa đo, vì chưa có ảnh để huấn luyện). Mã đã đồng bộ ngày 7/12/2026: `ai.py` (`IMAGE_SIZE = 224`), `make_notebook.py` và `train_colab.ipynb` (`SIZE = 224`, chỉ MobileNetV2 1,0), `pi/ai/README.md`. MobileNetV2 là mạng phân loại nhẹ (tích chập tách theo chiều sâu, khối inverted residual), dùng transfer learning từ ImageNet: thay lớp cuối bằng 6 đầu ra, huấn luyện lớp cuối rồi tinh chỉnh vài lớp gần cuối, lượng tử hóa INT8.
- **Không dùng YOLO:** YOLO là mạng phát hiện đối tượng (nhiều khung bao + nhãn), cần vẽ khung từng vật trong từng ảnh và nặng hơn trên Pi 4; chỉ đáng dùng nếu cho phép trả nhiều món một lần. Với phân loại, **gán nhãn chỉ là xếp ảnh vào thư mục theo lớp** và loại ảnh xấu, không vẽ khung.
- Dữ liệu: ít nhất 150 ảnh mỗi lớp × 7 lớp (pin xếp nhiều kiểu 1 - 4 cell; lớp vật lạ gồm khay trống, điện thoại, ví, chìa khóa), đổi vị trí, góc và ánh sáng phòng. Chia train/val/test 70/15/15 **theo phiên chụp** để ảnh cùng cảnh không rơi vào hai tập. Tập kiểm thử riêng chụp sau (30 ảnh mỗi lớp, điều kiện khác). Ảnh để ngoài repo (`pi/ai/dataset/` đã nằm trong `.gitignore`).

### 3.8 Thông số mục tiêu và luật nghiệp vụ

| Thông số | Mục tiêu |
|---|---|
| Cân: dải đo / sai số | 0 - 1000 g / ≤ ±2 g, độ phân giải hiển thị 0,1 g (HX711 10 mẫu/s, hiệu chuẩn hai điểm, lọc trung vị + trung bình trượt) |
| Thời gian ổn định số cân | ≤ 1 s (dao động < 1 g) |
| Dung sai khối lượng khi trả | ± min(10 g; ½ phụ kiện nhẹ nhất), lưu trong CSDL |
| Đếm pin 18650 | đúng 100 % với 1 - 4 cell; n = round(\|Δm\| / m_unit); chấp nhận khi \|Δm − n·m_unit\| ≤ 2 g + 1,5 g × n |
| Nhận diện | ≥ 90 % / suy luận ≤ 0,5 s (mặc định ảnh 224 × 224, Pi 4) |
| Độ trễ đặt đồ lên khay đến mở hộp | ≤ 3 s (ước tính 1,9 - 2,2 s, chưa đo) |
| Phát hiện ESP32 mất kết nối | ≤ 60 s (keepalive 30 s, Last Will) |
| Nhiệt độ / độ ẩm | báo cáo đã duyệt ghi ±0,5 °C / ±5 %RH (DHT22); **DHT11 thực tế khoảng ±2 °C / ±5 %RH**, đánh giá theo DHT11; cảnh báo khi độ ẩm > 70 % |
| Công suất | dưới 10 W (ước tính 4,8 - 8,8 W tùy kịch bản, chưa đo; xem mục 3.3) |

Luật: tối đa 4 cell pin mỗi người; còn ≤ 2 cell thì cảnh báo sắp hết; trả thiếu pin thì ghi nợ và báo quản lý; trả pin phải đặt riêng, không lẫn dụng cụ; nhắc quá hạn (quét 5 phút, tối đa 1 lần/ngày) qua Telegram/Email; đăng nhập sinh viên bằng MSSV + PIN 6 số (băm pbkdf2), quản lý bằng mật khẩu, cookie phiên 8 giờ; đăng ký thẻ mới qua quầy (chế độ enroll, chặn UID trùng).

### 3.9 Giao diện web

Hai giao diện: **trang sinh viên** (điện thoại: thông tin, đang mượn và hạn trả, trạng thái dụng cụ, số pin, lịch sử, báo hỏng) và **trang quản lý** (dashboard 5 tab: tổng quan, cảm biến, giao dịch, kho, thiết lập). Đã viết ở `web-ui/` và **nối với backend thật** (đăng nhập hai vai trò, mượn/trả, đăng ký thẻ, cập nhật tức thời qua WebSocket; thử trên trình duyệt máy tính với backend + ESP32 giả, chưa thử trên điện thoại hay Pi). Ảnh dưới là khung dây thiết kế ban đầu (còn cảnh tủ 2 ngăn), bố cục thực tế có thể khác:

![Bố cục giao diện web](docs/images/wf_giaodien.png)

## 4. Linh kiện và chi phí

Nguồn chuẩn: [docs/DanhSachLinhKien.xlsx](docs/DanhSachLinhKien.xlsx) (sinh từ `tools/parts.json`), có bản [Google Sheet](https://docs.google.com/spreadsheets/d/1jxe7KYoajD4tbULfkbwj0lyRBEHPHdZ-VVd3OV9FmpE/edit) cùng nội dung (cột "Link" và "Giá ở shop khác" ghi cách mua). Hai bản được sửa riêng; khi đổi linh kiện thì sửa `tools/parts.json`, sinh lại Excel rồi cập nhật Sheet. Giá đối chiếu ngày 29/11/2026 và cập nhật lại ngày 7/12/2026 (link sản phẩm và giá rẻ nhất) trên Thế Giới IC, IC Dày Rồi, Điện Tử Tuyết Nga, Nshop; giá và tồn kho đổi liên tục, kiểm tra lại khi đặt. Tổng toàn bộ khoảng 3,2 triệu đồng, **cần mua thêm 340.229 đồng** (đã tính tấm đồng đục lỗ và header, giá hai món này ước tính, chưa đối chiếu shop; đã trừ mỏ hàn, thiếc hàn, ống co nhiệt, dây bus, 2 hộp đế pin vì đã có hoặc mượn được).

**Đã có sẵn:** Pi 4 + microSD + nguồn USB-C + tản nhiệt, 2 ESP32 DevKit (dùng 1, 1 dự phòng) + 2 cáp micro USB, LCD 1602 + I2C, LED (6 trắng, đỏ, xanh), 6 pin 18650 có mạch bảo vệ, USB flash, củ sạc 65 W (1 USB-A, 2 USB-C), điện thoại dư + cáp USB-C, 3 nút nhấn, DHT11 (module 3 chân), và (cập nhật 7/12) mỏ hàn, thiếc hàn, ống co nhiệt + dây rút, dây bus đực-cái, 2 hộp đế pin 18650 3 cell. 2 breadboard có sẵn nhưng không dùng cho mạch chính (chỉ để thử nhanh từng module nếu cần).

**Cần mua (đơn giá, shop đề xuất):** RC522 + thẻ 28.728 (Thế Giới IC); mạch đổi mức BSS138 5.745; 2 bộ load cell 1 kg + HX711 39.000/bộ (Tuyết Nga: load cell 26.000, HX711 13.000); còi active 4.560 (Thế Giới IC); S8050D gói 10 con 3.000 (IC Dày Rồi); servo SG90 27.000 (Tuyết Nga); 2 tấm đồng đục lỗ 9 × 15 cm loại 1 mặt đồng 7.000/tấm (Tuyết Nga) và header cái 2,54 mm 3 thanh 2.000/thanh (IC Dày Rồi), 1 thanh header đực 1.596 (Thế Giới IC, cho giắc servo); jack USB-C có dây 7.000; tụ 1000 µF × 2, tụ gốm 100 nF 2 gói (20 con), tụ 10 µF × 5 (Tuyết Nga 500 đ/con), điện trở (gói 100, 330, 470 Ω, 1 kΩ, 5,1 kΩ; 5,1 kΩ cần 2 con), polyfuse 2 A (loại xuyên lỗ), 1N5819, domino × 4, dây điện, dây nguồn; giá đỡ điện thoại 30.000 (tự làm hoặc mua); Formex, xốp EVA, bản lề, ốc vít. Dây điện, domino, Formex... chưa đối chiếu 4 shop (mua tiệm). Đã có hoặc mượn được (nên không tính tiền): mỏ hàn, thiếc hàn, ống co nhiệt, dây bus, 2 hộp đế pin 18650.

## 5. Phân công và kế hoạch 6 tuần

Nhóm 5 người, gọi theo thành viên 1 - 5 (tên và MSSV có trên bìa, xem mục 10). Chi tiết 49 việc (mã T01 - T49, tuần, phụ thuộc, tiêu chí xong, cột trạng thái chọn từ danh sách) ở [docs/PhanCongNhiemVu.xlsx](docs/PhanCongNhiemVu.xlsx) và bản [Google Sheet](https://docs.google.com/spreadsheets/d/1H0jkMN80PzStsE3qExCUpDWDRg_--ve17otElM6tJnI/edit) để cả nhóm cùng cập nhật trạng thái (điền tên vào tab "Thành viên"). **Sheet là nơi theo dõi tiến độ chính**; Excel trong repo chỉ là bản gốc để sinh lại, đừng chạy `tasks.py` khi Sheet đã có trạng thái vì sẽ ghi đè cột trạng thái trong Excel.

| Thành viên | Mảng |
|---|---|
| TV1 (nhóm trưởng, 18 việc) | **Viết toàn bộ code** (firmware ESP32, backend, web, dịch vụ AI; Claude hỗ trợ), **huấn luyện AI**, đặc tả MQTT, tích hợp, kiểm thử lỗi |
| TV2 (7 việc) | Quầy trả: kiểm tra thẻ, KiCad toàn hệ, hàn mạch quầy và mạch chính trên tấm đồng đục lỗ + hàn dây load cell, nguồn chung, hiệu chuẩn và đo cân khay |
| TV3 (7 việc) | Hộp chứa đồ: sơ đồ nối dây, dựng phần hộp, cơ khí hộp, hiệu chuẩn cân hộp, đếm pin, đo điện |
| TV4 (7 việc) | Quầy trả và dữ liệu ảnh: cơ khí quầy, giá đỡ điện thoại, vật phẩm, cài IP camera, **thu thập ảnh huấn luyện**, tập kiểm thử |
| TV5 (10 việc) | Pi 4 và mạng, mua hàng và kiểm hàng, **gán nhãn ảnh cho TV1**, Telegram/email, thử web trên điện thoại, đo độ trễ và công suất, tổng hợp báo cáo, slide |

Rủi ro phân công: TV1 gánh nhiều việc (tuần 4 có 7 việc); nếu trễ thì bỏ OTA hoặc nhờ TV5 chạy phần sao lưu. Firmware cân chỉ chạy được khi quầy và hộp lắp xong nên cần đặt hàng ngay tuần 1.

## 6. Các quyết định chính và lý do

Thứ tự thay đổi thiết kế (từ cũ đến mới):

1. **Bỏ** cảm biến nhiệt cho dụng cụ, cảm biến khói và HC-SR04; chỉ cho mượn dụng cụ nguội và pin 18650 (không cho mượn mỏ hàn, đồng hồ VOM: mỏ hàn còn nóng khoảng 300 °C, VOM không kiểm tra được bằng ảnh và cân).
2. **2 ngăn dụng cụ + hộc pin, 4 load cell, 3 servo → một hộp chứa đồ, 2 load cell, 1 servo.** Hộp thứ hai chỉ lặp lại chức năng; 2 load cell (khay + hộp) giữ được luồng "AI + cân" ở khay. Đổi lại hộp mở là chạm được mọi món, chỉ phát hiện món lấy nhầm bằng độ đổi khối lượng.
3. **Pi Camera OV5647 → điện thoại dư làm camera IP** (hàng 89k nghi giả, thầy cho phép cho demo).
4. **Hai ESP32 (Node A và B) → một ESP32.** Tổng 18 chân dùng, còn trống nhiều GPIO; hai thiết bị đặt sát nhau trong demo. Last Will đổi thành `lab/ctrl/status`.
5. **PCB đục lỗ hàn tay → đế vít + breadboard** (ít hàn), sau đó bị thay bởi mục 10. Vẫn vẽ sơ đồ nguyên lý trên KiCad vì thầy yêu cầu quy trình thiết kế đầy đủ.
6. **IRLZ44N → S8050** cho đèn khay và còi (không shop nào trong 4 shop có IRLZ44N; S8050 chịu 1,5 A, đủ cho khoảng 120 mA).
7. **Jack DC + củ sạc điện thoại 5 V → jack USB-C có dây từ củ sạc 65 W** (củ có sẵn, cổng USB-A bị chia công suất khi dùng nhiều cổng, cổng USB-C cần điện trở CC).
8. **DHT22 → DHT11** (đã có sẵn, ba chân, đầu cắm header); chấp nhận sai số lớn hơn và đánh giá theo DHT11.
9. Truyền thông chọn **Wi-Fi + MQTT** thay vì LoRa, Zigbee, BLE hay có dây: không thêm phần cứng, tầm vài mét, MQTT có QoS, retained, Last Will. Zigbee và LoRa cần thêm module vì ESP32-WROOM-32 và Pi 4 không có sóng 802.15.4 hay LoRa.
10. **Breadboard + đế vít → hàn trên tấm đồng đục lỗ** (5/12/2026). Lý do: thầy nói (buổi 3/12) mạch thử trên board phát triển và breadboard chỉ kiểm chức năng, không đánh giá được công suất, kích thước, độ tin cậy; mạch hàn chắc hơn và đo được sát sản phẩm hơn. Hệ quả: danh sách linh kiện (bỏ đế vít, thêm tấm đồng đục lỗ, header cái, mỏ hàn) và phân công (T07, T08, T09, T14, T15, T18, T44, T45) đã cập nhật ngày 5/12/2026; ESP32 cắm header cái nên không còn cần đế vít.

**Quy trình thiết kế thầy yêu cầu** (ghi âm 29/11/2026): nhu cầu người dùng → yêu cầu kỹ thuật (chức năng + thông số) → sơ đồ khối suy ra từ chức năng → chọn linh kiện dựa trên thông số, có so sánh phương án → sơ đồ nguyên lý → lắp ráp → đo lại đối chiếu thông số; chưa đạt thì giải thích và cải tiến. Hai loại sai số của cân: sai số so với giá trị thật (hiệu chuẩn) và sai số giữa các lần đo do nhiễu (bộ lọc trung bình). **Mọi con số "đạt" trong báo cáo cuối phải có số đo thật**, không viết "ổn định", "tiết kiệm năng lượng" khi chưa đo.

## 7. Chưa kiểm chứng và rủi ro

- **Thẻ sinh viên** đã được Duy kiểm tra là 13,56 MHz (ghi trên Sheet phân công, chưa có ảnh kết quả đính kèm); vẫn cần quẹt thử với RC522 thật.
- **Mạch hàn** chưa làm; chưa có bố trí linh kiện trên tấm đồng. Giá tấm đồng, header, mỏ hàn là ước tính, chưa đối chiếu shop. Chưa có mô phỏng trước khi hàn (thầy nói quy trình chuẩn là nguyên lý, mô phỏng, rồi mới thi công).
- **Sơ đồ KiCad của Duy:** bản sửa ngày 6/12 (`Duy_tra_ket_qua/kicad_t07_output/`, có `.kicad_sch`) đã đúng DHT11, bỏ R11, R4 470 Ω, một net +5 V, cờ no-connect cho 9 chân, thêm 2 tụ 10 µF và hai ghi chú; Duy báo đã chạy ERC và không còn lỗi (7/12/2026), **chưa có ảnh hoặc file báo cáo ERC** để đính vào báo cáo cuối. Bản cũ cùng thư mục `Duy_tra_ket_qua/` (DHT22, breadboard) đã lỗi thời.
- **Bảng chân** là đề xuất, chưa chạy thật. **Địa chỉ I2C của LCD** (0x27 hay 0x3F) và **chân RATE của HX711** (cần 10 mẫu/s) chưa kiểm tra.
- **Tải load cell của hộp:** tổng khoảng 790 g chưa kể tấm đỡ, sát giới hạn 1 kg; chưa cân thử tấm đỡ thật. Nếu vượt thì đổi hộp sang load cell 5 kg (sai số lớn hơn) hoặc giảm số pin.
- **Sai số theo vị trí đặt vật trên khay** (một load cell dưới khay lớn) chưa đo; cần thử 5 vị trí. Chưa thử lực khóa của SG90 trên chốt thật (khoảng 1,8 kg·cm).
- **Jack USB-C** chưa biết có điện trở CC sẵn không; củ sạc 65 W chia công suất giữa các cổng khi dùng nhiều cổng, cần đo 5 V lúc servo và đèn cùng chạy (không tụt dưới 4,7 V). Pi 4 vừa chạy AI, phát Wi-Fi vừa cấp điện cho điện thoại tethering, USB flash và quạt có thể báo thiếu điện: theo dõi `vcgencmd get_throttled`.
- **Camera điện thoại:** độ trễ lấy ảnh qua Wi-Fi chưa đo; ứng dụng phải giữ ở nền trước, điện thoại có thể nóng và hao pin.
- **Phần mềm chưa chạy trên phần cứng thật:** firmware chưa nạp lên ESP32 (chỉ biên dịch và thử logic trên máy tính); backend đã chạy trên Pi với Mosquitto thật (9/12/2026, ẩn danh qua localhost), chưa thử user/password, ACL, retained, Last Will, chưa có model và camera thật; web chưa thử trên điện thoại; OTA và rollback chưa thử. 136 test tự động của backend (chạy ngày 7/12/2026, dùng broker giả lập amqtt, ESP32 giả, AI giả) chỉ chứng minh logic và hợp đồng bản tin, **không thay cho đo trên máy thật**; các con số lọc cân (5 mẫu, 4 giá trị, 1 g, 5 g, 10 s), góc servo 0 và 90, ngưỡng chờ chụp ảnh đều là giá trị tạm.
- **Model AI** và hai mục tiêu ≥ 90 % / ≤ 0,5 s chưa có số liệu. **Độ trễ 1,9 - 2,2 s** chỉ là ước tính; công suất và dòng điện ở mục 3.3 cũng mới là ước tính từ datasheet.
- **DHT11** sai số lớn hơn thông số trong báo cáo đã duyệt.
- **Ba điểm từ bảng tính linh kiện nhỏ** ([docs/TinhToanLinhKienNho.xlsx](docs/TinhToanLinhKienNho.xlsx)) cần đo thật: (1) điện áp VIN của ESP32 ở dòng đỉnh khoảng 4,53 V với Vf 1N5819 giả định 0,35 V, nhưng nếu Vf thật gần mức 0,6 V của datasheet (ở 1 A) thì chỉ còn khoảng 4,28 V, dưới mức tối thiểu 4,4 V của bộ điều áp 3,3 V (dropout 1,1 V là giả định); (2) đèn khay: LED trắng bin Vf thấp (2,8 V) với 100 Ω cho khoảng 21 mA, hơi vượt 20 mA, nếu LED nóng hoặc lệch màu thì đổi 120 Ω; (3) I2C qua module BSS138 chỉ đạt ở 100 kHz (thời gian lên khoảng 850 ns với 10 kΩ và 100 pF giả định), không đặt `Wire.setClock(400000)`.
- **Tài liệu cũ hơn thiết kế (chưa sửa):** [báo cáo đầy đủ](docs/BaoCaoYTuong.pdf) (2 ngăn + hộc pin, 4 load cell, 3 servo, Node A và B, camera Pi, DHT22); [docs/hardware_checklist.md](docs/hardware_checklist.md) (còn các mục camera CSI, hàn mạch); `web-ui/` chỉ còn ảnh khung dây cũ (mục 3.9); `pi/backend/config/dnsmasq.conf.example` (hai node `nodeA`, `nodeB`).

## 8. Cấu trúc thư mục và tài liệu

```
docs/             Báo cáo, bìa, danh sách linh kiện, phân công, đặc tả MQTT, checklist, ảnh
firmware/station  Firmware chính của ESP32, bản 3 (cân, Wi-Fi + MQTT, OTA; PlatformIO); firmware/test_modules: sketch kiểm tra từng module (T12); firmware/common: bảng chân, bản tin, logic cân dùng chung; firmware/tests: test logic trên máy tính
firmware/node_a, node_b   Chỉ còn README yêu cầu từng phần (quầy trả, hộp chứa đồ)
pi/backend        Backend FastAPI (app/), test (tests/), công cụ dòng lệnh (tools/), cấu hình mẫu cho Pi (config/)
pi/ai             Notebook huấn luyện Colab, script đánh giá model; dịch vụ suy luận nằm ở pi/backend/app/ai.py (chưa có dữ liệu, chưa có model)
hardware/kicad    Sơ đồ nguyên lý và nối dây (khung)
Duy_tra_ket_qua/  Kết quả việc T07 của Duy: bản đầu (`.net`, PDF, bảng chân, lỗi thời) và bản sửa 6/12 trong `kicad_t07_output/` (dự án KiCad có `.kicad_sch`, `.net`, PDF, bảng chân)
web-ui/           Giao diện web (HTML, CSS, JavaScript thuần) nối với backend, không cần build
tools/            Script sinh lại báo cáo, bìa, sơ đồ, Excel (xem mục 9)
```

| Tài liệu | Nội dung | Trạng thái |
|---|---|---|
| [docs/BaoCaoRutGon.pdf](docs/BaoCaoRutGon.pdf) | Báo cáo tóm tắt 11 trang gồm bìa (nhu cầu, yêu cầu kỹ thuật, sơ đồ khối, chọn linh kiện, nguyên lý, phương án đánh giá) | **Bản đã gửi thầy duyệt, giữ nguyên** (chỉ khác ở DHT11) |
| [docs/BiaBaoCao.pdf](docs/BiaBaoCao.pdf) | Bìa 1 trang (đã ghép vào báo cáo tóm tắt) | có tên và MSSV |
| [docs/BaoCaoYTuong.pdf](docs/BaoCaoYTuong.pdf) | Báo cáo đầy đủ 21 trang | Cũ hơn thiết kế |
| [docs/DanhSachLinhKien.xlsx](docs/DanhSachLinhKien.xlsx) ([Google Sheet](https://docs.google.com/spreadsheets/d/1jxe7KYoajD4tbULfkbwj0lyRBEHPHdZ-VVd3OV9FmpE/edit)) | Danh sách linh kiện, giá, shop, link, cột "đã có" tự tính tiền cần mua | **Chuẩn** |
| [docs/PhanCongNhiemVu.xlsx](docs/PhanCongNhiemVu.xlsx) ([Google Sheet](https://docs.google.com/spreadsheets/d/1H0jkMN80PzStsE3qExCUpDWDRg_--ve17otElM6tJnI/edit)) | 49 việc cho 5 thành viên, cột trạng thái | **Chuẩn** |
| [docs/mqtt_spec.md](docs/mqtt_spec.md) | Topic, payload, QoS, ACL, OTA | Đã chốt cho 1 ESP32 (T01) |
| [docs/hardware_checklist.md](docs/hardware_checklist.md) | Điểm chưa xác minh trên phần cứng và cách kiểm tra | Một phần cũ |
| [docs/BoTriTamDong.pdf](docs/BoTriTamDong.pdf) | Bố trí linh kiện trên tấm đồng đục lỗ 90 × 150 mm (A4, in 100 %, có thước 100 mm để kiểm), tên lỗ cột chữ + hàng số, danh sách dây mặt dưới (sinh bằng `tools/perfboard_layout.py`, tự kiểm trùng lỗ, chồng thân, vùng anten, khớp bảng chân và số linh kiện của Duy) | Mới, kích thước module là số điển hình |
| [docs/HuongDanHanTamDong.pdf](docs/HuongDanHanTamDong.pdf) | Thứ tự hàn: 6 bước linh kiện (hình tô sáng từng bước) và 7 nhóm dây (hình, danh sách dây, điểm đo VOM, sketch kiểm tra); sinh bằng `tools/perfboard_guide.py` từ cùng dữ liệu bố trí | Mới |
| [docs/TinhToanLinhKienNho.xlsx](docs/TinhToanLinhKienNho.xlsx) | Công thức chọn linh kiện nhỏ (điện trở, tụ, diode, transistor, polyfuse), đối chiếu số lượng với netlist KiCad, danh sách nguồn | Mới, số datasheet kèm số giả định phải đo |
| [docs/NganSachDongDien.xlsx](docs/NganSachDongDien.xlsx) | Ngân sách dòng điện theo nhánh và kịch bản, kiểm tra polyfuse, cổng USB-C, điện áp VIN, công suất toàn hệ thống | Mới, số ước tính |
| [docs/HuongDanChupAnh.md](docs/HuongDanChupAnh.md) | Hướng dẫn chụp, đặt tên, duyệt và chia tập ảnh huấn luyện (T21, T22) | Mới |
| [docs/KiemThuLoi.md](docs/KiemThuLoi.md) | Bảng kiểm thử lỗi (T43): tình huống, test tự động tương ứng, việc phải thử trên máy thật, cột kết quả | Mới, cột "Kết quả" còn trống |
| [docs/YeuCauSuaSoDo_Duy.md](docs/YeuCauSuaSoDo_Duy.md) | Yêu cầu sửa sơ đồ KiCad gửi Duy (R4 470 Ω, DHT11, xóa R11, gộp net 5 V, no-connect, ERC) | Duy đã nộp bản sửa 6/12, báo ERC không lỗi (chưa có file) |
| [docs/SoDoDuAn.html](docs/SoDoDuAn.html) | Sơ đồ tư duy toàn dự án (markmap): mục tiêu, luồng, phần cứng, Pi, MQTT, AI, tiến độ, rủi ro; nguồn `SoDoDuAn.md` | Mới, cập nhật 9/12/2026 |
| [docs/HANDOFF.md](docs/HANDOFF.md) | Ghi chú bàn giao giữa các session làm việc với Claude | Nội bộ |
| [docs/ui_research.md](docs/ui_research.md) | So sánh template và hướng thiết kế giao diện | Tham khảo |
| `docs/images/` | Hình báo cáo (`.png`, `.pdf`, `.svg`), ảnh giao diện, ảnh linh kiện (`parts/SOURCES.md` ghi nguồn) | |

## 9. Sinh lại tài liệu

Cần Node.js (gói `docx`), Python 3 (`openpyxl`, `pillow`, `pymupdf`), Inkscape (đường dẫn đang đặt trong `tools/figures/svgkit.py`, biến `INKSCAPE`, hiện là `D:\tool\Inkscape\bin\inkscape.com`) và Microsoft Word (xuất PDF). Chạy trong `tools/`:

```bash
npm install                      # thư viện docx
pip install openpyxl pillow pymupdf
cd figures && python kientruc.py && python khoi_phancung.py && python tuan_tu.py && python so_do_mang.py && python wf_giaodien.py && cd ..
python xlsx_parts.py             # docs/DanhSachLinhKien.xlsx từ tools/parts.json
python tinh_toan_linh_kien.py    # docs/TinhToanLinhKienNho.xlsx (đọc netlist KiCad, tự kiểm công thức)
python perfboard_guide.py        # docs/HuongDanHanTamDong.pdf (sinh sau perfboard_layout.py, dùng chung dữ liệu)
python perfboard_layout.py       # docs/BoTriTamDong.pdf + docs/images/botri_*.png (sửa số đo module ở đầu file rồi chạy lại; --check chỉ kiểm tra)
python tasks.py                  # docs/PhanCongNhiemVu.xlsx (GHI ĐÈ cột trạng thái, đọc trước khi chạy)
node build_report.js             # docs/BaoCaoYTuong.docx (đầy đủ)
node build_short.js              # docs/BaoCaoRutGon.docx, tự ghép bìa docs/BiaBaoCao.docx bằng add_cover.py (NO_COVER=1 để bỏ bìa)
```

File PDF được xuất bằng Microsoft Word (Save As). Muốn đổi linh kiện thì sửa `tools/parts.json`; đổi nội dung báo cáo thì sửa `tools/build_short.js` hoặc `build_report.js`; đổi việc thì sửa `tools/tasks.py`. **Không chạy lại `build_short.js` nếu muốn giữ đúng bản đã gửi thầy** (hình trong thư mục ảnh đã đổi sang DHT11, chữ trong script vẫn ghi DHT22). Lưu ý khi chạy: Word khóa file `.docx` và `.pdf` đang mở (đóng trước khi dựng); `tasks.py` ghi đè cột trạng thái; Google Sheet dùng dấu chấm phẩy trong công thức (locale Việt).

## 10. Quy ước làm việc và lưu ý

- **Phân vai khi làm với Claude:** TV1 (người giữ repo) viết code với Claude hỗ trợ; ảnh minh họa và sơ đồ vẽ bằng Inkscape (script trong `tools/figures`), phong cách ấn phẩm khoa học, đầu mũi tên chạm đúng mép ô. Văn bản báo cáo theo văn phong kỹ thuật (nêu linh kiện, giao thức, thông số), không dùng gạch dài, ngoặc kép thẳng hay in đậm tràn lan.
- **Commit và push** do TV1 yêu cầu khi cần (chạy bằng công cụ `agy` trên máy TV1). Tính đến 7/12/2026 toàn bộ phần mềm nói ở mục 1 (firmware, backend, notebook, web, tài liệu mới) **chưa commit**; `main` mới đến commit `11fa212`.
- **Lưu ý khi đẩy lên GitHub (repo đang công khai):**
  - `docs/BiaBaoCao.*` và `docs/BaoCaoRutGon.*` chứa **họ tên và MSSV** của 3 thành viên; cân nhắc chuyển repo sang riêng tư hoặc bỏ các file này trước khi push.
  - `file_cua_ban.pdf` ở thư mục gốc là báo cáo của nhóm khác (dùng làm mẫu định dạng), **đã thêm vào `.gitignore`, không đưa lên Git**.
  - Ảnh linh kiện trong `docs/images/parts/` lấy từ nguồn ngoài (Wikimedia Commons, Adafruit), chỉ minh họa trong báo cáo và nên thay bằng ảnh tự chụp trước khi công khai.
  - Không đưa mật khẩu MQTT, token Telegram, mật khẩu email vào repo (`.env`, `*.env`, `/etc/tram/` đã nằm trong `.gitignore`).
- Ghi vào README này mỗi khi trạng thái hoặc quyết định thiết kế thay đổi (mục 1, 3, 6, 7).

## Giấy phép

Chưa chọn giấy phép; mặc định bảo lưu mọi quyền.
