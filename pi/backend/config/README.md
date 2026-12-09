# Cấu hình hạ tầng mẫu trên Raspberry Pi 4

> **Lưu ý:** Các file `.example` về Mosquitto, ACL và systemd đã được `cai_dat_pi.sh` dùng và chạy thật trên Pi (9/12/2026). Các file hostapd, dnsmasq, ufw, sao lưu vẫn là cấu hình **mẫu, chưa chạy thử trên Pi thật**.

## Cài nhanh Mosquitto + backend (bước 4, 5, 8) bằng script

`cai_dat_pi.sh` làm một lượt: user MQTT `esp32` / `backend` (mật khẩu ngẫu nhiên), ACL, `/etc/mosquitto/conf.d/tram.conf`, `/etc/tram/env`, dịch vụ `tram-backend` (systemd), rồi tự kiểm tra (an danh bi tu choi, ACL chặn `esp32` ghi `lab/kioskA/cmd`). Chạy trên Pi bằng user thường (hỏi mật khẩu sudo): `bash cai_dat_pi.sh`. Giả định repo ở `~/smart-tool-station`, venv ở `~/tram-venv`. **Đã chạy thật trên Pi (9/12/2026): 5 kiểm tra đạt.** Script chưa làm hotspot, ufw, `tram-ai.service` (backend đã chứa dịch vụ AI, `inference_service.py` không tồn tại) nên bước 1 - 3, 6, 7 vẫn theo danh sách dưới. Mật khẩu `esp32` in ra một lần ở cuối, cần điền vào firmware.

## Thứ tự cài đặt và khởi động

1. **Cấp IP tĩnh cho `wlan0` (`192.168.4.1/24`)** qua NetworkManager hoặc `/etc/dhcpcd.conf`.
2. **Wi-Fi AP (`hostapd`)**: sao chép `hostapd.conf.example` sang `/etc/hostapd/hostapd.conf`, đặt mật khẩu WPA2-PSK đủ dài.
3. **DHCP & DNS (`dnsmasq`)**: sao chép `dnsmasq.conf.example` sang `/etc/dnsmasq.conf`, điền đúng địa chỉ MAC của ESP32-A (`192.168.4.11`) và ESP32-B (`192.168.4.12`).
4. **MQTT Broker (`mosquitto`)**:
   - Tạo user/password bằng `mosquitto_passwd -c /etc/mosquitto/passwd esp32` (và thêm `backend`).
   - Sao chép `mosquitto.acl.example` sang `/etc/mosquitto/acl` và `mosquitto.conf.example` sang `/etc/mosquitto/conf.d/tram.conf`.
5. **Biến môi trường & bí mật (`/etc/tram/env`)**:
   - Sao chép `env.example` sang `/etc/tram/env`, điền token Telegram, mật khẩu email, mật khẩu MQTT và secret phiên.
   - Đặt quyền `chmod 600 /etc/tram/env`.
6. **Đồng bộ thời gian (`chrony` + `fake-hwclock`)**: đặt múi giờ `Asia/Ho_Chi_Minh`.
7. **Tường lửa (`ufw`)**: chỉ mở các cổng `22`, `53`, `67`, `1883`, `8000` trên giao diện `wlan0`.
8. **Dịch vụ `systemd`**: cài đặt `tram-backend.service` và `tram-ai.service` (đã bật `Restart=always`).
9. **Sao lưu, dọn ảnh, tắt máy** (backend tự làm, không cần cron):
   - Gắn USB flash tại `/mnt/usb`, tạo sẵn thư mục `/mnt/usb/tram-backup` (quyền ghi cho user `pi`) và đặt `BACKUP_DIR` trong `/etc/tram/env`. Từ 02:00 mỗi ngày backend sao lưu CSDL, giữ 7 bản, và xóa ảnh quá 30 ngày. Bật máy sau 02:00 thì chạy bù. Lỗi (chưa gắn USB...) sẽ báo qua Telegram/Email (`backup_failed`). Sao lưu thử ngay: `python -m app.backup`.
   - Khôi phục: `sudo systemctl stop tram-backend`, rồi `python tools/restore_backup.py /mnt/usb/tram-backup --db /var/lib/tram/tram.db`, rồi `sudo systemctl start tram-backend`. **Thử khôi phục ít nhất một lần.**
   - Nút "Tắt hệ thống" (web, tab Thiết lập): `sudo cp config/sudoers.example /etc/sudoers.d/tram && sudo chmod 440 /etc/sudoers.d/tram`.
