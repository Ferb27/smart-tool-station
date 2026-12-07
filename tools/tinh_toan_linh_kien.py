# Bảng tính chọn linh kiện nhỏ (điện trở, tụ, diode, transistor, cầu chì) -> docs/TinhToanLinhKienNho.xlsx
# Chạy: python tinh_toan_linh_kien.py   (cần openpyxl). Số lượng đọc thẳng từ netlist KiCad của Duy.
# Mỗi dòng tính có công thức Excel sống; script tự tính lại bằng Python để kiểm tra công thức và in kết quả.
# Số liệu: "datasheet" = có nguồn ở sheet Nguồn; "giả định" = do nhóm đặt, phải kiểm bằng đo thật.
import math, os, re, sys
from collections import Counter
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.formatting.rule import FormulaRule

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "docs", "TinhToanLinhKienNho.xlsx")
NET = os.path.join(HERE, "..", "Duy_tra_ket_qua", "kicad_t07_output", "TramDungCu_T07.net")

# ---------- 1. Tham số: (khóa, tên, giá trị, đơn vị, loại, nguồn/ghi chú) ----------
PARAMS = [
    ("V5", "Điện áp thanh 5 V", 5.0, "V", "datasheet", "Cổng USB-C 5 V của củ sạc"),
    ("VGPIO", "Mức cao GPIO ESP32 (3V3)", 3.3, "V", "datasheet", "ESP32 cấp 3,3 V"),
    ("IGPIO", "Dòng GPIO thiết kế tối đa", 10, "mA", "giả định", "Mức bảo thủ do nhóm đặt; Espressif ghi 40 mA ở drive lớn nhất (bản chép lại, chưa xác minh trên PDF gốc)"),
    ("HFE", "hFE nhỏ nhất S8050 (Ic 50 mA)", 85, "", "datasheet", "S8050 TO-92: hFE 85 - 400 ở 1 V, 50 mA (MCC, Changjiang)"),
    ("SAF", "Hệ số an toàn hFE", 2, "", "giả định", "Bão hòa sâu: chỉ cho phép dùng một nửa hFE nhỏ nhất"),
    ("VBEMAX", "Vbe bão hòa tính cho dòng nền (cận trên)", 1.0, "V", "datasheet", "S8050: Vbe(sat) tối đa 1,2 V ở 500 mA / 50 mA; lấy 1,0 V cho dòng ~100 mA (ước lượng)"),
    ("VBETYP", "Vbe thường (tính dòng GPIO lớn nhất)", 0.7, "V", "datasheet", "Vbe điển hình của BJT silic"),
    ("VCESATMAX", "Vce(sat) tối đa S8050", 0.6, "V", "datasheet", "0,6 V ở Ic 500 mA, Ib 50 mA"),
    ("VCELAMP", "Vce(sat) thực tế ở dòng đèn khay", 0.2, "V", "giả định", "Ở 120 mA, Ib 5 mA thấp hơn nhiều mức tối đa 0,6 V; cần đo"),
    ("VCEMIN", "Vce(sat) nhỏ nhất (cho dòng LED lớn nhất)", 0.1, "V", "giả định", "Cận dưới ước lượng"),
    ("ICMAX", "Dòng Ic cho phép S8050", 500, "mA", "datasheet", "MCC / Changjiang: 500 mA liên tục"),
    ("PQ", "Công suất cho phép của transistor", 0.3, "W", "giả định", "Lấy mức nhỏ của các bản S8050 (SOT-23 300 mW); TO-92 thường cao hơn"),
    ("VFWMIN", "Vf LED trắng nhỏ nhất", 2.8, "V", "datasheet", "LED trắng 5 mm: 2,8 / 3,0 / 3,2 V ở 20 mA (Lumimax LED5WHI)"),
    ("VFWTYP", "Vf LED trắng thường", 3.0, "V", "datasheet", "như trên"),
    ("VFWMAX", "Vf LED trắng lớn nhất", 3.2, "V", "datasheet", "như trên; loại khác có thể 3,4 - 3,6 V"),
    ("IFW", "Dòng liên tục tối đa LED trắng", 20, "mA", "datasheet", "LED5WHI: 20 mA (loại khác 25 mA)"),
    ("IWMINLIGHT", "Dòng tối thiểu để đèn khay đủ sáng", 10, "mA", "giả định", "Do nhóm đặt; kiểm bằng ảnh chụp thực tế"),
    ("NW", "Số LED đèn khay", 6, "", "từ sơ đồ", "D3 - D8"),
    ("IBUDGET", "Dòng đèn khay trong bảng ngân sách", 120, "mA", "từ sơ đồ", "docs/NganSachDongDien.xlsx"),
    ("RW", "Điện trở LED trắng (R5 - R10)", 100, "Ω", "từ sơ đồ", "KiCad"),
    ("RLAMPB", "Điện trở nền đèn khay (R4)", 470, "Ω", "từ sơ đồ", "KiCad (bản sửa của Duy)"),
    ("RLAMPOLD", "Điện trở nền đèn khay bản cũ", 220, "Ω", "từ sơ đồ", "Bản đầu của Duy"),
    ("RBUZB", "Điện trở nền còi (R3)", 1000, "Ω", "từ sơ đồ", "KiCad"),
    ("IBUZ", "Dòng còi active 5 V (TMB12A05)", 30, "mA", "giả định", "Cận trên cho còi 12 mm; chưa có datasheet đúng mã"),
    ("RLED", "Điện trở LED đỏ / xanh (R12, R13)", 330, "Ω", "từ sơ đồ", "KiCad"),
    ("VFR", "Vf LED đỏ", 2.0, "V", "giả định", "LED đỏ thường 1,8 - 2,2 V"),
    ("VFG", "Vf LED xanh lá", 2.2, "V", "giả định", "Danh sách linh kiện: xanh lá loại thường Vf khoảng 2,2 V"),
    ("IREDMIN", "Dòng LED báo tối thiểu để nhìn thấy", 2, "mA", "giả định", "Do nhóm đặt"),
    ("RPU", "Điện trở kéo lên I2C phía 3,3 V (module BSS138)", 10000, "Ω", "giả định", "Module BSS138 kiểu Adafruit dùng 10 kΩ; đo lại trên module thật"),
    ("CB", "Điện dung bus I2C", 100, "pF", "giả định", "Dây ≤ 30 cm + module LCD + BSS138; chưa đo"),
    ("VOL", "VOL tối đa I2C", 0.4, "V", "datasheet", "UM10204 qua Microchip / TI"),
    ("IOL", "Dòng hút I2C tối thiểu", 3, "mA", "datasheet", "như trên"),
    ("TRSTD", "Thời gian lên tối đa Standard-mode (100 kHz)", 1000, "ns", "datasheet", "UM10204"),
    ("TRFAST", "Thời gian lên tối đa Fast-mode (400 kHz)", 300, "ns", "datasheet", "UM10204"),
    ("IHOLD", "Dòng giữ polyfuse JK30-200", 2000, "mA", "datasheet", "Bảng JK30: giữ 2,0 A, ngắt 4,0 A"),
    ("DER", "Hệ số giảm dòng giữ khi nóng", 0.8, "", "giả định", "docs/NganSachDongDien.xlsx"),
    ("RPTC", "Điện trở polyfuse", 0.1, "Ω", "datasheet", "Bảng JK30 ghi 0,04 - 0,16 Ω; lấy 0,1"),
    ("IPEAK", "Dòng đỉnh tổng nhánh 5 V", 1184, "mA", "từ sơ đồ", "docs/NganSachDongDien.xlsx (ESP 334 + thanh 5 V 200 + servo 650)"),
    ("IESP", "Dòng đỉnh qua 1N5819 (VIN ESP32)", 334, "mA", "từ sơ đồ", "docs/NganSachDongDien.xlsx"),
    ("IDIODE", "Dòng thuận trung bình 1N5819", 1000, "mA", "datasheet", "ST / Vishay: 1 A, 40 V"),
    ("VRRM", "Điện áp ngược 1N5819", 40, "V", "datasheet", "ST / Vishay"),
    ("VFD", "Vf 1N5819 giả định ở 334 mA", 0.35, "V", "giả định", "Bảng ngân sách; datasheet chỉ ghi 0,55 V thường, 0,60 V tối đa ở 1 A"),
    ("VFD1A", "Vf 1N5819 ở 1 A (cận trên)", 0.6, "V", "datasheet", "Vishay: 0,600 V tối đa ở 1 A; ST 0,55 V"),
    ("VDO", "Dropout bộ điều áp 3,3 V trên DevKit", 1.1, "V", "giả định", "Bảng ngân sách (kiểu AMS1117, 1,1 V ở 300 mA); đo trên board thật"),
    ("RDMIN", "Rd cho phép nhỏ nhất ở CC", 4590, "Ω", "datasheet", "TI TPS65988: 4,59 / 5,1 / 5,61 kΩ"),
    ("RDMAX", "Rd cho phép lớn nhất ở CC", 5610, "Ω", "datasheet", "như trên"),
    ("RCC", "Điện trở CC (R1, R2)", 5100, "Ω", "từ sơ đồ", "KiCad"),
    ("TOL", "Sai số điện trở CC", 0.05, "", "giả định", "Điện trở 5 %; mua 1 % thì dư hơn"),
    ("ISERVO", "Dòng servo kẹt", 650, "mA", "giả định", "Các nguồn lệch nhau 360 - 650 mA; lấy 650 mA bảo thủ"),
    ("CSERVO", "Tụ nguồn servo (C1, C3)", 1000, "µF", "từ sơ đồ", "KiCad"),
    ("RSRC", "Điện trở nguồn tới servo (polyfuse + dây + domino)", 0.2, "Ω", "giả định", "Ước lượng; đo bằng sụt áp lúc servo chạy"),
    ("DT", "Thời gian nguồn chưa đáp ứng kịp khi servo khởi động", 100, "µs", "giả định", "Điện cảm dây + phản hồi củ sạc; cần quan sát"),
    ("DVALLOW", "Sụt áp cho phép trên thanh 5 V", 0.3, "V", "giả định", "Giữ ≥ 4,7 V (mục tiêu ghi trong README)"),
    ("VCAP", "Điện áp định mức tụ hóa 1000 µF", 16, "V", "từ sơ đồ", "1000 µF / 16 V"),
    ("DERCAP", "Hệ số dùng tối đa điện áp tụ", 0.8, "", "giả định", "Dùng không quá 80 % điện áp định mức"),
    ("PRMAX", "Công suất điện trở 1/4 W", 0.25, "W", "datasheet", "Điện trở xuyên lỗ 1/4 W"),
    ("DERR", "Hệ số dùng tối đa công suất điện trở", 0.5, "", "giả định", "Dùng không quá 50 % để không nóng"),
    ("F1K", "Tần số tham chiếu thấp", 1000, "Hz", "giả định", "Nhiễu nguồn do dòng Wi-Fi / servo"),
    ("F1M", "Tần số tham chiếu cao", 1000000, "Hz", "giả định", "Nhiễu số của IC"),
]

