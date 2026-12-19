# Sơ đồ bố trí quầy, hộp trên formex 5 mm, mạch 100 x 120 gắn ngoài lưng hộp. Xuất docs/BoTriFormex.pdf bằng Inkscape.
# Chạy: python formex.py [đường_dẫn_pdf_ra]
import os, subprocess, sys

INKSCAPE = r"D:\tool\Inkscape\bin\inkscape.com"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(HERE, "..", "..", "docs", "BoTriFormex.pdf"))
W, H = 1123, 794
o = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % (W, H, W, H),
     '<rect width="%d" height="%d" fill="#fff"/>' % (W, H)]
F = "Arial, Helvetica, sans-serif"


def R(x, y, w, h, fill="#fff", st="#222", sw=1.2, dash=None, rx=2):
    d = ' stroke-dasharray="%s"' % dash if dash else ""
    o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%s" fill="%s" stroke="%s" stroke-width="%s"%s/>' % (x, y, w, h, rx, fill, st, sw, d))


def T(x, y, s, size=11, anchor="start", bold=False, fill="#111", rot=None):
    tr = ' transform="rotate(%s %.1f %.1f)"' % (rot, x, y) if rot is not None else ""
    s = s.replace("&", "&amp;")
    o.append('<text x="%.1f" y="%.1f" font-family="%s" font-size="%s" font-weight="%s" text-anchor="%s" fill="%s"%s>%s</text>' % (x, y, F, size, "bold" if bold else "normal", anchor, fill, tr, s))


def TL(x, y, s, size=8, anchor="start", bold=True):
    w = len(s) * size * 0.56 + 4
    x0 = x if anchor == "start" else (x - w if anchor == "end" else x - w / 2)
    o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="#fff" fill-opacity="0.85"/>' % (x0 - 1, y - size, w, size * 1.3))
    T(x, y, s, size, anchor, bold)


def L(x1, y1, x2, y2, sw=1.2, dash=None, st="#222"):
    d = ' stroke-dasharray="%s"' % dash if dash else ""
    o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="%s"%s/>' % (x1, y1, x2, y2, st, sw, d))


def C(cx, cy, r, fill="#fff", st="#222", sw=1.2):
    o.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s" stroke="%s" stroke-width="%s"/>' % (cx, cy, r, fill, st, sw))


def arrow(x1, y1, x2, y2):
    import math
    L(x1, y1, x2, y2)
    a = math.atan2(y2 - y1, x2 - x1)
    o.append('<polygon points="%.1f,%.1f %.1f,%.1f %.1f,%.1f" fill="#222"/>' % (x2, y2, x2 - 9 * math.cos(a - .4), y2 - 9 * math.sin(a - .4), x2 - 9 * math.cos(a + .4), y2 - 9 * math.sin(a + .4)))


T(24, 30, "Đề xuất bố trí trạm trên formex 5 mm (kích thước mm, đo linh kiện thật trước khi cắt)", 17, bold=True)

# ---------- 1. Quầy nhìn từ trên ----------
T(24, 58, "1. Quầy nhìn từ trên: 400 × 280, cao 70", 13, bold=True)
s = 0.82; ox, oy = 24, 72
mm = lambda x, y: (ox + x * s, oy + y * s)
R(ox, oy, 400 * s, 280 * s, "#fafafa", sw=1.4)
T(ox + 12, oy + 14, "mép sau", 10)
x, y = mm(165, 8); R(x, y, 55 * s, 36 * s, "#ccc"); T(x + 55 * s / 2, y + 22, "CỘT GIÁ", 10, "middle", True)
x, y = mm(20, 55); R(x, y, 240 * s, 180 * s, "#dbe9f5", sw=1.6)
T(x + 240 * s / 2, y + 40, "KHAY CÂN 240 × 180", 12, "middle", True)
T(x + 240 * s / 2, y + 56, "tấm rời trên load cell,", 10, "middle"); T(x + 240 * s / 2, y + 69, "một màu sáng", 10, "middle")
lx, ly = mm(90, 150); R(lx, ly, 90 * s, 12 * s, "#bbb", dash="4 3"); T(lx + 45 * s, ly + 32, "load cell khay (dưới khay)", 10, "middle")
ox2, oy2 = mm(300, 100); R(ox2, oy2, 30 * s, 16 * s, "#222"); T(ox2 + 15 * s, oy2 + 11, "OLED", 8, "middle", True, "#fff"); T(ox2 + 15 * s, oy2 + 30, "OLED 1.3\"", 9, "middle")
rx, ry = mm(285, 148); R(rx, ry, 55 * s, 40 * s, "#ffe3a8", sw=1.6); T(rx + 55 * s / 2, ry + 18, "RC522", 11, "middle", True); T(rx + 55 * s / 2, ry + 31, "“QUẸT THẺ”", 8, "middle")
bx, by = mm(315, 232); C(bx, by, 8 * s * 1.6, "#e44", "#a00"); T(bx, by + 24, "nút báo hỏng", 9, "middle")
T(ox + 140 * s, oy + 280 * s + 14, "MÉP TRƯỚC (người trả đứng)", 11, "middle", True)
T(ox + 6, oy + 280 * s + 30, "Dây RC522, OLED, nút, load cell khay luồn xuống đáy, đi ra lưng hộp bên phải.", 9)

