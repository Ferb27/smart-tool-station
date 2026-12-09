#!/usr/bin/env bash
# Cài Mosquitto (user + ACL) và dịch vụ backend tự chạy trên Pi. CHƯA chạy thử trên Pi thật (viết ngày 9/12/2026).
# Chạy trên Pi bằng user thường (cần sudo, sẽ hỏi mật khẩu):  bash cai_dat_pi.sh
# Giả định: repo ở ~/smart-tool-station, venv ở ~/tram-venv (đã cài requirements + ai-edge-litert), Mosquitto đã cài.
# Mật khẩu MQTT sinh ngẫu nhiên: backend lưu trong /etc/tram/env (chmod 600); mật khẩu của ESP32 chỉ in ra một lần ở cuối.
# Chưa làm hotspot Wi-Fi: Mosquitto nghe mọi giao diện, có mật khẩu + ACL; ufw sẽ giới hạn ở bước hotspot.
set -euo pipefail

ME=$(id -un)
REPO=${REPO:-$HOME/smart-tool-station}
VENV=${VENV:-$HOME/tram-venv}
CFG=$REPO/pi/backend/config
# mosquitto nam o /usr/sbin (khong co trong PATH cua user thuong) nen kiem bang dpkg
dpkg -s mosquitto mosquitto-clients >/dev/null 2>&1 || { echo "Chua cai mosquitto: sudo apt install -y mosquitto mosquitto-clients"; exit 1; }
[ -x "$VENV/bin/uvicorn" ] || { echo "Khong thay $VENV/bin/uvicorn"; exit 1; }
[ -f "$CFG/mosquitto.acl.example" ] || { echo "Khong thay $CFG/mosquitto.acl.example"; exit 1; }

gen() { openssl rand -base64 24 | tr -d '/+=\n' | cut -c1-24; }
PW_ESP=$(gen); PW_BE=$(gen)

echo "== 1. Mosquitto: user, ACL, cau hinh"
sudo test -f /etc/mosquitto/passwd && echo "(ghi de /etc/mosquitto/passwd)"
sudo mosquitto_passwd -b -c /etc/mosquitto/passwd esp32 "$PW_ESP"
sudo mosquitto_passwd -b /etc/mosquitto/passwd backend "$PW_BE"
sudo chown mosquitto:mosquitto /etc/mosquitto/passwd; sudo chmod 640 /etc/mosquitto/passwd
sudo install -o root -g mosquitto -m 640 "$CFG/mosquitto.acl.example" /etc/mosquitto/acl
sudo tee /etc/mosquitto/conf.d/tram.conf >/dev/null <<EOF
# Do cai_dat_pi.sh tao (nguon: pi/backend/config/mosquitto.conf.example)
listener 1883
protocol mqtt
allow_anonymous false
password_file /etc/mosquitto/passwd
acl_file /etc/mosquitto/acl
EOF
if ! sudo systemctl restart mosquitto || ! systemctl is-active --quiet mosquitto; then
  echo "Mosquitto khong khoi dong duoc, go cau hinh moi"; sudo rm -f /etc/mosquitto/conf.d/tram.conf
  sudo systemctl restart mosquitto; sudo journalctl -u mosquitto -n 15 --no-pager; exit 1
fi

echo "== 2. /etc/tram/env"
sudo install -d -o "$ME" -g "$ME" /etc/tram /var/lib/tram /var/lib/tram/img /var/lib/tram/ota
if [ -f /etc/tram/env ]; then echo "(giu nguyen /etc/tram/env cu, luu ban sao .bak)"; sudo cp /etc/tram/env /etc/tram/env.bak; fi
sudo tee /etc/tram/env >/dev/null <<EOF
TZ=Asia/Ho_Chi_Minh
DB_PATH=/var/lib/tram/tram.db
IMG_DIR=/var/lib/tram/img
OTA_DIR=/var/lib/tram/ota
OTA_BASE_URL=http://192.168.4.1:8000
CAMERA_URL=http://192.168.4.12:8080/shot.jpg
AI_MODEL=$REPO/pi/ai/model.tflite
LAMP_SETTLE=0.3
MQTT_BROKER=127.0.0.1
MQTT_PORT=1883
MQTT_USER=backend
MQTT_PASSWORD=$PW_BE
# MANAGER_PASSWORD_HASH: chay "$VENV/bin/python $REPO/pi/backend/tools/hash_password.py" roi dan dong in ra day, khong co thi khong dang nhap quan ly duoc
MANAGER_PASSWORD_HASH=
EOF
sudo chown "$ME:$ME" /etc/tram/env; sudo chmod 600 /etc/tram/env

echo "== 3. Dich vu tram-backend (systemd)"
sudo tee /etc/systemd/system/tram-backend.service >/dev/null <<EOF
# Do cai_dat_pi.sh tao (nguon: pi/backend/config/tram-backend.service.example)
[Unit]
Description=Tram Dung Cu - FastAPI Backend
After=network.target mosquitto.service
Requires=mosquitto.service

[Service]
Type=simple
User=$ME
WorkingDirectory=$REPO/pi/backend
EnvironmentFile=/etc/tram/env
ExecStart=$VENV/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now tram-backend
sleep 5

echo "== 4. Kiem tra"
ok=0; bad=0
chk() { if [ "$1" = "$2" ]; then echo "  DAT: $3"; ok=$((ok+1)); else echo "  LOI: $3 (nhan '$1', mong '$2')"; bad=$((bad+1)); fi; }
chk "$(systemctl is-active tram-backend)" active "tram-backend dang chay"
chk "$(curl -s -m5 http://127.0.0.1:8000/api/health)" '{"ok":true,"mqtt":true}' "backend nhan MQTT bang user backend"
rc=0; mosquitto_pub -h 127.0.0.1 -t lab/test -m x >/dev/null 2>&1 || rc=$?
chk "$rc" 5 "an danh bi tu choi"
sub() { timeout 4 mosquitto_sub -h 127.0.0.1 -u backend -P "$PW_BE" -t "$1" -C 1 2>/dev/null || true; }
r=$(sub lab/cabB/env & sleep 1; mosquitto_pub -h 127.0.0.1 -u esp32 -P "$PW_ESP" -t lab/cabB/env -m '{"t":25,"rh":50}' -q 1; wait)
chk "$([ -n "$r" ] && echo co || echo khong)" co "esp32 duoc ghi lab/cabB/env"
r=$(sub lab/kioskA/cmd & sleep 1; mosquitto_pub -h 127.0.0.1 -u esp32 -P "$PW_ESP" -t lab/kioskA/cmd -m x -q 1; wait)
chk "$([ -n "$r" ] && echo co || echo khong)" khong "esp32 KHONG duoc ghi lab/kioskA/cmd (ACL chan)"
echo "$ok dat, $bad loi"

cat <<EOF

== Xong. Luu lai mot lan (khong gui vao chat, khong dua len Git):
   Mat khau MQTT cua user esp32 (dien vao firmware): $PW_ESP
   Mat khau backend nam trong /etc/tram/env
Con lai: dat MANAGER_PASSWORD_HASH (xem dong chu thich trong /etc/tram/env), roi: sudo systemctl restart tram-backend
EOF
[ "$bad" -eq 0 ]
