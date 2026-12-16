# Hình bố trí linh kiện trên tấm đồng đục lỗ 9 x 15 cm (lưới 2,54 mm), tỉ lệ 1:1.
# Chạy: python perfboard_layout.py  ->  docs/BoTriTamDong.pdf (A4, in 100 %) và docs/images/botri_*.png
# Mọi vị trí tính theo LỖ (x: cột 0..29 từ trái, y: hàng 0..47 từ trên, nhìn từ MẶT LINH KIỆN). Cột 26..29 là A..D in lần thứ hai trên tấm, trong tài liệu ghi AA..AD.
# Kích thước module là số điển hình, CHƯA đo trên hàng thật (xem bảng GIẢ ĐỊNH trong trang 3);
# sửa các hằng số ở đầu file rồi chạy lại để sinh lại hình.
import math, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.abspath(os.path.join(HERE, "..", "docs"))
IMG = os.path.join(DOCS, "images")
INKSCAPE = r"D:\tool\Inkscape\bin\inkscape.com"
TMP = os.environ.get("PERF_TMP", os.path.join(os.environ.get("TEMP", HERE), "perfboard_tmp"))

# ---------------- tấm đồng ----------------
P = 2.54                      # bước lỗ (mm)
BW, BH = 90.0, 150.0          # kích thước tấm (mm)
NX, NY = 30, 48               # số lỗ ngang / dọc, ĐÃ ĐẾM trên tấm thật (ảnh 12/2026): cột in A..Z rồi A..D, hàng in 01 (dưới) .. 48 (trên)
MX = (BW - (NX - 1) * P) / 2  # lề từ mép tấm tới tâm lỗ đầu tiên (mm)
MY = (BH - (NY - 1) * P) / 2

# ---------------- kích thước module (mm), số điển hình ----------------
ESP_W, ESP_L = 28.0, 54.4     # ESP32 DevKit 38 chân (kiểu DevKitC / NodeMCU-32S): rộng, dài (số điển hình, CHƯA đo board thật)
ESP_ROW = 10                  # khoảng cách hai hàng chân (lỗ) = 25,4 mm (GIẢ ĐỊNH, đếm lại trên board thật)
ESP_TOP, ESP_BOT = 5.0, 3.7   # từ mép anten tới chân đầu, từ chân cuối tới mép USB (mm)
ESP_N = 19                    # số chân mỗi hàng (38 chân = 2 x 19)
HX_W, HX_L = 21.0, 38.0       # HX711: rộng, dài (ShillehTek ghi 38 x 21 mm)

# ---------------- tên lỗ ----------------
def col(x):
    return "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[x] if x < 26 else "A" + "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[x - 26]

def hole(x, y):
    return "%s%d" % (col(x), NY - y)      # tên hàng theo chữ in trên tấm: hàng 1 ở dưới, hàng 48 ở trên

def mm(x, y):
    return MX + x * P, MY + y * P

# ---------------- danh sách linh kiện ----------------
parts = {}     # id -> dict(kind, value, pins=[(label, x, y, net)], body=(x0,y0,x1,y1) lỗ, note)
order = []

def add(pid, kind, value, pins, body, note="", overlay=False):
    assert pid not in parts, pid
    parts[pid] = dict(kind=kind, value=value, pins=pins, body=body, note=note, overlay=overlay)
    order.append(pid)

def hdr_v(pid, x, y, labels, nets, value, note=""):
    pins = [(l, x, y + i, n) for i, (l, n) in enumerate(zip(labels, nets))]
    add(pid, "header", value, pins, (x - 0.5, y - 0.5, x + 0.5, y + len(labels) - 0.5), note)

def hdr_h(pid, x, y, labels, nets, value, note=""):
    pins = [(l, x + i, y, n) for i, (l, n) in enumerate(zip(labels, nets))]
    add(pid, "header", value, pins, (x - 0.5, y - 0.5, x + len(labels) - 0.5, y + 0.5), note)

# ---- ESP32 DevKit 38 chân, chân hàng trái x=XL, hàng phải x=XL+10, từ y=Y0 (USB ở dưới) ----
# Thứ tự theo pinout DevKitC V4 / NodeMCU-32S. SD2, SD3, CMD, SD1, SD0, CLK = GPIO9, 10, 11, 8, 7, 6 nối flash: KHÔNG DÙNG.
XL, Y0 = 11, 29
left = ["3V3", "EN", "VP/36", "VN/39", "34", "35", "32", "33", "25", "26", "27", "14", "12", "GND", "13", "SD2", "SD3", "CMD", "5V"]
right = ["GND", "23", "22", "TX0", "RX0", "21", "GND", "19", "18", "5", "17", "16", "4", "0", "2", "15", "SD1", "SD0", "CLK"]
assert len(left) == len(right) == ESP_N
lnet = {"34": "HXT_DT", "35": "HXB_DT", "32": "HXT_SCK", "33": "HXB_SCK", "25": "BUZ_CTRL", "26": "LAMP_CTRL",
        "27": "RC_RST", "14": "DHT_DATA", "13": "SERVO_SIG", "GND": "GND", "5V": "VIN5", "3V3": "V3"}
rnet = {"23": "SPI_MOSI", "22": "I2C_SCL3", "21": "I2C_SDA3", "19": "SPI_MISO", "18": "SPI_SCK", "5": "RC_SS",
        "17": "LEDG_CTRL", "16": "LEDR_CTRL", "4": "BTN"}
RGND_WIRED = 6    # ESP32 có 3 chân GND (trái 1, phải 2); chỉ nối chân GND trái và GND phải thứ 7 từ trên xuống
FLASH = {"SD2": 9, "SD3": 10, "CMD": 11, "SD1": 8, "SD0": 7, "CLK": 6}   # chân flash, ghi nhãn đỏ, không dùng
esp_pins = []
for i, l in enumerate(left):
    esp_pins.append(("L" + l, XL, Y0 + i, lnet.get(l)))
for i, l in enumerate(right):
    esp_pins.append(("R" + l, XL + ESP_ROW, Y0 + i, "GND" if (l == "GND" and i == RGND_WIRED) else rnet.get(l)))
xc = XL + ESP_ROW / 2
esp_body = (xc - ESP_W / 2 / P, Y0 - ESP_TOP / P, xc + ESP_W / 2 / P, Y0 + ESP_N - 1 + ESP_BOT / P)
add("U1", "esp32", "ESP32 DevKit 38 chân", esp_pins, esp_body,
    "Cắm vào 2 thanh header cái 1x19; đầu USB quay xuống mép dưới tấm (cách mép khoảng 11 mm); đầu anten để trống")
ANT = (esp_body[0] - 0.5, esp_body[1] - 1.0, esp_body[2] + 0.5, Y0 - 0.5)   # vùng cấm trên/dây quanh anten

# ---- HX711: module đặt gần load cell, nối vào header cái 1x4 trên tấm bằng dây Dupont đực-cái ----
def hx(pid, x, y, nets, label):
    hdr_h(pid, x, y, ["GND", "DT", "SCK", "VCC"], nets, "HX711 " + label,
          "Header cái 1x4; dây Dupont: đầu đực cắm vào header, đầu cái cắm vào chân GND-DT-SCK-VCC của module HX711")

hx("U3", 2, 10, ["GND", "HXT_DT", "HXT_SCK", "V3"], "khay")
hx("U5", 2, 21, ["GND", "HXB_DT", "HXB_SCK", "V3"], "hộp")

def cap_h(pid, x, y, n1, n2, value, kind="cap"):     # 2 chân cách 2 lỗ (5,08 mm), nằm ngang
    add(pid, kind, value, [("1", x, y, n1), ("2", x + 2, y, n2)], (x - 0.4, y - 0.8, x + 2.4, y + 0.8))