# ---------- 2. Nhìn từ cạnh ----------
T(405, 58, "2. Nhìn từ cạnh", 13, bold=True)
R(405, 340, 330, 52, "#eee"); T(570, 372, "quầy formex (cao 70)", 11, "middle", True)
R(420, 90, 14, 250, "#aaa"); R(434, 90, 110, 9, "#bbb"); R(470, 100, 60, 7, "#333"); R(535, 100, 26, 6, "#fc3", "#a80")
T(535, 82, "điện thoại (camera chúc xuống) + đèn khay", 10, "middle")
L(500, 107, 555, 322, dash="3 4"); L(500, 107, 640, 322, dash="3 4")
R(540, 322, 140, 5, "#fff"); R(560, 327, 100, 10, "#999"); R(560, 337, 100, 5, "#666")
T(692, 328, "khay", 9); T(666, 350, "load cell + 2 đệm", 9)
arrow(728, 100, 728, 320); T(744, 215, "khoảng 300", 10, "middle", True, rot=90)
T(570, 410, "SAU: tháo được, lỗ cho dây ra mạch ở lưng hộp", 9, "middle"); T(715, 410, "TRƯỚC", 9, "middle", True)

# ---------- 3. Hộp chứa đồ, nhìn từ trên ----------
T(24, 380, "3. Hộp chứa đồ nhìn từ trên (mở nắp): 280 × 210 × 120", 12, bold=True)
sb = 0.95; hx0, hy0 = 40, 425
R(hx0 + 30, hy0 - 24, 205, 18, "#d7f0d7", "#2a2", 1.4, "5 3"); T(hx0 + 132, hy0 - 11, "MẠCH 100 × 120, ngoài lưng hộp (xem 4 và 5)", 9, "middle", True, "#161")
R(hx0, hy0, 280 * sb, 210 * sb, "#fbf8ee", sw=1.4)
R(hx0, hy0 - 3, 280 * sb, 4, "#c33", "#a00", 0.5); T(hx0 + 140 * sb, hy0 + 14, "bản lề nắp (mép sau), thành sau có lỗ luồn dây", 9, "middle")
R(hx0 + 14, hy0 + 26, 230 * sb, 150 * sb, "#dbe9f5", sw=1.4); T(hx0 + 14 + 115 * sb, hy0 + 48, "SÀN NỔI TRÊN load cell", 11, "middle", True); T(hx0 + 14 + 115 * sb, hy0 + 62, "dụng cụ đặt ở đây", 10, "middle")
R(hx0 + 150, hy0 + 72, 85, 90, "#eee"); T(hx0 + 192, hy0 + 108, "ngăn pin", 10, "middle", True); T(hx0 + 192, hy0 + 122, "5 viên", 9, "middle")
R(hx0 + 26, hy0 + 112, 70, 12, "#bbb", dash="4 3"); T(hx0 + 61, hy0 + 140, "load cell + HX711 hộp", 9, "middle"); T(hx0 + 61, hy0 + 152, "(dưới sàn)", 9, "middle")
R(hx0 + 120, hy0 + 190 * sb + 6, 44, 20, "#ddd"); T(hx0 + 142, hy0 + 190 * sb + 20, "SG90", 9, "middle")
C(hx0 + 50, hy0 + 190 * sb + 16, 5, "#e44", "#a00"); C(hx0 + 70, hy0 + 190 * sb + 16, 5, "#3b3", "#161"); T(hx0 + 60, hy0 + 190 * sb + 36, "LED", 9, "middle")
T(hx0 + 262 * sb, hy0 + 200 * sb, "DHT11 (thành phải)", 9, "end")
T(24, 660, "Servo, LED, DHT11 bắt vào thành hộp, không bắt vào sàn nổi.", 9)