# ---------- 2. Các phép tính ----------
# (mã, linh kiện, mô tả công thức, công thức Excel với {KHÓA} hoặc {#mã}, đơn vị, kiểu, giới hạn, giải thích)
S = "{p}"
GROUPS = [
    ("A. Đèn khay: 6 LED trắng + S8050 (Q2, R4, R5 - R10, D3 - D8)", [
        ("A1", "R5 - R10", "Dòng mỗi LED, Vf thường: (V5 − Vf − Vce) / R", "=({V5}-{VFWTYP}-{VCELAMP})/{RW}*1000", "mA", "max", "{IFW}",
         "Điểm làm việc điển hình: khoảng 18 mA mỗi LED, dưới 20 mA."),
        ("A2", "R5 - R10", "Dòng mỗi LED, trường hợp xấu (Vf nhỏ nhất, Vce nhỏ nhất)", "=({V5}-{VFWMIN}-{VCEMIN})/{RW}*1000", "mA", "max", "{IFW}",
         "Hơi vượt 20 mA nếu LED rơi vào bin Vf thấp. Nếu muốn dư an toàn đổi R5 - R10 thành 120 Ω (khi đó khoảng 17,5 mA); quyết định của nhóm."),
        ("A3", "R5 - R10", "Dòng mỗi LED, trường hợp tối nhất (Vf lớn nhất, Vce tối đa)", "=({V5}-{VFWMAX}-{VCESATMAX})/{RW}*1000", "mA", "min", "{IWMINLIGHT}",
         "Bảo đảm đèn vẫn đủ sáng khi LED có Vf cao; nếu dưới ngưỡng thì giảm điện trở."),
        ("A4", "Q2", "Dòng đèn tổng, trường hợp xấu: N × dòng mỗi LED", "={NW}*{#A2}", "mA", "max", "{IBUDGET}*1.1",
         "So với 120 mA trong bảng ngân sách dòng điện (cho phép lệch 10 %)."),
        ("A5", "R4", "Dòng nền: (VGPIO − Vbe) / R4", "=({VGPIO}-{VBEMAX})/{RLAMPB}*1000", "mA", "info", "",
         "Dòng nền nhỏ nhất (Vbe cận trên) mà vẫn đang cấp cho Q2."),
        ("A6", "Q2", "Hệ số bão hòa thực tế: Ic / Ib", "={#A4}/{#A5}", "", "max", "{HFE}/{SAF}",
         "Cần nhỏ hơn hFE nhỏ nhất chia hệ số an toàn để transistor bão hòa sâu (Vce thấp, ít nóng)."),
        ("A7", "R4", "R4 lớn nhất: (VGPIO − Vbe) / (Ic / (hFE / hệ số an toàn))", "=({VGPIO}-{VBEMAX})/({#A4}/({HFE}/{SAF}))*1000", "Ω", "info", "",
         "R4 phải nhỏ hơn giá trị này (xem dòng A8)."),
        ("A8", "R4", "Kiểm tra R4 (470 Ω) ≤ R4 lớn nhất", "={RLAMPB}", "Ω", "max", "{#A7}", "470 Ω nằm trong cửa sổ cho phép."),
        ("A9", "R4", "Dòng GPIO26 lớn nhất: (VGPIO − Vbe thường) / R4", "=({VGPIO}-{VBETYP})/{RLAMPB}*1000", "mA", "max", "{IGPIO}",
         "5,5 mA, dưới mức thiết kế 10 mA."),
        ("A10", "R4 cũ", "Cùng phép tính với 220 Ω của bản đầu", "=({VGPIO}-{VBETYP})/{RLAMPOLD}*1000", "mA", "max", "{IGPIO}",
         "Cố ý: 220 Ω cho 11,8 mA, vượt mức thiết kế, nên đã đổi 470 Ω."),
        ("A11", "Q2", "Công suất tiêu tán: Ic × Vce(sat) tối đa", "={#A4}*{VCESATMAX}/1000", "W", "max", "{PQ}", "Rất nhỏ so với giới hạn."),
        ("A12", "Q2", "Dòng Ic so với giới hạn S8050", "={#A4}", "mA", "max", "{ICMAX}", "Còn dư hơn 3 lần."),
        ("A13", "R5 - R10", "Công suất mỗi điện trở: I² × R", "=({#A2}/1000)*({#A2}/1000)*{RW}", "W", "max", "{PRMAX}*{DERR}",
         "Dưới một nửa công suất 1/4 W nên điện trở không nóng."),
    ]),
    ("B. Còi active + S8050 + diode dập (Q1, R3, D2)", [
        ("B1", "R3", "Dòng nền: (VGPIO − Vbe) / R3", "=({VGPIO}-{VBEMAX})/{RBUZB}*1000", "mA", "info", "", "2,3 mA."),
        ("B2", "Q1", "Hệ số bão hòa thực tế: Ic / Ib", "={IBUZ}/{#B1}", "", "max", "{HFE}/{SAF}", "Bão hòa sâu."),
        ("B3", "R3", "R3 lớn nhất: (VGPIO − Vbe) / (Ic / (hFE / hệ số an toàn))", "=({VGPIO}-{VBEMAX})/({IBUZ}/({HFE}/{SAF}))*1000", "Ω", "min", "{RBUZB}",
         "1 kΩ nhỏ hơn giá trị này nên đủ dòng nền (cột giới hạn là R3 đang dùng)."),
        ("B4", "R3", "Dòng GPIO25 lớn nhất: (VGPIO − Vbe thường) / R3", "=({VGPIO}-{VBETYP})/{RBUZB}*1000", "mA", "max", "{IGPIO}", "2,6 mA."),
        ("B5", "D2", "Điện áp ngược 1N5819 so với 5 V", "={V5}", "V", "max", "{VRRM}", "Diode dập xung ngược khi còi tắt (cuộn từ trong còi); dư hơn 8 lần."),
    ]),
    ("C. LED báo đỏ / xanh (R12, R13)", [
        ("C1", "R12", "Dòng LED đỏ: (VGPIO − Vf) / R", "=({VGPIO}-{VFR})/{RLED}*1000", "mA", "max", "{IGPIO}", "Khoảng 3,9 mA, dưới mức GPIO."),
        ("C2", "R12", "Dòng LED đỏ đủ để nhìn thấy", "={#C1}", "mA", "min", "{IREDMIN}", ""),
        ("C3", "R13", "Dòng LED xanh lá: (VGPIO − Vf) / R", "=({VGPIO}-{VFG})/{RLED}*1000", "mA", "max", "{IGPIO}", "Khoảng 3,3 mA."),
        ("C4", "R13", "Dòng LED xanh đủ để nhìn thấy", "={#C3}", "mA", "min", "{IREDMIN}", "LED xanh ngọc (Vf khoảng 3 V) sẽ gần như tắt ở 3,3 V; đã ghi ở danh sách linh kiện."),
    ]),
    ("D. I2C qua module BSS138 (kéo lên 10 kΩ), LCD 100 kHz", [
        ("D1", "Module BSS138", "Điện trở kéo lên nhỏ nhất, phía 3,3 V: (V − VOL) / IOL", "=({VGPIO}-{VOL})/{IOL}*1000", "Ω", "max", "{RPU}",
         "Cột giới hạn là điện trở kéo lên đang dùng (10 kΩ); phải lớn hơn giá trị này để chip hút nổi 3 mA."),
        ("D2", "Module BSS138", "Điện trở kéo lên lớn nhất ở 100 kHz: tr / (0,8473 × Cb)", "={TRSTD}*0.000000001/(0.8473*{CB}*0.000000000001)", "Ω", "min", "{RPU}",
         "10 kΩ nhỏ hơn giá trị này nên kịp tăng trong 1000 ns."),
        ("D3", "Module BSS138", "Thời gian lên thực tế: 0,8473 × Rp × Cb", "=0.8473*{RPU}*{CB}*0.000000000001*1000000000", "ns", "max", "{TRSTD}",
         "Đạt ở chế độ Standard 100 kHz (thư viện Wire mặc định, firmware không đặt tốc độ khác)."),
        ("D4", "Module BSS138", "Cùng thời gian lên so với Fast-mode 400 kHz (300 ns)", "={#D3}", "ns", "max", "{TRFAST}",
         "Cố ý: KHÔNG đạt 400 kHz, nên giữ I2C ở 100 kHz; không gọi Wire.setClock(400000)."),
    ]),
    ("E. Nguồn: jack USB-C, polyfuse, diode VIN (R1, R2, F1, D1)", [
        ("E1", "R1, R2", "Rd thấp nhất khi sai số 5 %: R × (1 − sai số)", "={RCC}*(1-{TOL})", "Ω", "min", "{RDMIN}",
         "Củ sạc nhận ra thiết bị khi Rd nằm trong khoảng 4,59 - 5,61 kΩ."),
        ("E2", "R1, R2", "Rd cao nhất khi sai số 5 %: R × (1 + sai số)", "={RCC}*(1+{TOL})", "Ω", "max", "{RDMAX}", ""),
        ("E3", "R1, R2", "Nếu jack đã có sẵn 5,1 kΩ mà hàn thêm: hai điện trở song song", "={RCC}/2", "Ω", "min", "{RDMIN}",
         "Cố ý: ra 2,55 kΩ, ngoài khoảng cho phép, củ sạc có thể không ra 5 V. Vì vậy ghi chú trên sơ đồ: chỉ gắn nếu jack chưa có."),
        ("E4", "F1", "Dòng giữ sau khi giảm vì nóng: Ihold × hệ số", "={IHOLD}*{DER}", "mA", "min", "{IPEAK}",
         "Phải lớn hơn dòng đỉnh tổng."),
        ("E5", "F1", "Dự trữ polyfuse: (Ihold × hệ số) / dòng đỉnh", "={#E4}/{IPEAK}", "lần", "min", "1.25",
         "Cần > 1,25 lần để không ngắt nhầm; đạt 1,35 lần. Servo kẹt lâu sẽ làm sụt áp, không ngắt (dòng thấp hơn 4 A)."),
        ("E6", "F1", "Sụt áp trên polyfuse ở dòng đỉnh: I × R", "={IPEAK}/1000*{RPTC}", "V", "max", "0.15", "Khoảng 0,12 V."),
        ("E7", "D1", "Dòng qua 1N5819 so với dòng cho phép", "={IESP}", "mA", "max", "{IDIODE}", "Một phần ba dòng cho phép."),
        ("E8", "D1", "Điện áp ngược 1N5819 (không có đường ngược lên USB nên chỉ 5 V)", "={V5}", "V", "max", "{VRRM}", ""),
        ("E9", "D1", "Điện áp VIN ESP32 ở dòng đỉnh, Vf giả định 0,35 V", "={V5}-{#E6}-{VFD}", "V", "min", "3.3+{VDO}",
         "Cột giới hạn là mức tối thiểu cho bộ điều áp 3,3 V (3,3 V + dropout)."),
        ("E10", "D1", "Điện áp VIN, Vf cận trên của datasheet 0,6 V (ở 1 A)", "={V5}-{#E6}-{VFD1A}", "V", "min", "3.3+{VDO}",
         "Cố ý nêu: nếu Vf thật cao như mức 1 A thì VIN dưới mức tối thiểu. Thực tế dòng 334 mA thấp hơn 1 A nên Vf thấp hơn, nhưng PHẢI đo VIN lúc servo kẹt hoặc Wi-Fi phát (cần > 4,4 V)."),
    ]),
    ("F. Tụ lọc nguồn (C1, C3, C2, C4 - C13, C14, C15)", [
        ("F1", "C1, C3", "Sụt áp ổn định trên thanh 5 V khi servo kẹt: I × R nguồn", "={ISERVO}/1000*{RSRC}", "V", "max", "{DVALLOW}",
         "Khoảng 0,13 V, dưới 0,3 V cho phép."),
        ("F2", "C1, C3", "Tụ nhỏ nhất đỡ xung khởi động servo: I × Δt / ΔV", "={ISERVO}/1000*{DT}*0.000001/{DVALLOW}*1000000", "µF", "max", "{CSERVO}",
         "Cột giới hạn là tụ đang dùng (1000 µF). Giả định Δt = 100 µs; 1000 µF dư khoảng 4,6 lần. Nếu servo vẫn làm ESP32 khởi động lại thì tăng tụ hoặc tách dây nguồn servo."),
        ("F3", "C1, C3", "Điện áp tụ so với định mức: 5 V ≤ 80 % × 16 V", "={V5}", "V", "max", "{VCAP}*{DERCAP}", "Dùng 31 % điện áp định mức."),
        ("F4", "C2, C4 - C13", "Trở kháng tụ 100 nF ở 1 MHz: 1 / (2π f C)", "=1/(2*PI()*{F1M}*0.0000001)", "Ω", "info", "", "Khoảng 1,6 Ω: lọc nhiễu số của IC, đặt sát chân nguồn."),
        ("F5", "C14, C15", "Trở kháng tụ 10 µF ở 1 kHz", "=1/(2*PI()*{F1K}*0.00001)", "Ω", "info", "",
         "Khoảng 16 Ω: lo dải thấp (dòng Wi-Fi ESP32 phát từng đợt) cho HX711; tụ 100 nF ở 1 kHz chỉ cách ly được khoảng 1,6 kΩ."),
        ("F6", "C14, C15", "Trở kháng tụ 100 nF ở 1 kHz (so sánh)", "=1/(2*PI()*{F1K}*0.0000001)", "Ω", "info", "", "Nên cần cả 10 µF lẫn 100 nF song song."),
        ("F7", "C1, C3", "Trở kháng tụ 1000 µF ở 1 kHz", "=1/(2*PI()*{F1K}*0.001)", "Ω", "info", "", "Khoảng 0,16 Ω: giữ điện áp cho xung dòng servo."),
    ]),
]