def cap_e(pid, x, y, nminus, nplus, value):          # tụ hóa nhỏ, 2 chân kề nhau (chân dài là +)
    add(pid, "elec", value, [("-", x, y, nminus), ("+", x + 1, y, nplus)], (x - 0.6, y - 1.0, x + 1.6, y + 1.0))

cap_h("C8", 2, 12, "GND", "V3", "100 nF")
cap_e("C14", 6, 12, "GND", "V3", "10 µF")
cap_h("C9", 2, 23, "GND", "V3", "100 nF")
cap_e("C15", 6, 23, "GND", "V3", "10 µF")

# ---- khối nguồn (góc dưới trái) ----
add("TB1", "domino", "Domino 2 chân 5,08 mm: NGUỒN VÀO",
    [("GND", 1, 47, "GND"), ("5V", 3, 47, "V5IN")], (-0.1, 45.3, 4.1, 48.7),
    "Dây đen jack USB-C vào GND, dây đỏ vào 5V")
add("F1", "polyfuse", "Polyfuse 2 A (JK30-200)",
    [("1", 5, 47, "V5IN"), ("2", 7, 47, "V5")], (4.3, 42.8, 8.1, 47.6), "Không phân cực")
add("D1", "diode", "1N5819 (VIN ESP32)",
    [("A", 9, 43, "V5"), ("K", 9, 47, "VIN5")], (8.5, 42.6, 9.5, 47.4), "Vạch bạc ở phía catot (K), nối về VIN")
add("C5", "cap_v", "100 nF (VIN)", [("1", 7, 41, "VIN5"), ("2", 7, 39, "GND")], (6.4, 38.4, 7.6, 41.6))
add("C1", "elec_big", "1000 µF 16 V (servo)", [("+", 3, 43, "V5"), ("-", 1, 43, "GND")], (-0.1, 40.6, 4.1, 44.9),
    "Phân cực: chân ngắn (vạch) là âm; đặt sát JSERVO")
add("C3", "elec_big", "1000 µF 16 V (thanh 5 V)", [("+", 26, 25, "V5"), ("-", 24, 25, "GND")], (22.9, 21.8, 27.1, 26.1),
    "Phân cực: chân ngắn (vạch) là âm")

# ---- cụm còi (Q1) và đèn khay (Q2) ----
def tr(pid, x, y, nets, value, note):
    add(pid, "to92", value, [("E", x, y, nets[0]), ("B", x + 1, y, nets[1]), ("C", x + 2, y, nets[2])],
        (x - 0.5, y - 1.0, x + 2.5, y + 0.9), note)

def res_h(pid, x, y, n1, n2, value):
    add(pid, "res", value, [("1", x, y, n1), ("2", x + 4, y, n2)], (x - 0.3, y - 0.6, x + 4.3, y + 0.6))

TRNOTE = "TO-92: dò chân E-B-C bằng VOM (thang thông mạch/diode) trước khi hàn, không tin ký hiệu KiCad"
tr("Q1", 3, 29, ["GND", "Q1B", "BUZ_NEG"], "S8050 (còi)", TRNOTE)
res_h("R3", 5, 31, "Q1B", "BUZ_CTRL", "1 kΩ")
add("D2", "diode", "1N5819 (dập xung còi)", [("A", 4, 27, "BUZ_NEG"), ("K", 8, 27, "V5")], (3.5, 26.4, 8.5, 27.6),
    "Catot (vạch bạc) về +5 V; hàn ngược sẽ chập nguồn khi còi kêu")
tr("Q2", 3, 33, ["GND", "Q2B", "LAMP_NEG"], "S8050 (đèn khay)", TRNOTE)
res_h("R4", 5, 35, "Q2B", "LAMP_CTRL", "470 Ω")

# ---- đầu nối ra ngoài, cạnh trái (header cái 1xN, dây Dupont đực-cái) ----
hdr_v("JBUZ", 1, 29, ["+5V", "-"], ["V5", "BUZ_NEG"], "Còi 5 V active", "Chân + còi vào +5V")
hdr_v("JLAMP", 1, 33, ["+5V", "-"], ["V5", "LAMP_NEG"], "Thanh đèn khay (6 LED + 6 điện trở 100 Ω)", "R5-R10 hàn cùng LED trên thanh đèn")
hdr_v("JSERVO", 1, 37, ["GND", "5V", "SIG"], ["GND", "V5", "SERVO_SIG"], "Servo SG90", "Dây nâu GND, đỏ 5V, cam tín hiệu")
hdr_v("JDHT", 1, 3, ["DATA", "VCC", "GND"], ["DHT_DATA", "V3", "GND"], "DHT11 module 3 chân",
      "Thứ tự S, +, - theo nhãn trên module (đã xác nhận)")

# ---- cụm phía trên ----
# BSS138 (đổi mức I2C 3,3 V <-> 5 V): hàng LV (3,3 V) ở dưới, hàng HV (5 V) ở trên, hai hàng cách nhau 5 lỗ
add("U4", "bss138", "Module chuyển mức 4 kênh (BSS138)",
    [("HV", 14, 8, "V5"), ("B1", 15, 8, "I2C_SDA5"), ("B2", 16, 8, "I2C_SCL5"), ("B3", 17, 8, None), ("B4", 18, 8, None), ("GND", 19, 8, "GND"),
     ("LV", 14, 13, "V3"), ("A1", 15, 13, "I2C_SDA3"), ("A2", 16, 13, "I2C_SCL3"), ("A3", 17, 13, None), ("A4", 18, 13, None), ("GND", 19, 13, "GND")],
    (13.2, 6.4, 19.8, 14.6), "2 header cái 1x6; thứ tự chân theo chữ in trên module (HV B1..B4 GND / LV A1..A4 GND)", overlay=True)
hdr_v("JLCD", 24, 8, ["GND", "5V", "SCL", "SDA"], ["GND", "V5", "I2C_SCL5", "I2C_SDA5"], "LCD 1602 + PCF8574",
      "Thứ tự GND-VCC-SCL-SDA theo nhãn trên mạch I2C của LCD (đã xác nhận)")
cap_h("C13", 10, 13, "V3", "GND", "100 nF (LV)")
cap_h("C4", 10, 8, "V5", "GND", "100 nF (HV)")
cap_h("C10", 26, 8, "V5", "GND", "100 nF (LCD)")
cap_h("C11", 5, 5, "V3", "GND", "100 nF (DHT)")

# RC522 và các đầu nối phía phải dưới
hdr_v("JRC522", 28, 30, ["SDA", "SCK", "MOSI", "MISO", "IRQ", "GND", "RST", "3V3"],
      ["RC_SS", "SPI_SCK", "SPI_MOSI", "SPI_MISO", None, "GND", "RC_RST", "V3"], "RC522 RFID",
      "Thứ tự theo nhãn module: SDA SCK MOSI MISO IRQ GND RST 3.3V")
hdr_v("JBTN", 28, 40, ["BTN", "GND"], ["BTN", "GND"], "Nút báo hỏng", "Kéo lên nội của ESP32, nút nối GPIO4 xuống GND")
hdr_v("JLEDR", 28, 43, ["CTRL", "GND"], ["LEDR_CTRL", "GND"], "LED đỏ (khóa) + R 330 Ω", "Điện trở 330 Ω hàn nối tiếp ở đầu LED, dây dài đi tới LED")
hdr_v("JLEDG", 28, 46, ["CTRL", "GND"], ["LEDG_CTRL", "GND"], "LED xanh (mở) + R 330 Ω", "Điện trở 330 Ω hàn nối tiếp ở đầu LED")

cap_h("C6", 7, 29, "V3", "GND", "100 nF (3V3 ESP)")
cap_h("C7", 24, 38, "V3", "GND", "100 nF (RC522)")
cap_h("C12", 7, 33, "V5", "GND", "100 nF (còi, đèn)")
cap_h("C2", 3, 38, "V5", "GND", "100 nF (servo)")


