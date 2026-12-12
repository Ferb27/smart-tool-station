# Handoff: Smart Tool Station (viết 7/12/2026)

File này để session mới nắm trạng thái mà không cần đọc lại cuộc trò chuyện cũ. **Chưa commit.** Đọc kèm `README.md` gốc (bản chuẩn về thiết kế), nhưng lưu ý mục "Việc cần làm ngay" bên dưới: README còn vài chỗ lỗi thời.

## 1. Dự án và người dùng

- Đồ án nhóm 5 người, môn *Kiến trúc và giao thức IoT* (lý thuyết): **trạm mượn - trả dụng cụ thông minh ứng dụng Edge AI**. GVHD PGS-TS Phan Văn Ca. Repo `D:\OneDrive\Hoc_tap\dien_tu\TT_kien_truc_IoT\smart-tool-station`, GitHub `Ferb27/smart-tool-station` (công khai).
- Người dùng là **TV1 (nhóm trưởng)**: viết toàn bộ code (Claude hỗ trợ) và huấn luyện AI. TV2 = Duy (KiCad, hàn quầy), TV3 hộp, TV4 cơ khí + chụp ảnh, TV5 Pi/mạng/mua hàng/gán nhãn/báo cáo.
- Quy ước đã thống nhất:
  - Code viết **đơn giản kiểu bài lab**, việc làm trên web thì hướng dẫn người dùng tự làm.
  - Báo cáo theo quy trình thầy yêu cầu: nhu cầu → yêu cầu kỹ thuật → sơ đồ khối → chọn linh kiện → đo đánh giá. Mọi con số "đạt" phải có số đo thật.
  - **Báo cáo tóm tắt đã gửi thầy duyệt (`docs/BaoCaoRutGon.*`): không sửa, không chạy lại `tools/build_short.js`** (hình đã đổi DHT11, chữ trong script còn DHT22).
  - Văn phong báo cáo: ngoặc kép cong “ ”, không gạch dài, hạn chế in đậm. Hình vẽ bằng Inkscape (`tools/figures/*.py`, đường dẫn trong `svgkit.py`).
  - **Commit/push chỉ khi người dùng yêu cầu.** Không đưa email, mật khẩu, token vào repo hay yêu cầu ra ngoài. Tên và MSSV có trên `docs/BiaBaoCao.*` (người dùng đã chấp nhận để trong repo công khai).
  - Việc lớn, mơ hồ, khó đảo ngược: dùng skill `grilling` trước (CLAUDE.md toàn cục).

## 2. Thiết kế hiện tại (tóm tắt, chi tiết ở README mục 3)

- **Một ESP32 DevKit (WROOM-32, 38 chân)** điều khiển cả quầy trả và hộp chứa đồ. **Từ 5/12/2026 mạch hàn trên tấm đồng đục lỗ (perfboard)**, không còn breadboard + đế vít (commit `11fa212`, nguyên lý KiCad của Duy ở `Duy_tra_ket_qua/`).
- Quầy: RC522, LCD1602+PCF8574 (qua BSS138), HX711 khay + load cell 1 kg, còi và đèn khay qua S8050, nút báo hỏng. Hộp: HX711 + load cell 1 kg, servo SG90, LED đỏ/xanh, DHT11. Camera = điện thoại dư (IP camera, `192.168.4.12`).
- Chân: RC522 18/19/23/5/27, LCD 21/22, HX711 khay 34/32, HX711 hộp 35/33, còi 25, đèn khay 26, nút 4, servo 13, LED 16/17, DHT11 14.
- Nguồn: củ sạc 65 W → jack USB-C → domino → servo riêng / thanh 5 V / VIN qua 1N5819, polyfuse 2 A. Ngân sách dòng điện: `docs/NganSachDongDien.xlsx` (ước tính 4,8 - 8,8 W cả hệ).
- Pi 4: AP `TramDungCu` (192.168.4.1), Mosquitto :1883, FastAPI :8000, SQLite WAL. MQTT 3.1.1 QoS 1, `eid`/`cid` dedupe, Last Will `lab/ctrl/status`, hai nhóm topic `lab/kioskA/*`, `lab/cabB/*`.
- AI: phân loại 7 lớp, **mặc định MobileNetV2 1.0 @ 224, INT8**, chốt bằng số đo (đạt ≥ 90 % và ≤ 0,5 s thì dừng, không đạt mới thử EfficientNet-Lite0 hoặc 320). Nhãn = tên thư mục, không vẽ khung. Hướng dẫn chụp: `docs/HuongDanChupAnh.md`.

## 3. Trạng thái repo (git, kiểm tra lúc viết)

Đã push: `main` = `origin/main` tại `11fa212` (người dùng tự commit: chuyển sang perfboard, ngân sách dòng điện, KiCad T07). Trước đó mình đã push `bad4b5f` (báo cáo tóm tắt, bìa, README viết lại, hướng dẫn chụp) và `f88857b` (link 2 Google Sheet).

**Chưa commit** (do các session khác làm, mình chưa đọc kỹ nội dung):