# ---------- 3. Số liệu từ netlist ----------
def parse_netlist(path):
    BS = chr(92)
    pat = r'[()]|"(?:[^"' + BS + BS + r']|' + BS + BS + r'.)*"|[^\s()]+'
    toks = re.findall(pat, open(path, encoding="utf-8").read())
    pos = 0
    def rd():
        nonlocal pos
        tk = toks[pos]; pos += 1
        if tk == "(":
            l = []
            while toks[pos] != ")":
                l.append(rd())
            pos += 1
            return l
        return tk.strip('"')
    tree = rd()
    find = lambda n, k: [x for x in n if isinstance(x, list) and x and x[0] == k]
    out = []
    for c in find(find(tree, "components")[0], "comp"):
        out.append((find(c, "ref")[0][1], find(c, "value")[0][1]))
    return out

comps = parse_netlist(NET)
cnt = Counter((re.match(r"[A-Z]+", r).group(), v) for r, v in comps if r[0] in "RCDQF" and not r.startswith("J"))

# (nhóm, giá trị trong sơ đồ, tên nhãn, dòng danh sách mua, SL mua hiện ghi, ghi chú)
# SL mua: số con thực sự có trong danh sách mua sau khi cập nhật (gói điện trở tính 10 con mỗi giá trị).
BOM = [
    ("R", "100R", "Điện trở 100 Ω 1/4 W", "29", 10, "Gói mỗi giá trị 10 con"),
    ("R", "330R", "Điện trở 330 Ω 1/4 W", "29", 10, ""),
    ("R", "470R", "Điện trở 470 Ω 1/4 W", "29", 10, "Mới thêm theo bản sửa của Duy (R4)"),
    ("R", "1k", "Điện trở 1 kΩ 1/4 W", "29", 10, ""),
    ("R", "5.1k", "Điện trở 5,1 kΩ 1/4 W", "29", 10, "Chỉ gắn nếu jack USB-C chưa có Rd"),
    ("C", "100nF", "Tụ gốm 100 nF 50 V", "28", 15, "11 vị trí, mua 15 (dư 4)"),
    ("C", "10uF", "Tụ 10 µF (hóa hoặc gốm, ≥ 10 V)", "29b", 5, "Mới thêm theo bản sửa của Duy (C14, C15), mua 5 (dư 3)"),
    ("C", "1000uF/16V", "Tụ hóa 1000 µF 16 V", "27", 2, ""),
    ("D", "1N5819", "Diode Schottky 1N5819", "38", 10, "Gói 10 con"),
    ("Q", "S8050", "Transistor S8050", "12", 20, "Mua tối thiểu 20 con"),
    ("F", "2A PTC", "Polyfuse 2 A", "30", 1, ""),
]