# =====================================================================
# KIỂM TRA TỰ ĐỘNG
# =====================================================================
def rect_hit(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]

def seg_hit_rect(p, q, r, steps=60):
    for i in range(steps + 1):
        t = i / steps
        x, y = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
        if r[0] < x < r[2] and r[1] < y < r[3]:
            return True
    return False

ANT = (esp_body[0] - 0.5, esp_body[1] - 1.0, esp_body[2] + 0.5, Y0 - 0.5)

def all_pads():
    out = []
    for pid in order:
        for (l, x, y, n) in parts[pid]["pins"]:
            out.append((pid, l, x, y, n))
    return out

def check_layout():
    errs = []
    seen = {}
    for pid, l, x, y, n in all_pads():
        if not (0 <= x <= NX - 1 and 0 <= y <= NY - 1):
            errs.append("%s.%s ngoài tấm (%d,%d)" % (pid, l, x, y))
        k = (x, y)
        if k in seen:
            errs.append("trùng lỗ %s: %s.%s và %s.%s" % (hole(x, y), seen[k][0], seen[k][1], pid, l))
        seen[k] = (pid, l)
        if pid != "U1" and n is not None and ANT[0] < x < ANT[2] and ANT[1] < y < ANT[3]:
            errs.append("%s.%s nằm trong vùng anten" % (pid, l))
    ids = list(order)
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            a, b = parts[ids[i]], parts[ids[j]]
            if rect_hit(a["body"], b["body"]):
                errs.append("thân %s chồng thân %s" % (ids[i], ids[j]))
    for pid in ids:
        b = parts[pid]["body"]
        if pid != "U1" and rect_hit(b, ANT):
            errs.append("thân %s chạm vùng anten" % pid)
        bx0, by0 = mm(b[0], b[1])
        bx1, by1 = mm(b[2], b[3])
        if pid != "U1" and (bx0 < -1 or by0 < -1 or bx1 > BW + 1 or by1 > BH + 1):
            errs.append("thân %s vượt mép tấm" % pid)
    return errs

# =====================================================================
# ĐI DÂY (mặt dưới): mỗi mạng nối bằng cây khung nhỏ nhất, dây thẳng điểm-điểm
# =====================================================================
NETCOL = {"GND": "#111111", "V5": "#E53935", "V5IN": "#7B0000", "VIN5": "#FF9800", "V3": "#2E7D32"}
SIGCOL = ["#1565C0", "#2E7D32", "#6A1B9A", "#00838F", "#AD1457", "#4E342E", "#827717", "#0277BD", "#558B2F",
          "#C62828", "#283593", "#00695C", "#EF6C00", "#5D4037", "#3949AB", "#7B1FA2"]

def net_pads():
    nets = {}
    for pid, l, x, y, n in all_pads():
        if n:
            nets.setdefault(n, []).append((pid, l, x, y))
    return nets

def mst_edges(pads):
    """Cây khung nhỏ nhất theo khoảng cách Manhattan: [(padA, padB)], mỗi cạnh là một sợi dây."""
    if len(pads) < 2:
        return []
    inside, rest, out = [pads[0]], list(pads[1:]), []
    while rest:
        d, a, b = min((abs(a[2] - b[2]) + abs(a[3] - b[3]), a, b) for a in inside for b in rest)
        rest.remove(b)
        inside.append(b)
        out.append((a, b))
    return out

BEND, OVL_OTHER, OVL_SAME, X_PEN, PAD_PEN, PAD_UNUSED = 2.5, 14.0, 5.0, 2.25, 150.0, 6.0
DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))

def in_ant(x, y):
    return ANT[0] < x < ANT[2] and ANT[1] < y < ANT[3]

def astar(net, a, b, padnet, edge_use, node_use):
    """Đường dây nắn thẳng theo hàng/cột lỗ, góc vuông, tránh anten và các mối hàn mạng khác."""
    import heapq
    s, g = (a[2], a[3]), (b[2], b[3])
    h = lambda x, y: abs(x - g[0]) + abs(y - g[1])
    pq = [(h(*s), 0.0, s[0], s[1], 4)]
    best = {(s[0], s[1], 4): 0.0}
    prev = {}
    while pq:
        f, c, x, y, d = heapq.heappop(pq)
        if (x, y) == g:
            pts, k = [], (x, y, d)
            while k in prev:
                pts.append((k[0], k[1]))
                k = prev[k]
            pts.append(s)
            pts.reverse()
            out = [pts[0]]
            for i in range(1, len(pts) - 1):      # chỉ giữ các điểm gập
                if (pts[i][0] - out[-1][0]) * (pts[i + 1][1] - pts[i][1]) != (pts[i][1] - out[-1][1]) * (pts[i + 1][0] - pts[i][0]):
                    out.append(pts[i])
            out.append(pts[-1])
            return out
        if c > best.get((x, y, d), 1e18):
            continue
        for nd, (dx, dy) in enumerate(DIRS):
            nx, ny = x + dx, y + dy
            if not (0 <= nx < NX and 0 <= ny < NY) or in_ant(nx, ny):
                continue
            w = 1.0 + (BEND if d != 4 and d != nd else 0.0)
            if (nx, ny) != g:
                pn = padnet.get((nx, ny))
                if pn is not None and pn != net:
                    w += PAD_UNUSED if pn.startswith("#") else PAD_PEN
                for on, cnt in node_use.get((nx, ny), ()):
                    w += X_PEN if on != net else 0.0
            ek = ((x, y), (nx, ny)) if (x, y) < (nx, ny) else ((nx, ny), (x, y))
            for on in edge_use.get(ek, ()):
                w += OVL_SAME if on == net else OVL_OTHER
            nc = c + w
            k = (nx, ny, nd)
            if nc < best.get(k, 1e18):
                best[k] = nc
                prev[k] = (x, y, d)
                heapq.heappush(pq, (nc + h(nx, ny), nc, nx, ny, nd))
    return [s, g]     # không tìm được đường (không xảy ra); check_wires sẽ báo

def _cells(pl, b):
    """Các cạnh lưới và các nút (trừ nút đích) mà một đường dây đi qua."""
    es, ns = [], []
    for (x0, y0), (x1, y1) in zip(pl, pl[1:]):
        sx, sy = (x1 > x0) - (x1 < x0), (y1 > y0) - (y1 < y0)
        x, y = x0, y0
        while (x, y) != (x1, y1):
            nx, ny = x + sx, y + sy
            es.append(((x, y), (nx, ny)) if (x, y) < (nx, ny) else ((nx, ny), (x, y)))
            x, y = nx, ny
            if (x, y) != (b[2], b[3]):
                ns.append((x, y))
    return es, ns

def _add(w, edge_use, node_use):
    es, ns = _cells(w[3], w[2])
    for e in es:
        edge_use.setdefault(e, []).append(w[0])
    for n in ns:
        node_use.setdefault(n, []).append((w[0], 1))

def _del(w, edge_use, node_use):
    es, ns = _cells(w[3], w[2])
    for e in es:
        edge_use[e].remove(w[0])
    for n in ns:
        node_use[n].remove((w[0], 1))

def route_set(order, padnet, rounds=3, seed=0):
    import random
    edge_use, node_use, res = {}, {}, []
    for net, a, b in order:
        w = (net, a, b, astar(net, a, b, padnet, edge_use, node_use))
        res.append(w)
        _add(w, edge_use, node_use)
    rng = random.Random(seed)
    for _ in range(rounds):          # gỡ từng dây ra rồi đi lại, bỏ các đường vòng thừa
        for k in rng.sample(range(len(res)), len(res)):
            _del(res[k], edge_use, node_use)
            net, a, b, _old = res[k]
            res[k] = (net, a, b, astar(net, a, b, padnet, edge_use, node_use))
            _add(res[k], edge_use, node_use)
    return res

