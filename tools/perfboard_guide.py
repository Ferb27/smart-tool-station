# Hướng dẫn hàn từng bước cho tấm đồng đục lỗ -> docs/HuongDanHanTamDong.pdf (A4) và docs/images/han_*.png
# Dùng dữ liệu bố trí của perfboard_layout.py (cùng vị trí lỗ, cùng danh sách dây). Chạy: python perfboard_guide.py
import os, sys, subprocess, textwrap
import perfboard_layout as L

OUT_PDF = os.path.join(L.DOCS, "HuongDanHanTamDong.pdf")

# ------------------------------------------------------------------ dữ liệu các bước
CAPS100 = [p for p in L.order if L.parts[p]["value"].startswith("100 nF")]

PART_STEPS = [
    ("Bước 1: điện trở và diode (thấp nhất)", ["R3", "R4", "D1", "D2"],
     ["Uốn chân cách 10,16 mm (4 lỗ), nằm sát mặt tấm.",
      "D1 và D2 có cực: vạch bạc là catot (K). D1: K quay về phía ESP32. D2: K nối +5 V.",
      "Hàn xong cắt chân sát mối hàn."]),
    ("Bước 2: tụ gốm 100 nF (11 con)", CAPS100,
     ["Không phân cực, chân cách 2 lỗ.",
      "Mỗi tụ đặt sát chỗ nó lọc nguồn (xem tên: C8, C9 cạnh HX711; C13 và C4 cạnh BSS138; C6 cạnh chân 3V3 (đầu trên hàng trái) của ESP32; C5 cạnh chân 5V/VIN (đầu dưới hàng trái))."]),
    ("Bước 3: transistor, tụ 10 µF, polyfuse", ["Q1", "Q2", "C14", "C15", "F1"],
     ["S8050: dò chân E-B-C bằng VOM trước khi hàn, hàn ngập ngắn (dưới 3 giây), cách mặt tấm khoảng 2 mm.",
      "Tụ 10 µF có cực: chân dài là +, dấu + in trên hình. C14, C15 đặt kế header HX711.",
      "Polyfuse F1 không phân cực."]),
    ("Bước 4: domino và tụ 1000 µF", ["TB1", "C1", "C3"],
     ["Domino TB1: GND bên trái, 5 V bên phải (nhìn từ mặt trên).",
      "Tụ 1000 µF có cực: chân ngắn (vạch) là âm, đúng dấu + trên hình. C1 sát JSERVO, C3 sát đầu 5 V phía phải.",
      "Hai tụ cao nhất trong nhóm này nên hàn sau cùng."]),
    ("Bước 5: đầu nối ra ngoài", ["JBUZ", "JLAMP", "JSERVO", "JDHT", "JBTN", "JLEDR", "JLEDG", "JLCD", "JRC522"],
     ["Header cái 1xN: cắt thanh 40 chân theo số chân, hàn 1 chân trước, chỉnh cho thẳng đứng rồi hàn các chân còn lại.",
      "JSERVO dùng header ĐỰC 1x3 (giắc servo là cái). Các cụm còn lại dùng header cái.",
      "JDHT: thứ tự DATA-VCC-GND theo nhãn trên module DHT11; nếu nhãn khác, đổi dây ở bước 7, không đổi lỗ."]),
    ("Bước 6: header cho ESP32, HX711, BSS138", ["U1", "U3", "U4", "U5"],
     ["Cắt 2 thanh header cái 1x19 cho ESP32 38 chân (kiểm tra bằng cách đặt thử board lên: 19 chân mỗi hàng, hai hàng cách đúng 10 lỗ), 2 thanh 1x4 cho 2 HX711 (module HX711 để gần load cell, nối bằng dây Dupont), 2 thanh 1x6 cho BSS138.",
      "Với ESP32 và BSS138: cắm module vào header để làm khuôn giữ đúng khoảng cách, hàn từng chân (dưới 3 giây), rồi rút module ra. Header 1x4 của HX711 hàn thẳng, không có module cắm vào.",
      "KHÔNG cắm lại module nào cho tới khi đo nguồn xong (nhóm dây B2)."]),
]