# ---------- 4. Nguồn ----------
SOURCES = [
    ("S8050 TO-92 (MCC)", "https://mccsemi.com/pdf/products/S8050(TO-92)-V1.pdf", "hFE, Vce(sat), Ic tối đa 500 mA", "Đã đọc tóm tắt qua tìm kiếm; datasheet gốc nên mở lại khi chốt"),
    ("SS8050 (onsemi)", "https://www.onsemi.com/download/data-sheet/pdf/ss8050-d.pdf", "Chỉ tham khảo: là SS8050 (800 mA), KHÔNG dùng cho S8050", "Khác linh kiện"),
    ("HX711 (Avia)", "https://wmsc.lcsc.com/wmsc/upload/file/pdf/v2/lcsc/Avia-Semicon-Xiamen-HX711_C43656.pdf", "Mạch ứng dụng có tụ 10 µF và 0,1 µF ở nguồn analog", "Không tìm thấy quy tắc cụ thể ngoài sơ đồ ứng dụng; module thường đã có 100 nF"),
    ("I2C kéo lên (Microchip)", "https://onlinedocs.microchip.com/oxy/GUID-CA6B1F8F-E09D-4780-A52A-CBBF61902464-en-US-4/GUID-33E639B3-FF8F-41AE-A847-751DCACCE377.html", "Công thức Rp(max) = tr / (0,8473 × Cb), Rp(min) = (VDD − VOL) / IOL", "Trùng với UM10204 nhưng chưa đọc UM10204 gốc"),
    ("I2C kéo lên (TI SLVA689)", "https://www.ti.com/document-viewer/lit/html/SLVA689/pullup-resistor-calculation-slva6899380.html", "tr 300 ns Fast-mode, Cb 400 pF, VOL 0,4 V, 3 mA", ""),
    ("Dịch mức BSS138 (NXP AN10441)", "https://www.mouser.com/pdfDocs/AN10441.pdf", "Mạch dịch mức một MOSFET BSS138 cho I2C", "Không lấy được công thức chọn điện trở từ tài liệu này"),
    ("USB-C Rd (Infineon)", "https://community.infineon.com/t5/Knowledge-Base-Articles/Termination-Resistors-Required-for-the-USB-Type-C-Connector/ta-p/253544", "Rd cố định 5,1 kΩ, sink phải có Rd trước khi nguồn ra VBUS", "Chưa đọc USB Type-C Specification gốc"),
    ("ESP32 datasheet (Espressif)", "https://www.espressif.com/sites/default/files/documentation/esp32_datasheet_en.pdf", "Đặc tính DC của chân GPIO", "Số 40 mA lấy từ bản chép lại; mở mục 5.3 / 5.1 của PDF để chốt"),
    ("ESP32 điện áp (Deneyap)", "https://deneyapkart.org/en/docs/elektriksel-ozellikler-esp32-2", "IOH 40 mA, IOL 28 mA ở drive lớn nhất", "Bản chép lại, chưa phải PDF gốc"),
    ("Polyfuse JK30 (bảng dữ liệu)", "https://www.elemon.com.ar/images/productos/hojas-de-datos/polyswitch/30v/jk30.pdf", "JK30-200: giữ 2 A, ngắt 4 A, 30 V, điện trở 0,04 - 0,16 Ω", "Hàng của nhà sản xuất khác họ JK30; cột điện trở chưa chắc đã đúng tiêu đề"),
    ("1N5819 (ST)", "https://www.st.com/en/diodes-and-rectifiers/1n5819.html", "40 V, 1 A, Vf 0,55 V ở 1 A", ""),
    ("1N5819 (Vishay qua DigiKey)", "https://www.digikey.com/en/products/detail/vishay-general-semiconductor-diodes-division/1N5819-E3-73/4764824", "Vf tối đa 0,600 V ở 1 A", ""),
    ("SG90 (TowerPro)", "https://tams.informatik.uni-hamburg.de/lehre/2023ss/vorlesung/es/doc/sg90.pdf", "Mô-men 1,8 kg·cm ở 4,8 V", "Không có dòng kẹt trong datasheet gốc"),
    ("SG90 dòng kẹt", "https://protosupplies.com/product/servo-motor-micro-sg90/", "360 mA đo kẹt", "Lệch với 650 mA ở https://servodatabase.com/servo/yahboom/sg90; lấy 650 mA cho an toàn"),
    ("LED trắng 5 mm", "https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/6283/LED5WHI.pdf", "Vf 2,8 / 3,0 / 3,2 V ở 20 mA, dòng liên tục 20 mA", "Mỗi hãng một bin; khi mua cần xem Vf thật"),
]

