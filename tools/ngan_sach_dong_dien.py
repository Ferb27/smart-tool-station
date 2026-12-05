# Bảng ngân sách dòng điện -> docs/NganSachDongDien.xlsx. Chạy: python ngan_sach_dong_dien.py
# Số liệu là ước tính từ datasheet/tài liệu nhà sản xuất, CHƯA ĐO; thay bằng số đo ở việc đo điện rồi chạy lại.
import os
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "NganSachDongDien.xlsx")

# (nhánh, linh kiện, SL, chờ, làm việc, đỉnh [mA/cái], cơ sở)
LOADS = [
    ("5V_ESP", "ESP32 DevKit (module + AMS1117 + CP2102)", 1, 100, 130, 260, "Datasheet ESP32: Wi-Fi nhận khoảng 100 mA, phát 802.11b đỉnh khoảng 240 mA; board thêm khoảng 10 - 20 mA"),
    ("5V_ESP", "MFRC522 (3,3 V)", 1, 13, 26, 30, "NXP MFRC522: 13 - 26 mA khi hoạt động"),
    ("5V_ESP", "HX711 + load cell 1 kg (khay, hộp)", 2, 5, 5, 11, "HX711 < 1,5 mA + cầu 3,3 V / 1 kΩ khoảng 3,3 mA; đỉnh tính cầu 350 Ω (đo điện trở cầu khi nhận hàng)"),
    ("5V_ESP", "DHT11 (3,3 V)", 1, 0.15, 0.5, 2.5, "Datasheet DHT11: chờ 100 - 150 µA, đo trung bình 0,5 mA, tối đa 2,5 mA"),
    ("5V_ESP", "BSS138 + điện trở kéo lên I2C", 1, 0.7, 0.7, 0.7, "Hai điện trở kéo lên 10 kΩ ở 3,3 V (ước tính)"),
    ("5V_ESP", "LED đỏ / xanh qua 330 Ω (chỉ một LED sáng)", 1, 4, 4, 4, "(3,3 V − Vf khoảng 2 V) / 330 Ω"),
    ("5V_ESP", "Dòng nền transistor còi (R 1 kΩ, GPIO 25)", 1, 0, 2.6, 2.6, "(3,3 V − 0,7 V) / 1 kΩ, chỉ khi còi kêu"),
    ("5V_ESP", "Dòng nền transistor đèn khay (R 220 Ω, GPIO 26)", 1, 0, 11.8, 11.8, "(3,3 V − 0,7 V) / 220 Ω, sát giới hạn GPIO; nên đổi 470 Ω (5,5 mA, S8050 hFE ≥ 85 vẫn đủ cho 120 mA)"),
    ("5V_BB", "LCD 1602 + PCF8574 (đèn nền)", 1, 30, 30, 50, "Module LCD I2C thường 20 - 30 mA, tối đa khoảng 50 mA khi đèn nền sáng"),
    ("5V_BB", "Đèn khay: 6 LED trắng, mỗi LED 100 Ω", 1, 0, 120, 120, "6 × (5 V − Vf khoảng 2,8 V − Vce sat) / 100 Ω, lấy 120 mA là cận trên"),
    ("5V_BB", "Còi active 5 V (TMB12A05)", 1, 0, 30, 30, "Datasheet loại còi 12 mm: tối đa khoảng 30 mA"),
    ("5V_SERVO", "Servo SG90", 1, 10, 250, 650, "Chờ khoảng 10 mA, quay không tải 100 - 250 mA, kẹt (stall) khoảng 650 mA"),
]

wb = Workbook()
ws = wb.active
ws.title = "Ngân sách dòng điện"
B = Font(name="Arial", size=10, bold=True)
N = Font(name="Arial", size=10)
BLUE = Font(name="Arial", size=10, color="0000FF")
grey = PatternFill("solid", fgColor="D9D9D9")
thin = Side(style="thin", color="BFBFBF")
box = Border(left=thin, right=thin, top=thin, bottom=thin)

ws["A1"] = "NGÂN SÁCH DÒNG ĐIỆN - NHÁNH 5 V TỪ CỦ SẠC 65 W (cổng USB-C)"
ws["A1"].font = Font(name="Arial", size=13, bold=True)
ws["A2"] = "Số liệu là ước tính từ datasheet, chưa đo. Chữ xanh là số nhập (sửa được), chữ đen là công thức. Pi 4 dùng nguồn riêng nên chỉ tính ở khối công suất toàn hệ thống."
ws["A2"].font = N

hdr = ["Nhánh nguồn", "Linh kiện", "SL", "Chờ (mA/cái)", "Làm việc (mA/cái)", "Đỉnh (mA/cái)", "Chờ (mA)", "Làm việc (mA)", "Đỉnh (mA)", "Cơ sở số liệu"]
for c, h in enumerate(hdr, 1):
    x = ws.cell(4, c, h)
    x.font, x.fill, x.border = B, grey, box
    x.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