def score_wires(res, padnet):
    sc = 0.0
    nodes, edges = {}, {}
    for net, a, b, pl in res:
        for (x0, y0), (x1, y1) in zip(pl, pl[1:]):
            sc += abs(x1 - x0) + abs(y1 - y0)
            sx, sy = (x1 > x0) - (x1 < x0), (y1 > y0) - (y1 < y0)
            x, y = x0, y0
            while (x, y) != (x1, y1):
                nx, ny = x + sx, y + sy
                ek = ((x, y), (nx, ny)) if (x, y) < (nx, ny) else ((nx, ny), (x, y))
                edges.setdefault(ek, []).append(net)
                x, y = nx, ny
                if (x, y) != (b[2], b[3]):
                    nodes.setdefault((x, y), []).append(net)
        sc += BEND * (len(pl) - 2)
    for ek, l in edges.items():
        sc += 80 * (len(l) - 1)
    for k, l in nodes.items():
        if len(set(l)) > 1:
            sc += 8 * (len(set(l)) - 1)
        pn = padnet.get(k)
        if pn is not None and any(n != pn for n in l):
            sc += 10 if pn.startswith("#") else 300
    return sc

_wire_cache = []
def build_wires(tries=40):
    if _wire_cache:
        return _wire_cache[0]
    import random
    padnet = {(x, y): (n or "#%s.%s" % (pid, l)) for pid, l, x, y, n in all_pads()}   # chân không dùng cũng là mối hàn cần tránh
    edges = []
    for n, pads in sorted(net_pads().items()):
        for a, b in mst_edges(list(pads)):
            edges.append((n, a, b))
    ln = lambda e: abs(e[1][2] - e[2][2]) + abs(e[1][3] - e[2][3])
    best = None
    for t in range(tries):
        order = list(edges)
        pw = lambda e: e[0] in NETCOL
        if t % 6 == 0:
            order.sort(key=lambda e: (pw(e), ln(e)))
        elif t % 6 == 1:
            order.sort(key=lambda e: (pw(e), -ln(e)))
        elif t % 6 == 2:
            order.sort(key=lambda e: (not pw(e), ln(e)))
        else:
            random.Random(t).shuffle(order)
            if t % 2:
                order.sort(key=lambda e: pw(e))
        res = route_set(order, padnet, 3, t)
        sc = score_wires(res, padnet)
        if best is None or sc < best[0]:
            best = (sc, res)
    out = sorted(best[1], key=lambda w: (w[0], w[1][2:4], w[2][2:4]))
    _wire_cache.append(out)
    return out

def check_wires(wires):
    errs = []
    for n, a, b, pl in wires:
        for i in range(len(pl) - 1):
            if seg_hit_rect(pl[i], pl[i + 1], ANT):
                errs.append("dây %s %s.%s -> %s.%s xuyên vùng anten" % (n, a[0], a[1], b[0], b[1]))
    # kết nối: mọi pad cùng mạng phải nằm trong một thành phần
    for n, pads in net_pads().items():
        par = {p[:2]: p[:2] for p in pads}
        def f(u):
            while par[u] != u:
                par[u] = par[par[u]]
                u = par[u]
            return u
        for n2, a, b, pl in wires:
            if n2 == n:
                par[f(a[:2])] = f(b[:2])
        roots = {f(p[:2]) for p in pads}
        if len(roots) > 1:
            errs.append("mạng %s chưa nối hết" % n)
    return errs

def _hsv(h, s_, v_):
    import colorsys
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s_, v_)
    return "#%02X%02X%02X" % (int(r * 255), int(g * 255), int(b * 255))

_cache = {}
def netcolor(n, names=None):
    if n in NETCOL:
        return NETCOL[n]
    if n not in _cache:
        k = len(_cache)
        _cache[n] = _hsv(0.07 + k * 0.382, 0.85, 0.55 + 0.25 * (k % 2))
    return _cache[n]


# =====================================================================
# VẼ SVG (đơn vị mm, trang A4 dọc)
# =====================================================================
FONT = "Arial, Helvetica, sans-serif"
BX0, BY0 = 16.0, 34.0          # góc trên trái của tấm trên trang

def esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

class Page:
    def __init__(self, title, sub=""):
        self.fsm = 1.0
        self.nclip = 0
        self.defs = []
        self.o = ['<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm" viewBox="0 0 210 297">',
                  '<rect width="210" height="297" fill="#FFFFFF"/>',
                  '<defs><pattern id="hat" width="1.6" height="1.6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
                  '<line x1="0" y1="0" x2="0" y2="1.6" stroke="#C62828" stroke-width="0.35"/></pattern></defs>']
        self.text(12, 11, title, 6, bold=True)
        if sub:
            self.text(12, 17, sub, 3.0)

    def rect(self, x, y, w, h, fill="none", stroke="#000", sw=0.25, rx=0, dash=None, op=None):
        d = ' stroke-dasharray="%s"' % dash if dash else ""
        o = ' fill-opacity="%s"' % op if op is not None else ""
        self.o.append('<rect x="%.3f" y="%.3f" width="%.3f" height="%.3f" rx="%s" fill="%s"%s stroke="%s" stroke-width="%s"%s/>'
                      % (x, y, w, h, rx, fill, o, stroke, sw, d))

    def circ(self, x, y, r, fill="none", stroke="none", sw=0.2):
        self.o.append('<circle cx="%.3f" cy="%.3f" r="%s" fill="%s" stroke="%s" stroke-width="%s"/>' % (x, y, r, fill, stroke, sw))

    def line(self, x1, y1, x2, y2, stroke="#000", sw=0.25, dash=None):
        d = ' stroke-dasharray="%s"' % dash if dash else ""
        self.o.append('<line x1="%.3f" y1="%.3f" x2="%.3f" y2="%.3f" stroke="%s" stroke-width="%s"%s/>' % (x1, y1, x2, y2, stroke, sw, d))

    def poly(self, pts, stroke, sw):
        self.o.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round"/>'
                      % (" ".join("%.3f,%.3f" % p for p in pts), stroke, sw))

    def text(self, x, y, t, size=2.2, anchor="start", bold=False, fill="#000", rot=None, italic=False, halo=False):
        size = size * self.fsm
        tr = ' transform="rotate(%s %.3f %.3f)"' % (rot, x, y) if rot is not None else ""
        hs = ' stroke="#FFFFFF" stroke-width="%.2f" stroke-linejoin="round" paint-order="stroke"' % (size * 0.32) if halo else ""
        self.o.append('<text x="%.3f" y="%.3f" font-family="%s" font-size="%s" font-weight="%s" font-style="%s" text-anchor="%s" fill="%s"%s%s>%s</text>'
                      % (x, y, FONT, size, "bold" if bold else "normal", "italic" if italic else "normal", anchor, fill, hs, tr, esc(t)))

    def zoom_begin(self):
        self._n0 = len(self.o)

    def zoom_end(self, rx, ry, rw, rh, z, ox=12.0, oy=24.0):
        """Phóng to vùng (rx,ry,rw,rh) (mm trang, tỉ lệ 1:1) lên z lần, đặt tại (ox,oy)."""
        items = self.o[self._n0:]
        del self.o[self._n0:]
        self.nclip += 1
        cid = "clip%d" % self.nclip
        self.defs.append('<clipPath id="%s"><rect x="%.3f" y="%.3f" width="%.3f" height="%.3f"/></clipPath>' % (cid, ox, oy, rw * z, rh * z))
        self.o.append('<g clip-path="url(#%s)"><g transform="translate(%.3f %.3f) scale(%s)">' % (cid, ox - z * rx, oy - z * ry, z))
        self.o.extend(items)
        self.o.append('</g></g>')
        self.rect(ox, oy, rw * z, rh * z, fill="none", stroke="#000", sw=0.4)

    def save(self, path):
        body = list(self.o)
        if self.defs:
            body.insert(2, "<defs>" + "".join(self.defs) + "</defs>")
        open(path, "w", encoding="utf-8").write("\n".join(body + ["</svg>"]))