# ---------- 5. Dựng file ----------
wb = Workbook()
ws = wb.active
ws.title = "Tính toán"
F = "Arial"
B = Font(name=F, size=10, bold=True)
N = Font(name=F, size=10)
BLUE = Font(name=F, size=10, color="0000FF")
thin = Side(style="thin", color="BFBFBF")
box = Border(left=thin, right=thin, top=thin, bottom=thin)
grey = PatternFill("solid", fgColor="D9D9D9")
lgrey = PatternFill("solid", fgColor="F2F2F2")
wrap = Alignment(wrap_text=True, vertical="top")

ws["A1"] = "TÍNH TOÁN CHỌN LINH KIỆN NHỎ: ĐIỆN TRỞ, TỤ, DIODE, TRANSISTOR, CẦU CHÌ"
ws["A1"].font = Font(name=F, size=13, bold=True)
ws["A2"] = ("Chữ xanh là số nhập (sửa được, mọi công thức tính lại). Loại 'datasheet' có nguồn ở sheet Nguồn; 'giả định' là số nhóm đặt hoặc ước lượng, phải kiểm bằng đo thật. "
            "Cột Kết luận: ĐẠT, SÁT GIỚI HẠN (trong 10 %), KHÔNG ĐẠT. Một số dòng cố ý KHÔNG ĐẠT để chứng minh vì sao đổi giá trị. Số linh kiện lấy từ netlist KiCad của Duy (T07).")