# mã nhóm dây: (tiêu đề, các mạng, điểm đo, sketch kiểm tra, ghi chú)
WIRE_STEPS = [
    ("Nhóm B1: nguồn vào và GND", ["V5IN", "V5", "GND"],
     ["Chưa cắm ESP32 và module nào.",
      "Dùng dây ≥ 0,5 mm². Hàn dây đỏ từ TB1 sang polyfuse trước, rồi trục 5 V, cuối cùng các dây GND.",
      "Trước khi cấp điện: VOM thông mạch giữa TB1.5V và TB1.GND phải KHÔNG thông (không chập)."],
     [("F1", "2", "GND của TB1", "5,0 V (4,75 - 5,25)"), ("JSERVO", "5V", "GND của TB1", "5,0 V"),
      ("JBUZ", "+5V", "GND của TB1", "5,0 V"), ("U4", "HV", "GND của TB1", "5,0 V"), ("D1", "A", "GND của TB1", "5,0 V")],
     [], "Cấp 5 V bằng jack USB-C (hoặc cáp USB-A cắt dây) từ củ sạc, đo bằng VOM."),
    ("Nhóm B2: VIN, 3V3, cắm ESP32", ["VIN5", "V3"],
     ["Hàn D1.K sang chân 5V (VIN) của ESP32 (đầu dưới hàng trái) và tụ C5, rồi dây 3V3 từ chân 3V3 (đầu trên hàng trái, sát anten) tới tụ lọc và header các module; dây 3V3 đi vòng bên trái vùng anten.",
      "Chân SD0-SD3, CMD, CLK (GPIO6-11, ô đỏ trên hình) nối flash của ESP32: không hàn dây vào.",
      "Đo VIN5 và 3V3 khi CHƯA cắm ESP32, sau đó mới cắm ESP32 và đo lại."],
     [("D1", "K", "GND của TB1", "khoảng 4,5 - 4,7 V (5 V trừ polyfuse và diode)"),
      ("U1", "L3V3", "GND của TB1", "3,3 V ± 0,1 sau khi cắm ESP32")],
     ["led"], "Cắm ESP32, nạp thử sketch led bằng cáp USB (đừng cắm USB và nguồn 5 V ngoài cùng lúc nếu D1 chưa hàn)."),
    ("Nhóm B3: còi và đèn khay", ["BUZ_CTRL", "Q1B", "BUZ_NEG", "LAMP_CTRL", "Q2B", "LAMP_NEG"],
     ["Nối GPIO25 qua R3 vào đế Q1, collector Q1 sang JBUZ và D2; GPIO26 qua R4 vào Q2, collector Q2 sang JLAMP.",
      "Còi: chân + vào JBUZ chân +5V. Đèn khay: thanh đèn rời cắm vào JLAMP."],
     [("JBUZ", "-", "GND của TB1", "khoảng 5 V lúc còi tắt, về gần 0 V khi còi kêu"), ("JLAMP", "-", "GND của TB1", "khoảng 5 V lúc đèn tắt, gần 0 V khi đèn sáng")],
     ["buzzer", "lamp"], ""),
    ("Nhóm B4: servo, nút báo hỏng, LED đỏ và xanh", ["SERVO_SIG", "BTN", "LEDR_CTRL", "LEDG_CTRL"],
     ["Servo: dây nâu GND, đỏ 5V, cam tín hiệu vào header đực JSERVO.",
      "LED đỏ và xanh: điện trở 330 Ω hàn nối tiếp ở đầu LED, dây dài nối tới JLEDR, JLEDG."],
     [], ["servo", "button", "led"], "Servo quay đủ góc mà ESP32 không khởi động lại."),
    ("Nhóm B5: hai cân HX711", ["HXT_DT", "HXT_SCK", "HXB_DT", "HXB_SCK"],
     ["Hai module HX711 đặt gần load cell; mỗi module nối với header 1x4 (U3 khay, U5 hộp) bằng 4 dây Dupont đực-cái GND, DT, SCK, VCC (đầu đực vào header, đầu cái vào module). Load cell nối vào chân E+ E- A- A+ của module.",
      "Hai dây DT và SCK của từng cân đi riêng, đừng để hai cân dùng chung dây."],
     [], ["hx711_tray", "hx711_box"], "Số raw thay đổi khi ấn tay lên khay."),
    ("Nhóm B6: I2C, BSS138, LCD", ["I2C_SDA3", "I2C_SCL3", "I2C_SDA5", "I2C_SCL5"],
     ["Cắm module BSS138 vào hai thanh 1x6; phía LV (3,3 V) nối ESP32, phía HV (5 V) nối LCD.",
      "LCD cắm vào JLCD theo nhãn trên mạch I2C của LCD: GND, VCC, SCL, SDA (SCL đứng trước SDA)."],
     [("JLCD", "SDA", "GND của TB1", "khoảng 5 V khi bus rảnh"), ("U4", "A1", "GND của TB1", "khoảng 3,3 V khi bus rảnh")],
     ["i2c_scan", "lcd"], "Đo SDA/SCL phía ESP32 không vượt 3,3 V."),
    ("Nhóm B7: RC522 và DHT11", ["SPI_SCK", "SPI_MOSI", "SPI_MISO", "RC_SS", "RC_RST", "DHT_DATA"],
     ["RC522 cắm vào JRC522 theo nhãn SDA SCK MOSI MISO IRQ GND RST 3.3V (IRQ để trống).",
      "RC522 chỉ cấp 3,3 V, tuyệt đối không cắm vào 5 V."],
     [("JRC522", "3V3", "GND của TB1", "3,3 V")], ["rc522", "dht11"], ""),
]