# ---------- 4. Nhìn từ phía sau hộp ----------
T(405, 438, "4. Lưng hộp nhìn từ ngoài: thành sau 280 × 120", 12, bold=True)
sw_ = 0.9; wx, wy = 405, 452
R(wx, wy, 280 * sw_, 120 * sw_, "#fbf8ee", sw=1.4)
# mạch xoay ngang 120 x 100, USB lên trên
px0, py0 = wx + 20, wy + 5
R(px0, py0, 120 * sw_, 100 * sw_, "#d7f0d7", "#161", 1.4)
for cx_, cy_ in ((6, 6), (114, 6), (6, 94), (114, 94)): C(px0 + cx_ * sw_, py0 + cy_ * sw_, 2.5)
arrow(px0 + 78 * sw_, py0 - 2, px0 + 78 * sw_, py0 - 18); T(px0 + 83 * sw_, py0 - 6, "USB", 9)
T(px0 + 60 * sw_, py0 + 50 * sw_, "MẠCH (xoay 90°)", 10, "middle", True)
R(px0 + 130 * sw_, wy + 60 * sw_, 36, 14, "#fff", dash="3 2", sw=1); T(px0 + 130 * sw_ + 18, wy + 60 * sw_ + 10, "lỗ dây", 8, "middle")
T(wx + 280 * sw_ - 4, wy + 120 * sw_ - 6, "tay cầm / chân hộp", 8, "end")
T(wx, wy + 120 * sw_ + 14, "Mạch cách thành hộp 5–8 mm (4 trụ M3), cách mép nắp ≥ 10 mm.", 9)

# ---------- 5. Mạch nhìn từ phía linh kiện ----------
T(760, 58, "5. Mạch 100 × 120 (nhìn từ phía linh kiện, chưa xoay)", 13, bold=True)
S = 2.65; X0, Y0 = 770, 72
bxp = lambda x: X0 + x * S
byp = lambda y: Y0 + y * S
R(X0, Y0, 100 * S, 120 * S, "#d7f0d7", "#161", 1.6)
for cx_, cy_ in ((5, 5), (95, 5), (5, 115), (95, 115)): C(bxp(cx_), byp(cy_), 1.6 * S, "#fff")
R(bxp(36), byp(32), 52 * S, 33.5 * S, "#dbe9f5", sw=1.2); T(bxp(62), byp(48), "ESP32", 11, "middle", True); T(bxp(62), byp(53), "(cắm đế, USB bên phải)", 8, "middle")
R(bxp(25.5), byp(34), 10.8 * S, 29.4 * S, "#fdd", "#b00", 1, "4 3"); T(bxp(31), byp(50), "ĂNG-TEN", 8, "middle", rot=-90)
R(bxp(7.4), byp(2.8), 45.2 * S, 25 * S, "#eee", dash="4 3"); T(bxp(8.5), byp(25), "HX711 khay (cắm module)", 8, "start", True)


def hdr(label, x, y, n, orient, lx=0, ly=0, anchor="start"):
    dx, dy = {0: (0, 1), 90: (1, 0), 270: (-1, 0)}[orient]
    xs = [x + dx * 2.54 * i for i in range(n)]; ys = [y + dy * 2.54 * i for i in range(n)]
    R(bxp(min(xs) - 1.4), byp(min(ys) - 1.4), (max(xs) - min(xs) + 2.8) * S, (max(ys) - min(ys) + 2.8) * S, "#ffe3a8", "#a60", 1)
    TL(bxp(x) + lx, byp(y) + ly, label, 8, anchor)


