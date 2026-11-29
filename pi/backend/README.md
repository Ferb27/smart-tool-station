# Backend trên Raspberry Pi 4

Trạng thái: **chưa có mã backend**; thư mục `config/` chứa cấu hình mẫu cho Pi (hostapd, dnsmasq, Mosquitto, systemd, sao lưu), **chưa chạy thử và còn ghi theo thiết kế cũ hai node** (cần sửa IP: ESP32 `.11`, điện thoại camera `.12`, và user MQTT còn `kioska`/`cabb`).

Phụ trách: TV1 viết backend (T19 khung, T27 luật nghiệp vụ, T28 xác thực + web, T31 luồng trả, T33 thông báo/sao lưu, T34 OTA); TV5 cài và cấu hình Pi, mạng, Telegram bot (T05, T32). Mã việc: `docs/PhanCongNhiemVu.xlsx`.

Mosquitto, FastAPI (HTTP + WebSocket), SQLite (WAL), paho-mqtt, Telegram bot, email. Đặc tả bản tin: `docs/mqtt_spec.md`. Thiết kế mạng, dữ liệu, luật nghiệp vụ: `README.md` gốc, mục 3.5, 3.6, 3.8.