SKETCH = {
    "led": ("led", "Hai LED sáng luân phiên mỗi 1 s"),
    "i2c_scan": ("i2c_scan", "In ra địa chỉ LCD (0x27 hoặc 0x3F)"),
    "lcd": ("lcd", "Dòng 1 'Tram dung cu', dòng 2 đếm giây"),
    "rc522": ("rc522", "In RC522 version = 0x91 hoặc 0x92, quẹt thẻ in UID"),
    "hx711_tray": ("hx711_tray", "In raw, lech, nhieu; đặt vật thì lech đổi rõ, khoảng 10 mẫu/s"),
    "hx711_box": ("hx711_box", "như trên cho cân hộp"),
    "servo": ("servo", "Gõ l, o hoặc góc 0-180, servo quay đủ góc"),
    "dht11": ("dht11", "In nhiệt độ, độ ẩm mỗi 2 s"),
    "buzzer": ("buzzer", "Còi kêu bíp ngắn mỗi 2 s"),
    "lamp": ("lamp", "Đèn sáng 2 s, tắt 2 s; đo 5 V lúc đèn sáng"),
    "button": ("button", "Mỗi lần nhấn in đúng một dòng"),
}

# ------------------------------------------------------------------ kiểm tra dữ liệu
def verify():
    ids = [p for _, pl, _ in PART_STEPS for p in pl]
    assert sorted(ids) == sorted(L.order), "bước hàn linh kiện chưa phủ hết: %s" % (set(L.order) ^ set(ids))
    nets = [n for t in WIRE_STEPS for n in t[1]]
    allnets = set(L.net_pads())
    assert set(nets) == allnets and len(nets) == len(set(nets)), "nhóm dây chưa phủ hết mạng: %s" % (allnets ^ set(nets))
    for t in WIRE_STEPS:
        for tag in t[4]:
            assert tag in SKETCH, tag
        for pid, pin, _, _ in t[3]:
            assert any(l == pin for (l, x, y, n) in L.parts[pid]["pins"]), (pid, pin)

# ------------------------------------------------------------------ vẽ
def draw_base(pg, v, antenna=True):
    pg.rect(L.BX0, L.BY0, L.BW, L.BH, fill="#FBF3D5", stroke="#000", sw=0.6, rx=1.2)
    for yy in range(L.NY):
        for xx in range(L.NX):
            cx, cy = v.xy(xx, yy)
            pg.circ(cx, cy, 0.8, fill="#EAD9A0", stroke="#C9B26B", sw=0.1)
            pg.circ(cx, cy, 0.32, fill="#FFFFFF")
    if antenna:
        x, y, w, h = v.rect(L.ANT)
        pg.rect(x, y, w, h, fill="url(#hat)", stroke="#C62828", sw=0.3, dash="1.2 0.8")

