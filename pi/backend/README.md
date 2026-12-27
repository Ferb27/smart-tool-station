# Backend trên Raspberry Pi 4

Trạng thái: **T19 (backend khung), T27 (luật mượn), T31 (luồng trả) T30 (dịch vụ AI, chưa có model thật) và T28 (đăng nhập, phân quyền, đăng ký thẻ và web-ui đã nối) đã viết và thử trên máy Windows với broker giả lập (amqtt) và script giả lập ESP32; đã chạy thử trên Pi 4 (9/12/2026) với Mosquitto thật (user/password, ACL), ESP32 giả và systemd.** Thư mục `config/` có cấu hình cho Pi: Mosquitto, ACL, systemd đã chạy thật qua `cai_dat_pi.sh`; hostapd, dnsmasq, ufw, sao lưu vẫn là bản mẫu chưa chạy thử.

Phụ trách: TV1 viết backend (T19 khung, T27 luật nghiệp vụ, T28 xác thực + web, T31 luồng trả, T33 thông báo/sao lưu, T34 OTA); TV5 cài và cấu hình Pi, mạng, Telegram bot (T05, T32). Mã việc: `docs/PhanCongNhiemVu.xlsx`.

Mosquitto, FastAPI (HTTP + WebSocket), SQLite (WAL), paho-mqtt, Telegram bot, email. Đặc tả bản tin: `docs/mqtt_spec.md`. Thiết kế mạng, dữ liệu, luật nghiệp vụ: `README.md` gốc, mục 3.5, 3.6, 3.8.

## Đã có (T19)

- `app/db.py`: SQLite WAL + `synchronous=FULL`, bảng `users`, `tools` (có số lượng, pin là một dòng 6 cell), `transactions` (có `qty`, `qty_returned`, `debt_qty`), `processed_events` (eid loại trùng). Dữ liệu mẫu 4 dụng cụ + pin; **dung sai 5 g là tạm, chờ số cân thật của TV4 (T11)**.
- `app/messages.py`: nhận bản tin theo `docs/mqtt_spec.md`, bỏ bản tin hỏng hoặc thiếu `eid`, bỏ bản tin trùng `eid`, cập nhật trạng thái mới nhất. Chưa có luật mượn/trả (T27).
- `app/mqtt_client.py`: paho-mqtt, subscribe `lab/#` QoS 1, tự kết nối lại; backend bật trước broker vẫn chạy.
- `app/main.py`: REST `/api/health`, `/api/state`, `/api/tools`, `/api/events`; WebSocket `/ws` (gửi trạng thái ngay khi nối và mỗi khi đổi); phục vụ `web-ui/` ở `/`. **Chưa có đăng nhập** (T28), chỉ dùng trong mạng kín.
- `tools/sim_esp32.py`: giả lập ESP32 (online, thẻ, khay, hộp, nhiệt độ, bản tin gửi lặp, Last Will). Dùng được với cả Mosquitto thật trên Pi, thay `mosquitto_pub`.
- `tools/thu_linh_kien.py`: web tạm trên cổng 8001 để bấm thử từng linh kiện ESP32 khi lắp ráp.
- `tests/`: 149 test (CSDL, bản tin, API, WebSocket, luật mượn, broker thật trong tiến trình, mượn và trả đầu-cuối với ESP32 giả, đăng nhập và đăng ký thẻ, đối chiếu payload với mã C++ của firmware, dịch vụ AI với camera và model giả).

## Luật mượn (T27, `app/rules.py`)

Luồng mượn: quẹt thẻ, phiên 60 s, web gọi `POST /api/borrow`, backend mở hộp, chờ khối lượng hộp giảm đúng món, khóa lại và ghi giao dịch. Luồng trả: xem mục "Luồng trả (T31)" bên dưới.