ws["A2"].font = N
ws["A2"].alignment = Alignment(wrap_text=True, vertical="top")
ws.merge_cells("A2:H2")
ws.row_dimensions[2].height = 42

row = 4
ws.cell(row, 1, "1. THAM SỐ").font = B
row += 1
for c, h in enumerate(["Khóa", "Tham số", "Giá trị", "Đơn vị", "Loại", "Nguồn hoặc ghi chú"], 1):
    x = ws.cell(row, c, h); x.font, x.fill, x.border = B, grey, box
    x.alignment = Alignment(horizontal="center", wrap_text=True)
addr = {}
for key, name, val, unit, kind, note in PARAMS:
    row += 1
    for c, v in enumerate([key, name, val, unit, kind, note], 1):
        x = ws.cell(row, c, v)
        x.font = BLUE if c == 3 else N
        x.border = box
        x.alignment = wrap
    addr[key] = f"C{row}"
row += 2
ws.cell(row, 1, "2. TÍNH TOÁN").font = B
row += 1
for c, h in enumerate(["Mã", "Linh kiện (KiCad)", "Phép tính", "Giá trị", "Đơn vị", "Giới hạn", "Kết luận", "Giải thích"], 1):
    x = ws.cell(row, c, h); x.font, x.fill, x.border = B, grey, box
    x.alignment = Alignment(horizontal="center", wrap_text=True)