def part_rect(v, pid):
    return v.rect(L.parts[pid]["body"])

def draw_parts_step(pg, v, done, cur, header_only=()):
    for pid in done:
        x, y, w, h = part_rect(v, pid)
        pg.rect(x, y, w, h, fill="#E0E0E0", stroke="#757575", sw=0.35, rx=0.5, op=0.9)
    for pid in cur:
        x, y, w, h = part_rect(v, pid)
        if pid in header_only:
            pg.rect(x, y, w, h, fill="none", stroke="#E65100", sw=0.35, dash="1.5 1.0")
            for (l, hx_, hy_, n) in L.parts[pid]["pins"]:
                cx, cy = v.xy(hx_, hy_)
                pg.rect(cx - 1.1, cy - 1.1, 2.2, 2.2, fill="#FF9800", stroke="#BF360C", sw=0.3)
        else:
            pg.rect(x, y, w, h, fill="#FFB74D", stroke="#E65100", sw=0.9, rx=0.5)
            for (l, hx_, hy_, n) in L.parts[pid]["pins"]:
                cx, cy = v.xy(hx_, hy_)
                pg.circ(cx, cy, 0.8, fill="#BF360C")
        lx, ly = x + w / 2, y - 1.0
        pg.text(lx, ly, pid, 3.2, "middle", bold=True, fill="#BF360C", halo=True)

def step_board(pg, ox, oy, z, done, cur, header_only=()):
    v = L.View(False)
    pg.zoom_begin()
    draw_base(pg, v)
    draw_parts_step(pg, v, done, cur, header_only)
    pg.zoom_end(L.BX0 - 2.0, L.BY0 - 2.0, L.BW + 4.0, L.BH + 8.0, z, ox, oy)

def put_lines(pg, x, y, lines, size=2.2, width=44, bullet="- ", color="#000", dy=3.2):
    for t in lines:
        wrapped = textwrap.wrap(t, width)
        for k, line in enumerate(wrapped):
            pg.text(x + (0 if k == 0 else 2.2), y, (bullet if k == 0 else "") + line, size, fill=color)
            y += dy
        y += 0.6
    return y

def page_parts(chunk, start_no, total):
    pg = L.Page("Hướng dẫn hàn (%d/%d): hàn linh kiện" % (start_no, total),
                "Thứ tự từ thấp lên cao. Cam = linh kiện của bước này, xám = đã hàn ở các bước trước. Nhìn từ mặt trên.")
    z = 0.6
    colw = L.BW * z + 6.0
    for k, (title, ids, notes) in enumerate(chunk):
        ox = 12.0 + k * (L.BW * z + 9.0)
        done = []
        for t0, ids0, _ in PART_STEPS:
            if t0 == title:
                break
            done += ids0
        header_only = ("U1", "U3", "U4", "U5") if title.startswith("Bước 6") else ()
        step_board(pg, ox, 26.0, z, done, ids, header_only)
        yy = 26.0 + (L.BH + 8.0) * z + 5.0
        pg.text(ox, yy, title, 2.8, bold=True)
        yy += 4.5
        for ln in textwrap.wrap("Hàn: " + ", ".join(ids), 52):
            pg.text(ox, yy, ln, 2.0, fill="#BF360C")
            yy += 3.2
        yy += 0.8
        put_lines(pg, ox, yy, notes, 2.0, 38, dy=2.9)
    return pg

def mk_wire_lists():
    wires = L.build_wires()
    by = {}
    for n, a, b, pl in wires:
        by.setdefault(n, []).append((a, b, pl))
    return by