def hole_label(x):
    return col(x)

class View:
    """Chuyển lỗ -> toạ độ trang. mirror=True là nhìn từ mặt dưới (lật ngang)."""
    def __init__(self, mirror):
        self.mirror = mirror

    def xy(self, x, y):
        mx, my = mm(x, y)
        if self.mirror:
            mx = BW - mx
        return BX0 + mx, BY0 + my

    def rect(self, b):
        x0, y0 = self.xy(b[0], b[1])
        x1, y1 = self.xy(b[2], b[3])
        return min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0)

def draw_board(pg, v):
    pg.rect(BX0, BY0, BW, BH, fill="#FBF3D5", stroke="#000", sw=0.5, rx=1.2)
    for yy in range(NY):
        for xx in range(NX):
            cx, cy = v.xy(xx, yy)
            pg.circ(cx, cy, 1.0, fill="#EAD9A0", stroke="#C9B26B", sw=0.12)
            pg.circ(cx, cy, 0.42, fill="#FFFFFF", stroke="#8A8A8A", sw=0.08)
    for xx in range(NX):
        cx, _ = v.xy(xx, 0)
        fs = 1.9 if xx < 26 else 1.35
        pg.text(cx, BY0 - 1.6, hole_label(xx), fs, "middle")
        pg.text(cx, BY0 + BH + 3.4, hole_label(xx), fs, "middle")
    for yy in range(NY):
        _, cy = v.xy(0, yy)
        for sx, anc in ((BX0 - 1.8, "end"), (BX0 + BW + 1.8, "start")):
            pg.text(sx, cy + 0.65, "%02d" % (NY - yy), 1.9, anc)
    # thước 100 mm để kiểm tra tỉ lệ in
    pg.line(BX0, BY0 + BH + 8.5, BX0 + 100.0, BY0 + BH + 8.5, "#000", 0.4)
    for k in range(0, 101, 10):
        pg.line(BX0 + k, BY0 + BH + 7.6, BX0 + k, BY0 + BH + 9.4, "#000", 0.3)
    pg.text(BX0, BY0 + BH + 13.2, "Thước 100 mm: đo phải đúng 100 mm.", 2.4)
    pg.text(BX0, BY0 + BH + 16.8, "In khổ A4, tỉ lệ 100 % (Actual size), không chọn Fit to page.", 2.4)

def draw_ant(pg, v, label=True):
    x, y, w, h = v.rect(ANT)
    pg.rect(x, y, w, h, fill="url(#hat)", stroke="#C62828", sw=0.3, dash="1.2 0.8")
    if label:
        pg.text(x + w / 2, y + h / 2 + 0.8, "KHÔNG hàn / đi dây", 1.7, "middle", fill="#C62828", bold=True)

def label_side(pid):
    return "r" if parts[pid]["pins"][0][1] < 17 else "l"

def draw_parts_top(pg, v):
    for pid in order:
        pt = parts[pid]
        k = pt["kind"]
        x, y, w, h = v.rect(pt["body"])
        pins = pt["pins"]
        if k == "esp32":
            pg.rect(x, y, w, h, fill="#DCE9F5", stroke="#1F4E79", sw=0.5, rx=1.0, op=0.55)
            ux, uy = x + w / 2 - 4.0, y + h - 0.4
            pg.rect(ux, uy - 4.5, 8.0, 6.0, fill="#B0B0B0", stroke="#333", sw=0.3)
            pg.text(x + w / 2, uy + 6.6, "cổng USB (quay xuống mép dưới)", 1.8, "middle", fill="#1F4E79")
            pg.text(x + w / 2, y + 4.0, "anten", 2.0, "middle", fill="#1F4E79", italic=True)
            pg.text(x + w / 2, y + 17.0, "ESP32", 3.4, "middle", fill="#1F4E79", bold=True)
            pg.text(x + w / 2, y + 20.5, "38 chân", 2.4, "middle", fill="#1F4E79")
            pg.text(x + w / 2, y + 24.0, "ô đỏ = flash", 1.7, "middle", fill="#C62828")
            for (l, hx_, hy_, n) in pins:
                cx, cy = v.xy(hx_, hy_)
                left_side = hx_ == XL
                inward = (1.4 if left_side else -1.4) * (-1 if v.mirror else 1)
                anc = "start" if inward > 0 else "end"
                pg.rect(cx - 1.1, cy - 1.1, 2.2, 2.2, fill="#FFCDD2" if l[1:] in FLASH else "#FFFFFF", stroke="#111", sw=0.3)
                pg.text(cx + inward, cy + 0.6, l[1:], 1.7, anc, bold=bool(n))
            continue
        if k == "hx711":
            pg.rect(x, y, w, h, fill="#D8EFD3", stroke="#2E7D32", sw=0.5, rx=0.8, op=0.7)
            pg.text(x + w / 2, y + 5.0, pt["value"], 2.6, "middle", fill="#1B5E20", bold=True)
            pg.text(x + w / 2, y + 9.0, "dây load cell hướng lên", 1.9, "middle", fill="#1B5E20")
            pg.text(x + w / 2, y + 12.0, "E+ E- A- A+", 1.9, "middle", fill="#1B5E20")
            for (l, hx_, hy_, n) in pins:
                cx, cy = v.xy(hx_, hy_)
                pg.rect(cx - 1.1, cy - 1.1, 2.2, 2.2, fill="#FFFFFF", stroke="#111", sw=0.3)
                pg.text(cx, cy - 1.9, l, 1.4, "middle", fill="#1B5E20")
            continue
        if k == "bss138":
            pg.rect(x, y, w, h, fill="#D6E6F7", stroke="#1565C0", sw=0.5, rx=0.8, op=0.7)
            pg.text(x + w / 2, y + h / 2 + 0.8, "BSS138", 2.4, "middle", fill="#0D47A1", bold=True)
            for (l, hx_, hy_, n) in pins:
                cx, cy = v.xy(hx_, hy_)
                pg.rect(cx - 1.1, cy - 1.1, 2.2, 2.2, fill="#FFFFFF", stroke="#111", sw=0.3)
                up = hy_ == 24
                pg.text(cx, cy + (-2.0 if up else 3.6), l, 1.4, "middle")
            continue
        if k == "header":
            pg.rect(x, y, w, h, fill="#333333", stroke="#000", sw=0.3)
            for (l, hx_, hy_, n) in pins:
                cx, cy = v.xy(hx_, hy_)
                pg.rect(cx - 0.9, cy - 0.9, 1.8, 1.8, fill="#FFFFFF", stroke="#999", sw=0.1)
                vertical = pins[0][1] == pins[-1][1]
                if vertical:
                    side = label_side(pid)
                    if v.mirror:
                        side = "l" if side == "r" else "r"
                    off = 2.0 if side == "r" else -2.0
                    pg.text(cx + off, cy + 0.6, l, 1.5, "start" if side == "r" else "end")
            if pins[0][1] == pins[-1][1]:
                side = label_side(pid)
                if v.mirror:
                    side = "l" if side == "r" else "r"
                off = 8.5 if side == "r" else -8.5
                # tên cụm đặt phía trên cùng
                tx, ty = v.xy(pins[0][1], pins[0][2])
                pg.text(tx - (-0.0) + (-1.0 if side == "l" else 1.0) * 0.0, ty - 2.6, pid, 2.3, "middle", bold=True)
            else:
                tx, ty = v.xy(pins[0][1], pins[0][2])
                pg.text(tx, ty - 4.8, pid, 2.3, "start", bold=True)
                for (l, hx_, hy_, n) in pins:
                    cx, cy = v.xy(hx_, hy_)
                    pg.text(cx, cy - 1.9, l, 1.1, "middle")
            continue
        # linh kiện rời
        fillc = {"cap": "#F6C9A8", "cap_v": "#F6C9A8", "elec": "#BBD7F0", "elec_big": "#BBD7F0", "res": "#E8D2A9",
                 "diode": "#444444", "to92": "#E0E0E0", "domino": "#B8E0B0", "polyfuse": "#FFE082"}.get(k, "#EEE")
        if k == "elec_big":
            cxm = (x + w / 2)
            cym = (y + h / 2)
            pg.circ(cxm, cym, 5.0, fill=fillc, stroke="#0D47A1", sw=0.4)
        elif k == "diode":
            pg.rect(x, y, w, h, fill="#FFFFFF", stroke="#000", sw=0.3)
            ax, _ = v.xy(pins[0][1], pins[0][2])
            kx, ky = v.xy(pins[1][1], pins[1][2])
            if pins[0][1] == pins[1][1]:
                # đặt đứng: dải bạc ở phía catot
                bx_ = x
                by_ = (ky - 1.3) if pins[1][2] > pins[0][2] else (ky - 0.0)
                pg.rect(x + w * 0.0, by_, w, 0.9, fill="#9E9E9E", stroke="#000", sw=0.15)
            else:
                pg.rect(kx - 3.4 if kx > ax else kx + 1.6, y, 1.8, h, fill="#9E9E9E", stroke="#000", sw=0.15)
            pg.rect(x + w * 0.1, y + h * 0.2, w * 0.8, h * 0.6, fill="#2B2B2B", stroke="#000", sw=0.15)
        else:
            pg.rect(x, y, w, h, fill=fillc, stroke="#000", sw=0.3, rx=0.6, op=0.85)
        for (l, hx_, hy_, n) in pins:
            cx, cy = v.xy(hx_, hy_)
            pg.circ(cx, cy, 0.75, fill="#111")
        if k in ("elec", "elec_big"):
            for (l, hx_, hy_, n) in pins:
                if l == "+":
                    cx, cy = v.xy(hx_, hy_)
                    pg.text(cx, cy - 1.2, "+", 2.4, "middle", bold=True, fill="#B71C1C")
        if k == "to92":
            for (l, hx_, hy_, n) in pins:
                cx, cy = v.xy(hx_, hy_)
                pg.text(cx, cy + 3.4, l, 1.6, "middle")
        if k == "domino":
            for (l, hx_, hy_, n) in pins:
                cx, cy = v.xy(hx_, hy_)
                pg.text(cx, cy - 2.6, l, 1.5, "middle", bold=True)
        lab = pid + (" " + pt["value"].split(" (")[0].replace(" kΩ", "k").replace(" Ω", "R") if k == "res" else "")
        tx, ty = x + w / 2, y - 0.7
        pg.text(tx, ty, lab, 1.6, "middle", bold=True)