calc_addr = {}
rows_meta = []   # để kiểm tra bằng Python

def sub(expr, rowno):
    def rep(m):
        k = m.group(1)
        return calc_addr[k[1:]] if k.startswith("#") else addr[k]
    return re.sub(r"\{(#?\w+)\}", rep, expr)

for title, items in GROUPS:
    row += 1
    ws.cell(row, 1, title).font = B
    for c in range(1, 9):
        ws.cell(row, c).fill = lgrey
        ws.cell(row, c).border = box
    for code, part, desc, formula, unit, kind, limit, why in items:
        row += 1
        calc_addr[code] = f"D{row}"
        # giới hạn có thể là chính ô tự tham chiếu (A7): tính trước
        ws.cell(row, 1, code); ws.cell(row, 2, part); ws.cell(row, 3, desc)
        ws.cell(row, 4, sub(formula, row)); ws.cell(row, 5, unit)
        if limit:
            lim = sub(limit, row)
            ws.cell(row, 6, "=" + lim if not re.fullmatch(r"[\d.]+", lim) else float(lim))
        if kind == "max":
            ws.cell(row, 7, f'=IF(D{row}<=F{row},"ĐẠT",IF(D{row}<=F{row}*1.1,"SÁT GIỚI HẠN","KHÔNG ĐẠT"))')
        elif kind == "min":
            ws.cell(row, 7, f'=IF(D{row}>=F{row},"ĐẠT",IF(D{row}>=F{row}*0.9,"SÁT GIỚI HẠN","KHÔNG ĐẠT"))')
        else:
            ws.cell(row, 7, "tham khảo")
        ws.cell(row, 8, why)
        for c in range(1, 9):
            x = ws.cell(row, c)
            x.font, x.border, x.alignment = N, box, wrap
        ws.cell(row, 4).number_format = "0.00"
        ws.cell(row, 6).number_format = "0.00"
        rows_meta.append(row)