| Khu vực | Có gì | Ghi chú |
|---|---|---|
| `firmware/station/`, `common/`, `test_modules/`, `tests/`, `firmware/README.md` | Firmware PlatformIO bản 3 (Wi-Fi + MQTT + 2 cân), sketch kiểm tra từng module, test logic cân/giao thức | README nói "mới biên dịch và thử logic cân, bản tin trên máy tính, **chưa chạy trên board thật**" |
| `pi/backend/app/`, `tests/`, `tools/`, `requirements.txt` | Backend FastAPI + MQTT client + DB + luật + AI + OTA + backup, nhiều file test | `docs/KiemThuLoi.md` liệt kê test tự động tương ứng; mình chưa chạy lại |
| `pi/ai/evaluate.py`, `make_notebook.py`, `train_colab.ipynb` | Đánh giá model và notebook huấn luyện trên Colab | Chưa có dữ liệu ảnh nên chưa huấn luyện |
| `web-ui/` | `index/login/manager/student.html` sửa, `app.js` và `data.js` bị xóa | Chưa rõ thiết kế mới; xem trước khi commit |
| `docs/mqtt_spec.md`, `pi/backend/config/*` | T01 chốt đặc tả cho 1 ESP32 (user MQTT đổi thành `esp32` và `backend`), `backup.sh.example` bị xóa | Người dùng cần đọc lại spec |
| `docs/KiemThuLoi.md`, `docs/YeuCauSuaSoDo_Duy.md` | Kế hoạch kiểm thử lỗi (T43) và danh sách yêu cầu sửa KiCad gửi Duy | |
| `.gitignore`, `README.md` và README thư mục con | Sửa bởi các session khác | |

Không commit: `file_cua_ban.pdf` (báo cáo nhóm khác, đã nằm trong `.gitignore`).

## 4. Các session và việc đang chạy

- [Push README lên GitHub](#local_361ea700-78bd-407d-b92b-865e64309fcb) (`push-readme`): đã push xong `f88857b`, sau đó **tự mở** session `phan-mem` và lúc viết file này vẫn báo đang làm việc. Kiểm tra nó đang làm gì trước khi sửa cùng file.
- [Làm phần mềm Smart Tool Station](#local_5e7720d1-0b60-4360-9152-94336aa46212) (`phan-mem`, idle): làm phần lớn code trong bảng trên, đang chờ người dùng chọn việc kế tiếp.
- Google Sheet (chia sẻ chế độ xem cho ai có link, chủ sở hữu là tài khoản connector, không phải email cá nhân): [linh kiện](https://docs.google.com/spreadsheets/d/1jxe7KYoajD4tbULfkbwj0lyRBEHPHdZ-VVd3OV9FmpE/edit) (ghi tay, cần mua thêm 467.325 đồng ở bản 29/11, **chưa sync theo `parts.json` mới của commit `11fa212`**) và [phân công](https://docs.google.com/spreadsheets/d/1H0jkMN80PzStsE3qExCUpDWDRg_--ve17otElM6tJnI/edit) (49 việc, tạo 29/11, **chưa sync theo `tasks.py` mới**). Thành viên chưa sửa được; cần email từng người nếu muốn cấp quyền sửa. Chạy `tools/tasks.py` ghi đè cột trạng thái trong Excel, đừng chạy khi đã có tiến độ.

## 5. Việc cần làm ngay (đề xuất, hỏi người dùng trước khi làm)

1. **README gốc lỗi thời:** banner đầu ghi "đầu tuần 1, chưa có mã firmware, backend hay mô hình AI" và mục 1 chưa tick; trong khi repo đã có firmware, backend, notebook. Cập nhật mục 1, mục 7 và mục 8 (cấu trúc thư mục) sau khi biết rõ tiến độ thật, và đừng ghi "đã chạy" nếu chưa thử trên phần cứng.
2. Xem lại `docs/mqtt_spec.md` mới và test backend (chạy `pytest` trong `pi/backend`), rồi hỏi người dùng có commit và push không.
3. Đồng bộ hai Google Sheet với `tools/parts.json` và `tools/tasks.py` mới (dùng connector Sheets, **sửa tại chỗ, không tạo Sheet mới**; công thức dùng dấu `;`).
4. Chưa làm: script huấn luyện đơn giản kiểu bài lab (notebook Colab có thể đã bao phần này, kiểm tra), sửa README mục 3.7 thành "mặc định MobileNetV2 1.0 @ 224".
5. Chờ phản hồi từ Duy cho các mục trong `docs/YeuCauSuaSoDo_Duy.md` (đổi R4 thành 470 Ω, DHT11, xóa R11, gộp net 5 V, no-connect, ERC).

## 6. Rủi ro và chưa kiểm chứng (tóm tắt, đầy đủ ở README mục 7)

Chưa đo bất kỳ thông số nào trên phần cứng thật (cân ±2 g, AI ≥ 90 %, độ trễ ≤ 3 s, công suất). Chưa kiểm tra: thẻ sinh viên 13,56 MHz hay 125 kHz; tải load cell 1 kg so với khối lượng hộp (~790 g chưa kể tấm đỡ); lực khóa SG90; jack USB-C có sẵn 5,1 kΩ ở CC; sụt áp VIN khi servo kẹt (sát 4,4 V tối thiểu); độ trễ ảnh qua Wi-Fi từ điện thoại; DHT11 ±2 °C so với DHT22 ±0,5 °C trong báo cáo đã duyệt. Tài liệu cũ chưa sửa: `docs/BaoCaoYTuong.pdf`, `docs/hardware_checklist.md`. Mã lớp học trên bìa còn để chấm chấm.