r0 = 5
for i, (rail, name, qty, a, b, p, note) in enumerate(LOADS):
    r = r0 + i
    for c, v in enumerate([rail, name, qty, a, b, p], 1):
        x = ws.cell(r, c, v)
        x.font = BLUE if c >= 3 else N
        x.border = box
    for c, col in zip((7, 8, 9), "DEF"):
        x = ws.cell(r, c, f"=$C{r}*{col}{r}")
        x.font, x.border = N, box
        x.number_format = "0.0"
    x = ws.cell(r, 10, note)
    x.font, x.border = N, box
    x.alignment = Alignment(wrap_text=True, vertical="top")
    ws.cell(r, 2).alignment = Alignment(wrap_text=True, vertical="top")
r1 = r0 + len(LOADS) - 1
rng = lambda col: f"{col}${r0}:{col}${r1}"

# tổng theo nhánh
s = r1 + 2
ws.cell(s, 1, "Tổng theo nhánh (mA)").font = B
for c, h in enumerate(["Nhánh", "Ghi chú", "", "", "", "", "Chờ", "Làm việc", "Đỉnh"], 1):
    if h:
        x = ws.cell(s + 1, c, h)
        x.font, x.fill, x.border = B, grey, box
rails = [("5V_ESP", "VIN ESP32 qua 1N5819; gồm cả tải 3,3 V (bộ điều áp tuyến tính, dòng 3,3 V chạy qua VIN)"),
         ("5V_BB", "Thanh nguồn 5 V: LCD, đèn khay, còi"),
         ("5V_SERVO", "Servo, nguồn riêng, tụ 1000 µF sát servo")]
for i, (rail, note) in enumerate(rails):
    r = s + 2 + i
    ws.cell(r, 1, rail).font = N
    ws.cell(r, 2, note).font = N
    for c, col in zip((7, 8, 9), "GHI"):
        x = ws.cell(r, c, f'=SUMIF($A${r0}:$A${r1},$A{r},{col}${r0}:{col}${r1})')
        x.font, x.number_format = N, "0.0"
    for c in range(1, 10):
        ws.cell(r, c).border = box
rt = s + 2 + len(rails)
ws.cell(rt, 1, "Tổng cổng USB-C 5 V").font = B
for c, col in zip((7, 8, 9), "GHI"):
    x = ws.cell(rt, c, f"=SUM({col}{s+2}:{col}{rt-1})")
    x.font, x.number_format = B, "0.0"
for c in range(1, 10):
    ws.cell(rt, c).border = box
rp = rt + 1
ws.cell(rp, 1, "Công suất nhánh (W)").font = B
for c, col in zip((7, 8, 9), "GHI"):
    x = ws.cell(rp, c, f"=$C${rp+3}*{col}{rt}/1000")
    x.font, x.number_format = N, "0.00"
for c in range(1, 10):
    ws.cell(rp, c).border = box

# tham số và kiểm tra
p = rp + 2
ws.cell(p, 1, "Tham số và kiểm tra").font = B
params = [
    ("Điện áp nguồn (V)", 5, "Cổng USB-C của củ sạc, chỉ ra 5 V khi thấy 5,1 kΩ ở CC"),
    ("Dòng giữ polyfuse JK30-200 (mA)", 2000, "Datasheet loại 2 A"),
    ("Hệ số giảm dòng giữ khi nóng", 0.8, "Polyfuse giảm khoảng 20 % ở 50 - 60 °C trong hộp kín (ước tính)"),
    ("Dòng tối đa cổng USB-C 5 V (mA)", 3000, "Củ PD thường cấp 5 V / 3 A (xem nhãn củ sạc)"),
    ("Điện trở polyfuse (Ω)", 0.1, "Ước tính 0,08 - 0,15 Ω"),
    ("Sụt áp 1N5819 ở dòng ESP32 (V)", 0.35, "Ước tính 0,3 - 0,4 V ở 0,3 A"),
    ("Sụt áp tối thiểu AMS1117-3.3 (V)", 1.1, "Datasheet: 1,1 V ở 300 mA, 1,3 V ở 800 mA"),
]
pr = {}
for i, (k, v, note) in enumerate(params):
    r = p + 1 + i
    ws.cell(r, 1, k).font = N
    ws.cell(r, 2, note).font = N
    x = ws.cell(r, 3, v)
    x.font = BLUE
    pr[k] = r
# công suất dùng ô điện áp: sửa công thức hàng rp cho đúng ô
vrow = pr["Điện áp nguồn (V)"]
for c, col in zip((7, 8, 9), "GHI"):
    ws.cell(rp, c).value = f"=$C${vrow}*{col}{rt}/1000"