res_first = rows_meta[0]
ws.conditional_formatting.add(f"G{res_first}:G{row}", FormulaRule(formula=[f'G{res_first}="KHÔNG ĐẠT"'], fill=PatternFill("solid", bgColor="F8CBAD"), font=Font(bold=True, color="9C0006")))
ws.conditional_formatting.add(f"G{res_first}:G{row}", FormulaRule(formula=[f'G{res_first}="SÁT GIỚI HẠN"'], fill=PatternFill("solid", bgColor="FFE699")))
ws.conditional_formatting.add(f"G{res_first}:G{row}", FormulaRule(formula=[f'G{res_first}="ĐẠT"'], fill=PatternFill("solid", bgColor="C6E0B4")))
for col, w in zip("ABCDEFGH", (9, 24, 52, 12, 9, 12, 16, 70)):
    ws.column_dimensions[col].width = w
ws.freeze_panes = "A4"

# ---- sheet Đối chiếu BOM ----
wb2 = wb.create_sheet("Đối chiếu BOM")
hdr = ["Linh kiện", "Giá trị trong sơ đồ", "Số vị trí trong sơ đồ", "SL mua trong danh sách", "Còn dư", "Kết luận", "Dòng ở danh sách linh kiện", "Ghi chú"]
for c, h in enumerate(hdr, 1):
    x = wb2.cell(1, c, h); x.font, x.fill, x.border = B, grey, box
    x.alignment = Alignment(horizontal="center", wrap_text=True)
for i, (grp, val, label, line, buy, note) in enumerate(BOM, 2):
    need = cnt.get((grp, val), 0)
    vals = [label, val, need, buy, f"=D{i}-C{i}", f'=IF(D{i}>=C{i},"ĐỦ","THIẾU")', line, note]
    for c, v in enumerate(vals, 1):
        x = wb2.cell(i, c, v); x.font = BLUE if c in (3, 4) else N; x.border = box; x.alignment = wrap
n_end = len(BOM) + 1
wb2.cell(n_end + 2, 1, "SL mua tính theo số con thực sự có trong danh sách linh kiện (gói điện trở: 10 con mỗi giá trị). Nguồn số vị trí: netlist Duy_tra_ket_qua/kicad_t07_output/TramDungCu_T07.net, đọc khi chạy script.").font = N
for col, w in zip("ABCDEFGH", (34, 18, 14, 16, 9, 12, 16, 60)):
    wb2.column_dimensions[col].width = w

# ---- sheet Nguồn ----
wb3 = wb.create_sheet("Nguồn")
for c, h in enumerate(["Tài liệu", "Địa chỉ", "Dùng để", "Độ tin cậy / việc còn lại"], 1):
    x = wb3.cell(1, c, h); x.font, x.fill, x.border = B, grey, box
for i, rec in enumerate(SOURCES, 2):
    for c, v in enumerate(rec, 1):
        x = wb3.cell(i, c, v); x.font, x.border, x.alignment = N, box, wrap
for col, w in zip("ABCD", (30, 80, 60, 60)):
    wb3.column_dimensions[col].width = w

wb.save(OUT)

# ---------- 6. Kiểm tra công thức bằng Python ----------
cells = {}
for sheet in (ws,):
    for r in sheet.iter_rows():
        for x in r:
            if x.value is not None:
                cells[x.coordinate] = x.value
memo = {}
def V(a):
    if a in memo:
        return memo[a]
    v = cells[a]
    if isinstance(v, str) and v.startswith("="):
        v = ev(v)
    memo[a] = v
    return v
def IF(c, a, b): return a if c else b
def AND(*a): return all(a)
def PI(): return math.pi
def ev(f):
    e = re.sub(r"\$?\b([A-Z]{1,2})\$?(\d+)\b", lambda m: f'V("{m.group(1)}{m.group(2)}")', f[1:])
    return eval(e, {"V": V, "IF": IF, "AND": AND, "PI": PI, "MIN": min, "MAX": max})

bad = 0
print(f"{'mã':4} {'giá trị':>10} {'giới hạn':>10}  kết luận")
for r in rows_meta:
    code = ws.cell(r, 1).value
    val = V(f"D{r}")
    lim = V(f"F{r}") if f"F{r}" in cells else None
    st = V(f"G{r}")
    print(f"{code:4} {val:10.3f} {'' if lim is None else format(lim, '10.3f')}  {st}")
expected_fail = {"A2", "A10", "D4", "E3", "E10"}
for r in rows_meta:
    code = ws.cell(r, 1).value
    st = V(f"G{r}")
    if st == "KHÔNG ĐẠT" and code not in expected_fail:
        print("KHÔNG ĐẠT ngoài dự kiến:", code); bad += 1
    if code in expected_fail and st == "ĐẠT":
        print("Lẽ ra phải không đạt:", code); bad += 1
print("BOM:")
for i, (grp, val, label, line, buy, note) in enumerate(BOM, 2):
    need = cnt.get((grp, val), 0)
    print(f"  {label:36} cần {need:3d}  mua {buy:3d}  {'ĐỦ' if buy >= need else 'THIẾU'}")
    if buy < need or need == 0:
        bad += 1
print("saved", OUT, "| lỗi:", bad)
sys.exit(1 if bad else 0)