hdr("RC522", 60.5, 3.0, 8, 0, -8, 26, "end")
hdr("OLED", 89.0, 4.0, 4, 0, -6, 9, "end")
hdr("LED xanh", 89.0, 16.0, 2, 270, -2, -9, "end")
hdr("LED đỏ", 89.0, 22.5, 2, 0, -8, 4, "end")
hdr("NÚT", 89.0, 29.0, 2, 0, -8, 4, "end")
hdr("HX HỘP", 53.0, 65.5, 4, 270, 8, 16, "end")
hdr("DHT11", 72.0, 70.0, 3, 270, 6, 16, "end")
hdr("SERVO", 75.0, 83.5, 3, 270, 8, 14, "end")
hdr("ĐÈN KHAY", 32.5, 72.5, 2, 90, -4, 14, "start")
R(bxp(78.5 - 2), byp(110.5 - 3), 11 * S, 7 * S, "#ffd0d0", "#a00", 1.2); T(bxp(84), byp(120) - 6, "NGUỒN 5V", 8, "middle", True)
C(bxp(41 + 3.8), byp(105.5 + 0), 6.3 * S, "#fff", "#222", 1); T(bxp(44.8), byp(105.5) + 3, "còi", 9, "middle")
C(bxp(13.5), byp(96), 5.3 * S, "#eee"); T(bxp(13.5), byp(96) + 3, "1000µ", 8, "middle")
C(bxp(92.5 - 2.5), byp(97), 5.3 * S, "#eee"); T(bxp(90), byp(97) + 3, "1000µ", 8, "middle")
T(bxp(50), byp(113), "R, tụ, diode, S8050 rải rác", 8, "middle")
T(X0 + 100 * S / 2, Y0 + 120 * S + 14, "Chữ trong ô vàng là đầu cắm; dây Dupont cái-cái 20 cm", 8, "middle")

# ---------- 6. Mặt cắt chỗ gắn ----------
o.append('<g transform="translate(0,36)">')
T(760, 400, "6. Mặt cắt chỗ gắn", 13, bold=True)
T(760, 418, "OLED: cửa 30 × 16, vát cạnh trên", 9)
R(760, 428, 150, 8, "#ddd"); R(810, 428, 50, 8, "#fff", "#fff", 0); R(808, 436, 54, 12, "#222"); T(835, 460, "4 vít M2 hoặc keo ở 4 góc", 8, "middle")
T(760, 478, "Nút bắt ốc (lỗ đúng cỡ ren, 12 hoặc 16)", 9)
R(760, 488, 150, 8, "#ddd"); R(815, 478 + 8, 40, 7, "#c33", "#a00"); R(820, 496, 30, 10, "#ccc"); T(835, 518, "đai ốc", 8, "middle")
T(760, 536, "Nút 4 chân: hàn lên mẫu tấm đồng, đỡ dưới", 9)
R(760, 546, 150, 8, "#ddd"); R(812, 540, 44, 6, "#c33", "#a00"); R(790, 554, 90, 5, "#c97"); T(835, 572, "nắp nút nhô 1–2 mm khỏi mặt formex", 8, "middle")

o.append("</g>")
# ---------- Ghi chú ----------
ny = 628; nx = 405
T(nx, ny, "Lắp sao cho cân đúng và dễ sửa", 13, bold=True)
notes = [
    "1. Khay và sàn nổi không chạm thành, dây hay ốc nằm (khe khoảng 3 mm).",
    "2. Cột giá điện thoại bắt vào đế, không bắt vào khay. Formex dễ võng: lót thanh gỗ hoặc nhôm trong cột và tay đỡ.",
    "3. RC522 dán dưới tấm mặt, mặt anten hướng lên, không có kim loại phía trên. Thử đọc thẻ qua đúng miếng formex trước khi dán chết.",
    "4. Mạch gắn NGOÀI lưng hộp chứa đồ, linh kiện quay ra ngoài, mặt đồng quay vào thành hộp, kê bằng 4 trụ M3 cao 5–8 mm.",
    "   Không dán trực tiếp. Xoay 90° để cổng USB hướng lên, nạp chương trình không cần mở hộp.",
    "5. Thành sau hộp khoét một lỗ luồn dây cạnh mạch; dây tới quầy đi qua lỗ ở thành bên, dán nhãn hai đầu.",
    "6. HX711 khay cắm thẳng trên mạch; HX711 hộp nằm trong hộp, nối đầu cắm HX HỘP bằng 4 sợi.",
    "7. Dây RC522: Dupont cái-cái 20 cm, 7 sợi (bỏ IRQ). Load cell 1 kg: hộp chỉ để món sắp mượn, sàn + đồ dưới 0,9 kg.",
    "8. Đáy hộp lưng tháo được bằng vít (đừng dán keo kín chỗ có mạch). Dựng khay + giá điện thoại + đèn TRƯỚC, vì ảnh huấn luyện chụp đúng vị trí đó.",
]
for i, t in enumerate(notes): T(nx, ny + 18 + i * 15, t, 10)
o.append("</svg>")
svg = os.path.join(os.environ.get("TEMP", "."), "BoTriFormex_tmp.svg")
open(svg, "w", encoding="utf-8").write("\n".join(o))
subprocess.run([INKSCAPE, svg, "--export-type=pdf", "--export-filename=" + OUT, "--export-text-to-path"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print("ok", OUT)