def page_wires(idx, step, by):
    title, nets, notes, checks, sketches, extra = step
    pg = L.Page("Hướng dẫn hàn: " + title, "Mặt dưới, lật ngang. Đường màu đậm là dây của nhóm này, xám là dây đã hàn ở các nhóm trước.")
    v = L.View(True)
    z = 0.78
    pg.zoom_begin()
    draw_base(pg, v)
    prev = [n for t in WIRE_STEPS[:idx] for n in t[1]]
    for n in prev:
        for a, b, pl in by.get(n, []):
            pg.poly([v.xy(x, y) for x, y in pl], "#DADADA", 0.45)
    names = []
    cur_parts = set()
    for n in nets:
        c = L.netcolor(n)
        sw = 1.1 if n in L.NETCOL else 0.8
        for a, b, pl in by.get(n, []):
            pg.poly([v.xy(x, y) for x, y in pl], c, sw)
            cur_parts.update([a[0], b[0]])
    for n in nets:
        c = L.netcolor(n)
        for (pid, l, x, y) in L.net_pads()[n]:
            cx, cy = v.xy(x, y)
            pg.circ(cx, cy, 1.3, fill=c, stroke="#FFFFFF", sw=0.3)
            pg.circ(cx, cy, 0.35, fill="#FFFFFF")
    for pid in sorted(cur_parts):
        x, y = v.xy(L.parts[pid]["pins"][0][1], L.parts[pid]["pins"][0][2])
        pg.text(x, y - 2.2, pid, 3.0, "middle", bold=True, halo=True)
    pg.zoom_end(L.BX0 - 2.0, L.BY0 - 2.0, L.BW + 4.0, L.BH + 8.0, z, 12.0, 26.0)
    # cột chữ bên phải
    x0 = 12.0 + (L.BW + 4.0) * z + 6.0
    y = 28.0
    pg.text(x0, y, "Việc cần làm", 3.0, bold=True)
    y += 5.0
    y = put_lines(pg, x0, y, notes, 2.2, 62, dy=3.1)
    nwire = sum(len(by.get(n, [])) for n in nets)
    pg.text(x0, y + 1.5, "Danh sách %d dây (hàn theo thứ tự này):" % nwire, 2.7, bold=True)
    y += 6.2
    k = 0
    for n in nets:
        pg.line(x0, y - 0.9, x0 + 6, y - 0.9, L.netcolor(n), 1.0)
        pg.text(x0 + 8, y, "Mạng %s" % n, 2.2, bold=True)
        y += 3.1
        for a, b, pl in by.get(n, []):
            k += 1
            mid = "" if len(pl) == 2 else "  qua " + " ".join(L.hole(int(round(px)), int(round(py))) for px, py in pl[1:-1])
            pg.text(x0 + 2, y, "%d. %s -> %s%s" % (k, L.hn(a), L.hn(b), mid), 1.95)
            y += 2.75
        y += 1.0
    y += 2.0
    if checks:
        pg.text(x0, y, "Kiểm tra bằng VOM (que đen tại GND):", 2.7, bold=True)
        y += 4.0
        for pid, pin, ref, val in checks:
            ph = [(x, yy_) for (l, x, yy_, n) in L.parts[pid]["pins"] if l == pin][0]
            pg.text(x0 + 2, y, "- %s chân %s (%s): %s" % (pid, pin, L.hole(*ph), val), 2.0)
            y += 3.0
        y += 1.5
    if sketches:
        pg.text(x0, y, "Nạp sketch kiểm tra (firmware/test_modules):", 2.7, bold=True)
        y += 4.0
        for tag in sketches:
            env, ok = SKETCH[tag]
            pg.text(x0 + 2, y, "pio run -e %s -t upload" % env, 2.0, bold=True)
            y += 3.0
            pg.text(x0 + 4, y, "Đạt khi: " + ok, 2.0)
            y += 3.3
        y += 1.0
    if extra:
        put_lines(pg, x0, y, [extra], 2.1, 62)
    return pg