def draw_top(pg, v):
    draw_board(pg, v)
    draw_ant(pg, v)
    draw_parts_top(pg, v)

def page_top():
    pg = Page("Hình 1: MẶT TRÊN (mặt linh kiện) - tỉ lệ 1:1", "Tấm đồng đục lỗ 90 x 150 mm, bước 2,54 mm, %d x %d lỗ. Nhìn từ phía đặt linh kiện." % (NX, NY))
    v = View(False)
    draw_top(pg, v)
    y = legend(pg, top=True)
    pg.text(112.0, y + 2, "Danh sách linh kiện trên tấm", 3.4, bold=True)
    y0 = y + 8
    half = (len(order) + 1) // 2
    for i, pid in enumerate(order):
        cx = 112.0 if i < half else 158.0
        yy = y0 + (i if i < half else i - half) * 3.5
        pg.text(cx, yy, pid, 2.1, bold=True)
        pg.text(cx + 9.0, yy, parts[pid]["value"].split(" (")[0].split(":")[0][:22], 2.0)
    pg.text(112.0, y0 + half * 3.5 + 4, "Phóng to từng vùng: trang 3 đến 8. Lỗ từng chân: trang 9. Dây: trang 2, 10.", 2.2, italic=True)
    return pg

def legend(pg, top):
    x0, y0 = 112.0, 34.0
    items = [("Mặt trên", "Cắm/hàn linh kiện ở mặt này; chân hàn ra mặt dưới."), ("Tên lỗ", "Cột chữ A..Z rồi AA..AD (AA..AD là A..D in lần thứ hai trên tấm), hàng số 1 (dưới) .. 48 (trên), giống chữ in trên tấm."),
             ("Mép dưới tấm", "Đầu USB của ESP32 quay xuống, cách mép khoảng 11 mm để cắm cáp."), ("Vùng gạch đỏ", "Đầu anten của ESP32: không hàn, không đi dây, không để linh kiện.")]
    pg.text(x0, y0, "Chú giải", 3.4, bold=True)
    y = y0 + 6
    for a, b in items:
        pg.text(x0, y, a + ":", 2.4, bold=True)
        pg.text(x0 + 22, y, b[:60], 2.4)
        if len(b) > 60:
            pg.text(x0 + 22, y + 3.2, b[60:], 2.4)
            y += 3.2
        y += 5.6
    return y

def draw_bottom(pg, v, wires):
    draw_board(pg, v)
    draw_ant(pg, v, label=False)
    names = []
    for n, a, b, pl in wires:
        c = netcolor(n, names)
        pts = [v.xy(x, y) for x, y in pl]
        sw = 1.0 if n in ("GND", "V5", "V5IN", "VIN5", "V3") else 0.7
        pg.poly(pts, c, sw)
    for pid, l, x, y, n in all_pads():
        cx, cy = v.xy(x, y)
        c = netcolor(n, names) if n else "#BDBDBD"
        pg.circ(cx, cy, 1.25, fill=c, stroke="#FFFFFF", sw=0.25)
        pg.circ(cx, cy, 0.35, fill="#FFFFFF")
    # nhãn linh kiện ở mặt dưới (chỉ ghi mã tại chân đầu)
    for pid in order:
        pt = parts[pid]
        x, y = v.xy(pt["pins"][0][1], pt["pins"][0][2])
        if pid not in ("U1",):
            pg.text(x, y - 2.0, pid, 1.8, "middle", bold=True, fill="#000", halo=True)
    for (l, hx_, hy_, n) in parts["U1"]["pins"]:
        cx, cy = v.xy(hx_, hy_)
        left_side = hx_ == XL
        inward = (3.0 if left_side else -3.0) * (-1 if v.mirror else 1)
        pg.text(cx + inward, cy + 0.5, l[1:], 1.5, "start" if inward > 0 else "end", bold=True, halo=True)

def legend_bottom(pg, wires):
    names = []
    x0, y0 = 112.0, 34.0
    pg.text(x0, y0, "Màu dây theo mạng", 3.4, bold=True)
    y = y0 + 5.0
    shown = []
    for n in sorted({w[0] for w in wires}, key=lambda s: (s not in NETCOL, s)):
        pg.line(x0, y - 0.8, x0 + 8, y - 0.8, netcolor(n, names), 1.2)
        pg.text(x0 + 10, y, n, 2.3)
        y += 4.0
    pg.text(x0, y + 3, "Dây nguồn dùng dây ≥ 0,5 mm², dây tín hiệu 0,2 - 0,3 mm².", 2.2)