- **Quẹt thẻ:** thẻ lạ, tài khoản bị khóa hoặc hộp đang mở thì bị từ chối, LCD báo lý do. Còn lại mở phiên cho người đó (một quầy, một phiên). Người **đang quá hạn hoặc nợ pin vẫn quẹt được để trả đồ** nhưng không mượn thêm được (`403 blocked`, `state.session.blocked`).
- **Chọn món:** `POST /api/borrow {"tool_id": 1, "qty": 1}`. Từ chối nếu hết phiên, thiết bị offline, hộp chưa khóa hoặc cân chưa ổn định, món đang chờ kiểm tra, hết hàng, pin quá 4 cell mỗi người (cộng cả số đang giữ). Mã lỗi nằm trong `detail.error`.
- **Lấy đồ:** khối lượng hộp giảm đúng món (dụng cụ: trong dung sai; pin: `n = round(Δm / 46)`, `|Δm − n·46| ≤ 2 + 1,5·n`, đúng số đã chọn) thì ghi `borrowed`, trừ kho, khóa hộp, hạn trả mặc định 2 giờ (biến `BORROW_HOURS`). Chưa khớp thì chờ sinh viên chỉnh đến hết 30 s.
- **Đóng sớm:** khối lượng khớp thì khóa ngay, không chờ hết 30 s. Ngoài ra trang sinh viên có nút "Đóng tủ ngay" (`POST /api/box/close`, chỉ người đang mở hộp): khóa và xét theo số cân ổn định cuối cùng, y như khi hết giờ. Áp dụng cho cả mượn và trả.
- **Hết 30 s:** không đổi khối lượng thì `cancelled`; pin lấy số khác đã chọn thì ghi đúng số thực tế kèm cảnh báo; khối lượng lệch không giải thích được thì `anomaly` và cảnh báo quản lý (không trừ kho).
- **Báo hỏng:** nút ở quầy gắn cờ vào phiên hiện tại (luồng trả T31 sẽ dùng cờ này); web gọi `POST /api/tools/{id}/fault` để đưa món vào trạng thái chờ kiểm tra, `POST /api/tools/{id}/clear_fault` để quản lý gỡ. Món chờ kiểm tra không cho mượn.
- **Cảnh báo:** ghi vào bảng `alerts` (xem `GET /api/alerts`); `app/notify.py` đẩy qua Telegram/Email (cột `sent`; mất mạng thì thử lại; kênh nào chưa cài `TELEGRAM_*` / `EMAIL_*` thì bỏ qua; `no_ai` không đẩy). Đang có: `low_stock` (còn ≤ 2 cell), `qty_differs`, `anomaly`, `fault`, `debt`, `ai_unavailable`, `no_ai`, `overdue` (quét 5 phút, mỗi giao dịch nhắc tối đa 1 lần/ngày), `backup_failed`.
- **Sao lưu / dọn ảnh / tắt máy (T33):** `app/backup.py` (02:00, giữ 7 bản ra `BACKUP_DIR`), `tools/restore_backup.py`, `POST /api/system/shutdown` (quản lý, cần `{"confirm": true}`, từ chối khi có phiên/hộp mở/chờ AI). Cách cài: `config/README.md` mục 9.
- **Loại trùng:** bản tin trùng `eid` không chạy lại luật. Mỗi lệnh gửi ra có `cid` dạng `C-<giờ khởi động>-<số>`.
- Thêm người dùng từ dòng lệnh: `python tools/add_user.py --mssv 20221234 --name "Nguyen Minh Khoa" --pin 123456 --uid 04A1B2C3`.

## Luồng trả (T31, `app/rules.py`)

Quẹt thẻ, đặt **một loại** vật lên khay (đặt trước hay sau khi quẹt đều được). Khi khay ổn định trên 5 g (bản tin `kioskA/tray`), backend:

1. Bật đèn, chụp ảnh, hỏi AI (`app/ai.py`, chạy ở luồng riêng, ảnh lưu theo `eid` của bản tin khay). AI không dùng được (chưa có model, camera lỗi) thì **từ chối** và ghi cảnh báo `ai_unavailable`. Biến `AI_OPTIONAL=1` chỉ để thử phần cứng khi chưa có model: bỏ AI, dựa vào khối lượng, ghi cảnh báo `no_ai`.
2. Từ chối (LCD báo lý do, không mở hộp) nếu: độ tin cậy dưới 0,8; nhãn "khay trống / vật lạ"; người này không đang giữ món đó; khối lượng khay không khớp dung sai của món (dụng cụ) hoặc `n = round(m / 46)` sai dung sai `2 + 1,5·n` (pin, nên pin lẫn dụng cụ bị chặn); số pin nhiều hơn số đang giữ; hộp chưa sẵn sàng.
3. Hợp lệ thì mở hộp, **chờ khối lượng hộp tăng đúng món** (cùng quy tắc như lúc lấy, tối đa 30 s, sửa lại được trong thời gian đó), rồi khóa và ghi trả. Hết 30 s mà không tăng thì hủy (vẫn tính là đang giữ); tăng sai thì ghi cảnh báo `anomaly`, không ghi trả.
4. **Trả thiếu pin:** nhận phần đã trả, phần còn thiếu ghi vào `debt_qty` (giao dịch chuyển sang `returned`), cảnh báo `debt` cho quản lý, người đó bị chặn mượn đến khi hết nợ. Trả bù sau đó cũng đặt lên khay như bình thường và trừ dần nợ; quản lý có thể xóa nợ bằng `POST /api/transactions/<id>/clear_debt`. Đồ đã vào hộp mà hệ thống chưa ghi (Pi khởi động lại giữa lúc trả) thì quản lý ghi tay bằng `POST /api/transactions/<id>/return` (cộng lại kho, xóa nợ).
5. **Báo hỏng:** nút ở quầy bấm trong phiên, hoặc bấm lúc hộp đang mở để trả, thì món dụng cụ vừa trả chuyển sang chờ kiểm tra (không cho mượn) và ghi cảnh báo `fault`.

