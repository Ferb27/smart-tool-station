# Hình 2: sơ đồ khối phần cứng (nguồn, Pi, một ESP32 và ngoại vi). Chạy: python khoi_phancung.py
from svgkit import Fig, GREY, DASH_WIFI, INK

f = Fig("khoi_phancung", 1000, 660)
PW = 4.4   # độ dày nét đường cấp nguồn


def block(x, y, w, h, title, sub=None, fill="#FFFFFF", sw=1.6, size=21):
    f.rect(x, y, w, h, fill=fill, sw=sw)
    if sub:
        f.lines(x + w / 2, y + h / 2 - 6, [(title, size, True, False), (sub, 18, False, False)], step=25)
    else:
        f.text(x + w / 2, y + h / 2 + 7, title, size, "middle", bold=True)


def periph(x, y, title, sub):
    f.rect(x, y, 180, 62, fill=GREY, sw=1.4)
    f.text(x + 90, y + 26, title, 19, "middle", bold=True)
    f.text(x + 90, y + 50, sub, 17, "middle", mono=True)


# ---- hàng nguồn ----
block(230, 22, 200, 70, "Củ sạc 65 W", "USB-C → 5 V, domino", fill=GREY, size=19)
block(700, 22, 240, 70, "Adapter USB-C", "5,1 V – 3 A cho Pi 4", fill=GREY, size=19)
f.line(330, 92, 330, 168, sw=PW, end=True)
f.text(344, 140, "5 V", 18, mono=True)
f.line(820, 92, 820, 168, sw=PW, end=True)
f.text(834, 140, "5,1 V", 18, mono=True)

# ---- ESP32 và Pi ----
block(20, 168, 620, 92, "ESP32 DevKit (một board)", "điều khiển quầy trả và hộp chứa đồ", sw=2.2)
block(700, 168, 240, 92, "Raspberry Pi 4", "gateway · AI · CSDL", sw=2.6)
f.line(640, 214, 700, 214, sw=2.0, dash=DASH_WIFI, start=True, end=True)
f.text(670, 202, "Wi-Fi", 18, "middle", italic=True, halo=True)
f.text(670, 242, "MQTT", 17, "middle", mono=True)

# ---- ngoại vi của ESP32 (3 cột, 2 trục nối) ----
per = [("RFID RC522", "SPI"), ("LCD 16×2", "I²C · PCF8574"), ("Còi active", "GPIO · S8050"),
       ("HX711 + load cell", "khay · DOUT/SCK"), ("Đèn khay", "GPIO · S8050"), ("Nút báo hỏng", "GPIO · ngắt"),
       ("HX711 + load cell", "hộp · DOUT/SCK"), ("Servo SG90", "PWM 50 Hz (LEDC)"), ("LED đỏ + xanh", "GPIO · 330 Ω"),
       ("DHT11", "1-wire · GPIO 14"), None, None]
f.line(330, 260, 330, 272, sw=2.0)
f.line(220, 272, 440, 272, sw=2.0)
f.line(220, 272, 220, 547, sw=2.0)
f.line(440, 272, 440, 475, sw=2.0)
for i, it in enumerate(per):
    if not it:
        continue
    row, col = i // 3, i % 3
    x, y = 20 + col * 220, 300 + row * 72
    periph(x, y, *it)
    if col == 0:
        f.line(200, y + 31, 220, y + 31, sw=1.8)
    elif col == 1:
        f.line(220, y + 31, 240, y + 31, sw=1.8)
    else:
        f.line(440, y + 31, 460, y + 31, sw=1.8)

# ---- ngoại vi Pi ----
block(700, 316, 205, 62, "Điện thoại camera", "Wi-Fi · HTTP", fill=GREY, size=20)
f.line(785, 260, 785, 316, sw=2.0, dash=DASH_WIFI, start=True, end=True)
f.text(799, 294, "JPEG", 18, mono=True, halo=True)
block(700, 438, 240, 62, "USB flash", "sao lưu mỗi ngày", fill=GREY)
f.line(920, 260, 920, 438, sw=2.0, end=True)
f.text(908, 418, "sqlite3 .backup", 17, "end", mono=True, halo=True)

f.legend_h(20, 626, [("line", DASH_WIFI, 2.0, "Không dây (Wi-Fi 802.11n)"), ("line", None, 2.0, "Tín hiệu"),
                     ("line", None, PW, "Cấp nguồn"), ("box", GREY, "Thiết bị ngoài")])
f.save()