def page_bottom(wires):
    pg = Page("Hình 2: MẶT DƯỚI (mặt hàn, đi dây) - tỉ lệ 1:1, LẬT NGANG", "Nhìn từ mặt dưới: cột A ở bên PHẢI. Dây đồng cứng có vỏ, nắn theo hàng/cột lỗ, gập góc vuông; chấm tròn là mối hàn.")
    v = View(True)
    draw_bottom(pg, v, wires)
    legend_bottom(pg, wires)
    return pg

def pinname(pid, l):
    if pid == "U1":
        side = "trái" if l[0] == "L" else "phải"
        base = l[1:]
        if base in FLASH:
            return "%s-%s" % (base, side)
        return "GPIO%s" % base if base.isdigit() else "%s-%s" % (base, side)
    return l

ZOOMS = [("A", "góc dưới trái", "gồm nguồn vào, polyfuse, còi, đèn khay, servo", -0.7, 11.9, 25.4, 48.6, 3.4),
         ("B", "nửa trên bên trái", "gồm hai header HX711, DHT11, BSS138", -0.7, 20.5, -0.6, 25.9, 3.0),
         ("C", "phía phải", "gồm LCD, RC522, nút, hai LED, tụ 1000 uF", 20.5, 30.7, 3.4, 48.6, 2.2)]

def zoom_region(v, x0, x1, y0, y1):
    """Hình chữ nhật trên trang (mm) bao các lỗ x0..x1, y0..y1."""
    ax, ay = v.xy(x0, y0)
    bx, by = v.xy(x1, y1)
    return min(ax, bx), min(ay, by), abs(bx - ax), abs(by - ay)

def zoom_labels(pg, v, x0, x1, y0, y1):
    xs = range(max(0, int(math.ceil(x0))), min(NX - 1, int(math.floor(x1))) + 1)
    ys = range(max(0, int(math.ceil(y0))), min(NY - 1, int(math.floor(y1))) + 1)
    rx, ry, rw, rh = zoom_region(v, x0, x1, y0, y1)
    for x in xs:
        cx, _ = v.xy(x, 0)
        pg.text(cx, ry + 1.5, col(x), 1.9, "middle", bold=True, fill="#0D47A1", halo=True)
    for y in ys:
        _, cy = v.xy(0, y)
        pg.text(rx + 0.4, cy + 0.6, str(NY - y), 1.9, "start", bold=True, fill="#0D47A1", halo=True)

def page_zoom(tag, name, desc, x0, x1, y0, y1, z, mirror, wires=None):
    face = "MẶT DƯỚI (lật ngang)" if mirror else "MẶT TRÊN"
    pg = Page("Hình %s: %s, %s" % (tag, face, name),
              "Chi tiết %s. Phóng to %s lần (KHÔNG phải tỉ lệ 1:1). Tên lỗ in màu xanh ở mép." % (desc, str(z).replace(".", ",")))
    v = View(mirror)
    rx, ry, rw, rh = zoom_region(v, x0, x1, y0, y1)
    pg.fsm = 0.62
    pg.zoom_begin()
    if mirror:
        draw_bottom(pg, v, wires)
    else:
        draw_top(pg, v)
    zoom_labels(pg, v, x0, x1, y0, y1)
    pg.zoom_end(rx, ry, rw, rh, z)
    pg.fsm = 1.0
    return pg

def hn(p):
    return "%s (%s.%s)" % (hole(p[2], p[3]), p[0], pinname(p[0], p[1]))

def text_pages(wires):
    """Trang 3 và 4: bảng linh kiện/lỗ, giả định cần đo, danh sách dây."""
    pgs = []
    pg = Page("Bảng linh kiện, vị trí lỗ và giả định cần đo", "Tên lỗ = cột chữ + hàng số, nhìn từ mặt trên. Số trong ngoặc là chân của linh kiện.")
    y = 25.0
    pg.text(12, y, "Mã", 2.6, bold=True); pg.text(26, y, "Linh kiện", 2.6, bold=True); pg.text(88, y, "Lỗ chân", 2.6, bold=True)
    y += 4.2
    for pid in order:
        pt = parts[pid]
        if pid == "U1":
            hs = "hàng trái %s..%s, hàng phải %s..%s" % (hole(XL, Y0), hole(XL, Y0 + ESP_N - 1), hole(XL + ESP_ROW, Y0), hole(XL + ESP_ROW, Y0 + ESP_N - 1))
        else:
            hs = ", ".join("%s=%s" % (l, hole(x, y_)) for (l, x, y_, n) in pt["pins"])
        pg.text(12, y, pid, 2.3, bold=True)
        pg.text(26, y, pt["value"][:48], 2.3)
        pg.text(88, y, hs[:70], 2.1)
        y += 3.7
        if y > 190:
            break
    y += 3
    pg.text(12, y, "GIẢ ĐỊNH, phải đo bằng thước cặp hoặc nhìn nhãn trên hàng thật trước khi hàn", 3.0, bold=True, fill="#C62828")
    y += 5
    notes = [
        "1. Tấm 90 x 150 mm: ĐÃ ĐẾM trên tấm thật %d cột (chữ in A..Z rồi A..D) x %d hàng (số in 01 dưới .. 48 trên). Lề từ mép tới tâm lỗ đầu %.2f mm (ngang), %.2f mm (dọc) chỉ là số TÍNH theo tấm cân đối, chưa đo: đo lề thật bằng thước, lệch quá 1 mm thì sửa MX, MY trong tools/perfboard_layout.py (chỉ ảnh hưởng hình in 1:1, tên lỗ không đổi). Bốn lỗ bắt vít ở góc tấm nằm ngoài vùng lỗ, không dùng." % (NX, NY, MX, MY),
        "2. ESP32 DevKit 38 chân (2 hàng x 19 chân): hai hàng chân cách 25,4 mm (10 lỗ), chân đầu cách đầu anten 5,0 mm, chân cuối cách đầu USB 3,7 mm, thân rộng 28 mm, dài 54,4 mm (số điển hình của DevKitC V4 / NodeMCU-32S, chưa đo board thật; đo lại khoảng cách hai hàng và chiều dài). Thứ tự chân (anten ở trên, USB ở dưới): hàng trái 3V3, EN, VP, VN, 34, 35, 32, 33, 25, 26, 27, 14, 12, GND, 13, SD2, SD3, CMD, 5V; hàng phải GND, 23, 22, TX0, RX0, 21, GND, 19, 18, 5, 17, 16, 4, 0, 2, 15, SD1, SD0, CLK. SD0-SD3, CMD, CLK là GPIO6-11 nối flash, không dùng (ô đỏ trên hình). Đối chiếu chữ in trên board; board nhái có thể xếp chân khác.",
        "3. HX711: hai module để gần load cell (ngoài tấm), nối với header cái 1x4 U3, U5 trên tấm bằng dây Dupont đực-cái (đầu đực vào header, đầu cái vào chân module). Thứ tự chân GND-DT-SCK-VCC lấy theo module phổ biến; đọc nhãn in trên module, nếu ngược thì đổi dây ở mặt dưới, không đổi vị trí lỗ.",
        "4. BSS138 4 kênh: giả định 2 hàng header 1x6 cách nhau 5 lỗ (12,7 mm), HV ở hàng trên (hàng %d), LV ở hàng dưới (hàng %d). Hàng thật có thể khác bước, phải đo trước khi hàn header." % (NY - 8, NY - 13),
        "5. Linh kiện TO-92 (S8050): thứ tự chân E-B-C lấy giả định, dùng VOM kiểm. Tụ hóa và diode có cực, xem vạch trên hình.",
        "6. R5-R10 (6 điện trở 100 Ω) hàn cùng 6 LED trắng trên thanh đèn rời; R12, R13 (330 Ω) hàn nối tiếp ở đầu LED đỏ và xanh. Sơ đồ KiCad để các điện trở này trên mạch chính; chỉ khác vị trí vật lý, không khác điện.",
        "7. R1, R2 (5,1 kΩ) chỉ hàn tại jack USB-C nếu jack không có sẵn, không nằm trên tấm.",
        "8. Servo cần thêm header ĐỰC 1x3 (hoặc Dupont đực-đực) vì giắc servo là cái. Các đầu nối khác dùng header cái trên tấm và dây Dupont đực-cái đã có.",
        "9. Thứ tự hàn gợi ý: cầu nối nguồn (TB1, F1, D1, tụ 1000 uF) -> kiểm tra 5 V bằng VOM -> header cái ESP32 -> BSS138 -> linh kiện nhỏ -> dây tín hiệu; chỉ cắm ESP32 sau khi đo xong nguồn.",
        "10. Mối hàn ở hai lỗ liền kề khác mạng dễ dính nhau (ví dụ hai chân tụ 10 uF C14, C15 nằm kề nhau): kiểm thông mạch bằng VOM trước khi cấp điện.",
    ]
    import textwrap
    for t in notes:
        for k, line in enumerate(textwrap.wrap(t, 105)):
            pg.text(12 + (4 if k else 0), y, line, 2.2)
            y += 3.3
        y += 1.0
    pgs.append(pg)
    pg = Page("Danh sách dây mặt dưới theo mạng", "Hai đầu mỗi sợi dây: tên lỗ (linh kiện.chân). Dây cứng có vỏ, nắn thẳng theo hàng/cột lỗ, gập góc vuông tại các lỗ ghi sau chữ qua; hàn ở mặt dưới.")
    lines = []
    last = None
    for n, a, b, pl in sorted(wires, key=lambda w: (w[0] not in NETCOL, w[0])):
        if n != last:
            lines.append(("H", n))
            last = n
        mid = "" if len(pl) == 2 else "  qua " + " ".join(hole(int(round(x)), int(round(y))) for x, y in pl[1:-1])
        lines.append(("W", "%s  ->  %s%s" % (hn(a), hn(b), mid)))
    colw = 95.0
    ycol = 25.0
    y = ycol
    x = 12.0
    for kind, t in lines:
        if y > 285:
            x += colw
            y = ycol
        if kind == "H":
            y += 1.5
            pg.text(x, y, "Mạng " + t, 2.6, bold=True)
            y += 3.6
        else:
            pg.text(x + 2, y, t, 2.0)
            y += 3.0
    pgs.append(pg)
    return pgs