def page_overview(total):
    pg = L.Page("Hướng dẫn hàn tấm đồng đục lỗ: tổng quan", "Làm tuần tự, xong mỗi bước đo kiểm rồi mới sang bước sau. Đừng cắm module nào trước khi đo nguồn.")
    y = 26.0
    rows = [
        ("Dụng cụ", "Mỏ hàn 60 W (nhiệt khoảng 330 °C), thiếc 0,8 mm, nhựa thông, kìm cắt, kìm mỏ nhọn, VOM, dây đỏ đen ≥ 0,5 mm² cho nguồn, dây 0,2 - 0,3 mm² cho tín hiệu."),
        ("Chuẩn bị", "In trang 1 đến 8 của BoTriTamDong.pdf ở 100 % để đặt linh kiện lên giấy đối chiếu từng lỗ. Tấm thật có 30 cột x 48 hàng; tên lỗ theo chữ in trên tấm (hàng 01 ở dưới, cột AA..AD là A..D in lần thứ hai). Đo ESP32 và BSS138, dò chân E-B-C của S8050."),
        ("Phần A (trang 2, 3)", "Hàn linh kiện ở mặt dưới, từ thấp lên cao: điện trở, diode, tụ gốm, transistor, polyfuse, tụ hóa, domino, các đầu nối và header cho module. Chưa cắm ESP32 và module."),
        ("Phần B (trang 4 đến 10)", "Đi dây ở mặt dưới theo 7 nhóm. Mỗi nhóm có danh sách dây theo thứ tự, điểm đo bằng VOM và sketch kiểm tra tương ứng trong firmware/test_modules."),
        ("Quy tắc", "Dây đồng cứng có vỏ cách điện, nắn thẳng theo hàng/cột lỗ, gập góc vuông tại các điểm \"qua\" ghi trong danh sách (đo chiều dài theo đường gập, cắt dư 1 cm mỗi đầu). Hàn ngắn (dưới 3 giây mỗi chân). Sau mỗi nhóm kiểm thông mạch giữa các cặp lỗ kề nhau khác mạng. Nhóm nguồn B1 và B2 phải đạt mới làm tiếp."),
        ("Khi lỗi", "Không lên nguồn hoặc nóng: rút điện ngay, kiểm chập 5 V - GND và chiều tụ hóa, diode. Module không chạy: kiểm thứ tự chân theo nhãn in trên module và bảng lỗ ở BoTriTamDong.pdf trang 9."),
    ]
    for a, b in rows:
        pg.text(12, y, a, 2.8, bold=True)
        y = put_lines(pg, 52, y, [b], 2.5, 78, bullet="", dy=3.5)
        y += 3.0
    pg.text(12, y + 2, "Các bước", 3.2, bold=True)
    y += 8.0
    k = 0
    for t, _, _ in PART_STEPS:
        k += 1
        pg.text(14, y, "%d. %s" % (k, t.split(": ", 1)[1] if ": " in t else t), 2.5)
        y += 3.8
    for t, nets, *_ in WIRE_STEPS:
        pg.text(14, y, "%s: %s" % (t.split(":")[0], t.split(": ", 1)[1]), 2.5)
        y += 3.8
    return pg

def export():
    import pymupdf
    verify()
    errs = L.check_layout() + L.crosscheck()
    wires = L.build_wires()
    errs += L.check_wires(wires)
    assert not errs, errs
    by = mk_wire_lists()
    os.makedirs(L.TMP, exist_ok=True)
    os.makedirs(L.IMG, exist_ok=True)
    total = 1 + 2 + len(WIRE_STEPS)
    pages = [("han_01_tong_quan", page_overview(total))]
    pages.append(("han_02_linhkien_1", page_parts(PART_STEPS[:3], 2, total)))
    pages.append(("han_03_linhkien_2", page_parts(PART_STEPS[3:], 3, total)))
    for i, st in enumerate(WIRE_STEPS):
        pages.append(("han_%02d_day_b%d" % (4 + i, i + 1), page_wires(i, st, by)))
    pdfs = []
    for name, pg in pages:
        svg = os.path.join(L.TMP, name + ".svg")
        pg.save(svg)
        pdf = os.path.join(L.TMP, name + ".pdf")
        subprocess.run([L.INKSCAPE, svg, "--export-type=pdf", "--export-filename=" + pdf], check=True, capture_output=True)
        subprocess.run([L.INKSCAPE, svg, "--export-type=png", "--export-dpi=110", "--export-filename=" + os.path.join(L.IMG, name + ".png")],
                       check=True, capture_output=True)
        pdfs.append(pdf)
    out = pymupdf.open()
    for p in pdfs:
        d = pymupdf.open(p)
        out.insert_pdf(d)
        d.close()
    out.save(OUT_PDF)
    print("đã ghi", OUT_PDF, "(%d trang)" % len(out))

if __name__ == "__main__":
    if "--check" in sys.argv:
        verify()
        print("dữ liệu các bước khớp bố trí")
    else:
        export()