- Một vật trên khay chỉ được xét **một lần**; muốn thử lại phải lấy vật ra (khay trống) rồi đặt lại. Quẹt thẻ lại khi vật còn nằm trên khay thì xét lại ngay.
- Mỗi lần tối đa một loại vật phẩm; pin nhiều cell cùng loại thì được.
- **Chưa kiểm chứng:** chưa chạy với model AI thật (T23), camera thật, ESP32 thật; ngưỡng khay ổn định và thời gian chờ chụp ảnh chưa đo. Test dùng AI giả; bản thử trên trình duyệt dùng `AI_OPTIONAL=1` với camera không nối.

## OTA firmware ESP32 (T34, `app/ota.py`)

- Chép `esp32.bin` vào `OTA_DIR` (mặc định `<thư mục CSDL>/ota`), rồi `POST /api/ota/start {"version":"0.3.1"}` (quản lý; có nút trên web). Từ chối khi: sai dạng số, không có file hoặc quá 1.310.720 byte, ESP32 offline hoặc chưa báo phiên bản, trùng bản đang chạy, đang cập nhật, hoặc `rules.busy()` (có phiên, hộp mở, chờ AI).
- Lệnh gửi qua `lab/ctrl/ota`; file tải ở `GET /ota/esp32.bin?t=<mã>` (mã dùng 10 phút, hết tác dụng khi có kết quả) vì file chứa mật khẩu Wi-Fi/MQTT. ESP32 báo ở `lab/ctrl/ota/status`. Kết quả vào bảng cảnh báo: `ota_ok`, `ota_failed` (lỗi, rollback, hoặc 5 phút không phản hồi). Bản thiết kế đầy đủ: `docs/mqtt_spec.md`, `firmware/README.md`.

## Đăng nhập, phân quyền, đăng ký thẻ (T28, `app/auth.py`)

- **Sinh viên:** `POST /api/login/student {"mssv", "pin"}` (PIN 6 số). **Quản lý:** `POST /api/login/manager {"password"}`, một mật khẩu chung. Cả hai đặt cookie `tram_session` (HttpOnly, SameSite=Lax, 8 giờ); `POST /api/logout`, `GET /api/me`.
- **Lưu trữ:** PIN và mật khẩu băm pbkdf2-sha256 (200 000 vòng, có muối) rồi mới vào CSDL. Phiên nằm trong bảng `sessions`, cookie chỉ chứa mã ngẫu nhiên nên khởi động lại backend không mất phiên. Sai 5 lần thì khóa 60 s theo từng MSSV (và riêng cho quản lý), vì PIN 6 số rất dễ dò.
- **Mật khẩu quản lý:** đặt biến `MANAGER_PASSWORD_HASH` (tạo bằng `python tools/hash_password.py`, ghi vào `/etc/tram/env`). **Chưa đặt thì không ai đăng nhập quản lý được** (không có mật khẩu mặc định).
- **Phân quyền:** mọi API trừ `/api/health` và hai API đăng nhập đều cần đăng nhập. Sinh viên: `/api/state` (không thấy UID thẻ), `/api/tools`, `/api/transactions` (chỉ của mình), `/api/borrow`, báo hỏng, `/api/me/pin` (đổi PIN). Quản lý: mọi thứ còn lại (`/api/events`, `/api/alerts`, `/api/ai/*`, người dùng, gỡ cờ hỏng) và không được mượn. Mượn còn buộc **người đăng nhập web trùng người đã quẹt thẻ** (`403 not_your_session`). WebSocket `/ws` cũng cần cookie (đóng mã 4401 nếu chưa đăng nhập) và lọc trạng thái theo vai trò.
- **Đăng ký thẻ:** quản lý `POST /api/users {"mssv","name","pin"}` tạo sinh viên chưa có thẻ, rồi `POST /api/users/<id>/enroll`: quầy hiện "Quet the moi" (lệnh có `mode:"enroll"`), sinh viên quẹt thẻ, backend gán UID. UID đã của người khác thì báo trùng và chờ thẻ khác; hết 60 s hoặc `POST /api/enroll/cancel` thì thôi. Tiến trình nằm ở `state.enroll.status` (`waiting`, `done`, `duplicate`, `timeout`, `cancelled`). Đăng ký lại cho người đã có thẻ sẽ thay thẻ cũ (mất thẻ). `POST /api/users/<id>/active {"active": false}` khóa tài khoản và hủy phiên đang có.
- **Web:** `web-ui/` nối với các API này (xem `web-ui/README.md`); backend phục vụ web với `Cache-Control: no-cache`. `/api/transactions` trả kèm `user_name`, `mssv`, `tool_name`; `/api/me` của sinh viên có `has_card`.
- **Giới hạn đã biết:** chỉ HTTP trong mạng kín (cookie không có cờ Secure); kết nối WebSocket đã mở không bị cắt khi phiên hết hạn hoặc đăng xuất; mật khẩu quản lý dùng chung nên nhật ký không phân biệt người quản lý; không có luồng "quên PIN" (quản lý tạo lại tài khoản hoặc đặt PIN mới bằng dòng lệnh).