def export_all():
    import fitz
    os.makedirs(TMP, exist_ok=True)
    os.makedirs(IMG, exist_ok=True)
    wires = build_wires()
    pages = [("botri_1_mat_tren", page_top()), ("botri_2_mat_duoi", page_bottom(wires))]
    n = 3
    for mirror in (False, True):
        for tag, name, desc, x0, x1, y0, y1, z in ZOOMS:
            pages.append(("botri_%d_chitiet_%s_%s" % (n, tag.lower(), "duoi" if mirror else "tren"),
                          page_zoom("%d%s" % (3 if not mirror else 4, tag), name, desc, x0, x1, y0, y1, z, mirror, wires)))
            n += 1
    for i, pg in enumerate(text_pages(wires), n):
        pages.append(("botri_%d_%s" % (i, "bang" if i == n else "day"), pg))
    pdfs = []
    for name, pg in pages:
        svg = os.path.join(TMP, name + ".svg")
        pg.save(svg)
        pdf = os.path.join(TMP, name + ".pdf")
        subprocess.run([INKSCAPE, svg, "--export-type=pdf", "--export-filename=" + pdf], check=True, capture_output=True)
        png = os.path.join(IMG, name + ".png")
        subprocess.run([INKSCAPE, svg, "--export-type=png", "--export-dpi=130", "--export-filename=" + png], check=True, capture_output=True)
        pdfs.append(pdf)
    out = fitz.open()
    for pdf in pdfs:
        d = fitz.open(pdf)
        out.insert_pdf(d)
        d.close()
    dst = os.path.join(DOCS, "BoTriTamDong.pdf")
    out.save(dst)
    print("đã ghi", dst, "(%d trang)" % len(out))
    return dst

# ---------------- đối chiếu với sơ đồ KiCad của Duy ----------------
NETFILE = os.path.join(HERE, "..", "Duy_tra_ket_qua", "kicad_t07_output", "TramDungCu_T07.net")
CSVFILE = os.path.join(HERE, "..", "Duy_tra_ket_qua", "kicad_t07_output", "TramDungCu_T07_GPIO_Map.csv")
GPIO_NET = {"4": "BTN", "5": "RC_SS", "13": "SERVO_SIG", "14": "DHT_DATA", "16": "LEDR_CTRL", "17": "LEDG_CTRL",
            "18": "SPI_SCK", "19": "SPI_MISO", "21": "I2C_SDA3", "22": "I2C_SCL3", "23": "SPI_MOSI", "25": "BUZ_CTRL",
            "26": "LAMP_CTRL", "27": "RC_RST", "32": "HXT_SCK", "33": "HXB_SCK", "34": "HXT_DT", "35": "HXB_DT"}

def crosscheck():
    import csv, re
    errs = []
    gp = {}
    with open(CSVFILE, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            gp[r["GPIO"]] = r["Net"]
    if set(gp) != set(GPIO_NET):
        errs.append("tập GPIO khác bảng chân của Duy: %s" % sorted(set(gp) ^ set(GPIO_NET)))
    used = {l[1:]: n for (l, x, y, n) in parts["U1"]["pins"] if n and l[1:].isdigit()}
    for g, n in GPIO_NET.items():
        if used.get(g) != n:
            errs.append("GPIO%s: hình có %s, cần %s" % (g, used.get(g), n))
    # đếm linh kiện nhỏ so với netlist
    txt = open(NETFILE, encoding="utf-8").read()
    vals = re.findall(r'\(ref "([A-Z]+)\d+"\)\s*\(value "([^"]*)"\)', txt)
    from collections import Counter
    c = Counter(vals)
    mine = Counter()
    for pid in order:
        v = parts[pid]["value"]
        if v.startswith("100 nF"): mine[("C", "100nF")] += 1
        elif v.startswith("10 µF"): mine[("C", "10uF")] += 1
        elif v.startswith("1000 µF"): mine[("C", "1000uF/16V")] += 1
        elif v.startswith("1N5819"): mine[("D", "1N5819")] += 1
        elif v.startswith("S8050"): mine[("Q", "S8050")] += 1
        elif v.startswith("Polyfuse"): mine[("F", "2A PTC")] += 1
    for k, n in mine.items():
        if c.get(k) != n:
            errs.append("số lượng %s: hình %d, netlist %s" % (k, n, c.get(k)))
    return errs

def adjacent_pairs():
    pads = all_pads()
    out = []
    for i in range(len(pads)):
        for j in range(i + 1, len(pads)):
            a, b = pads[i], pads[j]
            if a[0] == b[0] or not a[4] or not b[4] or a[4] == b[4]:
                continue
            if max(abs(a[2] - b[2]), abs(a[3] - b[3])) <= 1:
                out.append((a, b))
    return out

if __name__ == "__main__":
    e = check_layout()
    e += crosscheck()
    w = build_wires()
    e += check_wires(w)
    print("linh kiện:", len(parts), " dây:", len(w), " mạng:", len(net_pads()))
    for x in e:
        print("LỖI:", x)
    if e:
        sys.exit("CÓ %d LỖI, không xuất hình" % len(e))
    adj = adjacent_pairs()
    print("cặp lỗ kề nhau khác mạng (khác linh kiện):", len(adj))
    for a, b in adj:
        print("   ", hole(a[2], a[3]), a[0] + "." + a[1], "|", hole(b[2], b[3]), b[0] + "." + b[1])
    print("kiểm tra OK")
    if "--check" not in sys.argv:
        export_all()