k0 = p + len(params) + 2
ws.cell(k0 - 1, 1, "Kiểm tra (ở dòng đỉnh, mọi tải cùng lúc)").font = B
chk = [
    ("Dự trữ polyfuse (lần)", f"=$C${pr['Dòng giữ polyfuse JK30-200 (mA)']}*$C${pr['Hệ số giảm dòng giữ khi nóng']}/I{rt}", "0.00", "Cần > 1"),
    ("Dự trữ cổng USB-C (lần)", f"=$C${pr['Dòng tối đa cổng USB-C 5 V (mA)']}/I{rt}", "0.00", "Cần > 1"),
    ("Điện áp VIN ESP32 (V)", f"=$C${vrow}-I{rt}/1000*$C${pr['Điện trở polyfuse (Ω)']}-$C${pr['Sụt áp 1N5819 ở dòng ESP32 (V)']}", "0.00", "Sau polyfuse và diode, chưa tính dây và domino"),
    ("Điện áp VIN tối thiểu cho 3,3 V (V)", f"=3.3+$C${pr['Sụt áp tối thiểu AMS1117-3.3 (V)']}", "0.00", ""),
    ("Dự trữ điện áp VIN (V)", f"=C{k0+2}-C{k0+3}", "0.00", "Hẹp: servo kẹt có thể làm ESP32 sụt nguồn; xem ghi chú bên dưới"),
]
for i, (k, f, fmt, note) in enumerate(chk):
    r = k0 + i
    ws.cell(r, 1, k).font = N
    ws.cell(r, 2, note).font = N
    x = ws.cell(r, 3, f)
    x.font, x.number_format = N, fmt

# công suất toàn hệ thống
q = k0 + len(chk) + 1
ws.cell(q, 1, "Công suất toàn hệ thống (W), gồm Pi 4 (nguồn riêng), không gồm điện thoại camera").font = B
pi = [("Pi 4 chờ (W)", 3.0, "Tài liệu Raspberry Pi: Pi 4B nghỉ khoảng 0,55 A ở 5 V"),
      ("Pi 4 chạy AI (W)", 6.4, "Tải CPU 4 nhân khoảng 1,25 A ở 5 V"),
      ("Ngoại vi của Pi: quạt, USB flash, điện thoại tether (W)", 1.0, "Ước tính")]
for i, (k, v, note) in enumerate(pi):
    r = q + 1 + i
    ws.cell(r, 1, k).font = N
    ws.cell(r, 2, note).font = N
    ws.cell(r, 3, v).font = BLUE
pa, pb, pc = q + 1, q + 2, q + 3
lamp = f"H{r0 + 9}"   # dòng đèn khay (làm việc)
sc = q + 5
ws.cell(sc - 1, 1, "Kịch bản").font = B
scen = [
    ("Chờ", f"=C{pa}+C{pc}+G{rp}", "Pi chờ + nhánh 5 V chờ"),
    ("Đang xử lý ảnh (đèn khay bật, chưa mở khóa)", f"=C{pb}+C{pc}+C{vrow}*(G{rt}+{lamp})/1000", "Pi chạy AI + nhánh chờ + đèn khay"),
    ("Mở khóa (servo quay, AI nghỉ)", f"=C{pa}+C{pc}+H{rp}", "Pi chờ + nhánh 5 V làm việc"),
    ("Cận trên lý thuyết (Pi chạy AI + mọi tải đỉnh)", f"=C{pb}+C{pc}+I{rp}", "Không xảy ra đồng thời trong thực tế"),
]
for i, (k, f, note) in enumerate(scen):
    r = sc + i
    ws.cell(r, 1, k).font = N
    ws.cell(r, 2, note).font = N
    x = ws.cell(r, 3, f)
    x.font, x.number_format = N, "0.00"
ws.cell(sc + len(scen), 1, "Mục tiêu công suất (W)").font = N
ws.cell(sc + len(scen), 3, 10).font = BLUE
ws.cell(sc + len(scen) + 1, 1, "Dự trữ ở kịch bản xấu nhất thực tế (W)").font = N
x = ws.cell(sc + len(scen) + 1, 3, f"=C{sc+len(scen)}-C{sc+1}")
x.font, x.number_format = N, "0.00"
nr = sc + len(scen) + 3
notes = [
    "Ghi chú thiết kế:",
    "1. Dây nguồn 5 V và GND ở nhánh servo và thanh nguồn dùng dây ≥ 0,5 mm² (AWG 20), hàn ngắn nhất có thể; dây tín hiệu dùng 0,2 - 0,3 mm². Tiết diện dây phải chịu được dòng đỉnh của nhánh.",
    "2. Servo chỉ cần cấp PWM khi quay, ngắt PWM sau khi đến vị trí để tránh dòng kẹt kéo dài; giới hạn góc quay cho chốt không chạm cữ.",
    "3. Dự trữ điện áp VIN hẹp nên đặt tụ 1000 µF gần ESP32 và đo điện áp VIN khi servo chạy (cần > 4,5 V).",
    "4. Thay số ước tính bằng số đo khi làm việc đo điện (đồng hồ đo công suất USB hoặc VOM đo dòng nối tiếp).",
]
for i, t in enumerate(notes):
    ws.cell(nr + i, 1, t).font = B if i == 0 else N

for col, w in zip("ABCDEFGHIJ", (34, 44, 7, 12, 14, 12, 11, 13, 11, 70)):
    ws.column_dimensions[col].width = w
ws.row_dimensions[4].height = 32
ws.freeze_panes = "C5"
wb.save(OUT)
print("saved", OUT)