## Dịch vụ AI (T30, `app/ai.py`)

`AiService.identify(eid)`: bật đèn khay (lệnh `lamp` qua MQTT) → chờ `LAMP_SETTLE` (mặc định 0,3 s) → lấy một ảnh JPEG từ `CAMERA_URL` (mặc định `http://192.168.4.12:8080/shot.jpg`, đường dẫn của ứng dụng IP Webcam) → tắt đèn (kể cả khi camera lỗi) → suy luận TFLite → lưu `images/<eid>.jpg` và một dòng bảng `ai_results` → trả `{eid, label, confidence, accepted, capture_ms, infer_ms, image}`. `accepted` là `confidence ≥ 0,8`. Ảnh cũ hơn 30 ngày bị xóa mỗi lần backend khởi động. Thư mục ảnh: biến `IMG_DIR` (mặc định `images/` cạnh file CSDL).

- `POST /api/ai/classify` (body `{"eid": "E12-5"}`, bỏ trống thì tự đặt mã `T-<ms>`) để thử bằng tay; `GET /api/ai/status`; `GET /api/ai/image/<eid>` xem lại ảnh. Lỗi: 502 camera, 503 chưa có model, 409 đang xử lý ảnh khác, 400 eid không hợp lệ.
- Model đặt ở `pi/ai/model.tflite` (hoặc biến `AI_MODEL`). **Chưa có file này** nên API trả 503 `model_missing` cho đến khi T23 xong. Hợp đồng với T23: đầu vào 224 × 224 × 3 nhận pixel 0 - 255 (chia 255 / chuẩn hóa nằm trong model), đầu ra 6 xác suất theo thứ tự tên thư mục A-Z (`bo_tua_vit`, `khay_trong_vat_la`, `kim_cat`, `mo_let`, `nhip`, `pin_aa`).
- **Chưa làm (T31):** tự gọi `identify` khi khay ổn định và ghép với cân, mở hộp.
- **Chưa chạy trên Pi, chưa có số đo:** test dùng camera và interpreter giả (kiểm tra tiền xử lý, giải mã đầu ra INT8, HTTP thật tới một máy chủ ảnh trên localhost). Mục tiêu "suy luận ≤ 0,5 s" chỉ đo được khi có model thật trên Pi; `capture_ms` (gồm chờ đèn) và `infer_ms` được ghi riêng để T25/T40 đo.

## Chạy thử trên máy phát triển

Tạo môi trường Python ngoài thư mục OneDrive, rồi chạy test:

```powershell
python -m venv $HOME\venvs\tram
```

```powershell
$HOME\venvs\tram\Scripts\pip install -r requirements.txt
```

```powershell
$HOME\venvs\tram\Scripts\python -m pytest -q
```

Chạy backend thật với broker giả lập (ba cửa sổ):

```powershell
$HOME\venvs\tram\Scripts\amqtt.exe
```

```powershell
$HOME\venvs\tram\Scripts\python -m uvicorn app.main:app --port 8000
```

```powershell
$HOME\venvs\tram\Scripts\python tools\sim_esp32.py
```

Rồi mở `http://localhost:8000/api/state` và `http://localhost:8000/api/events`. Biến môi trường (cùng tên với `config/env.example`): `DB_PATH` (mặc định `tram.db` trong thư mục hiện tại), `MQTT_BROKER` (mặc định `127.0.0.1`), `MQTT_PORT`, `MQTT_USER`, `MQTT_PASSWORD`.

## Trên Pi

Tạo venv ở `/opt/smart-tool-station/.venv`, cài `requirements.txt` (bỏ `pytest`, `httpx`, `amqtt` nếu muốn), chép `config/tram-backend.service.example` thành service. Dùng Mosquitto thật thay `amqtt`: chạy `tools/sim_esp32.py --host 192.168.4.1 --user esp32 --password ...` để thử, và kiểm tra ACL bằng cách thử publish sai topic.
