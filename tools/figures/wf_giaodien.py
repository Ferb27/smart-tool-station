# Hình bố cục giao diện web (khung dây): (a) trang quản lý, (b) trang sinh viên. Chạy: python wf_giaodien.py
# Phong cách khung dây: ô viền đen mảnh, không tô màu, nhãn chữ hoa ở giữa ô.
from svgkit import Fig

f = Fig("wf_giaodien", 1240, 700)
SW = 1.4


def box(x, y, w, h, l1, l2=None, s1=21, s2=18):
    f.rect(x, y, w, h, fill="#FFFFFF", sw=SW, rx=0)
    if l2:
        f.text(x + w / 2, y + h / 2 - 2, l1, s1, "middle")
        f.text(x + w / 2, y + h / 2 + 24, l2, s2, "middle")
    else:
        f.text(x + w / 2, y + h / 2 + 7, l1, s1, "middle")


# ---------- (a) trang quản lý ----------
box(0, 0, 840, 56, "BẢNG ĐIỀU KHIỂN QUẢN LÝ", s1=24)
for i, t in enumerate(["TỔNG QUAN", "CẢM BIẾN", "GIAO DỊCH", "KHO", "THIẾT LẬP"]):
    box(i * 170, 70, 160, 38, t, s1=18)

box(0, 124, 200, 110, "DỤNG CỤ", "CÒN · ĐANG MƯỢN")
box(0, 254, 200, 110, "QUÁ HẠN", "CHỜ KIỂM TRA")
box(220, 124, 300, 240, "ĐỒ THỊ KHỐI LƯỢNG", "KHAY · NGĂN 1 · NGĂN 2")
box(540, 124, 300, 240, "ĐỒ THỊ NHIỆT ĐỘ", "VÀ ĐỘ ẨM (DHT22)")

box(0, 384, 200, 100, "PIN 18650", "CÒN / SỨC CHỨA")
box(220, 384, 300, 100, "TRẠNG THÁI THIẾT BỊ", "NODE A · NODE B")
box(540, 384, 300, 100, "CẢNH BÁO", "CẦN XỬ LÝ")

box(0, 504, 200, 100, "TỒN KHO", "DỤNG CỤ · PIN")
box(220, 504, 300, 100, "GIAO DỊCH GẦN ĐÂY")
box(540, 504, 300, 100, "THIẾT LẬP", "ĐĂNG KÝ THẺ · SAO LƯU")

f.text(420, 650, "(a) Trang quản lý (máy tính)", 22, "middle", italic=True)

# ---------- (b) trang sinh viên (điện thoại) ----------
X0, W0 = 934, 272
f.rect(X0 - 14, 0, W0 + 28, 604, fill="#FFFFFF", sw=1.8, rx=22)
box(X0, 16, W0, 50, "TRẠM DỤNG CỤ · SINH VIÊN", s1=18)
box(X0, 78, W0, 50, "TÊN · MSSV · MÃ THẺ", s1=19)
box(X0, 140, W0, 100, "ĐANG MƯỢN", "ĐỒNG HỒ ĐẾM NGƯỢC HẠN TRẢ", s2=16)
box(X0, 252, W0, 86, "DỤNG CỤ TRONG TRẠM", "TRẠNG THÁI TỪNG MÓN", s1=19, s2=16)
box(X0, 350, W0, 100, "PIN 18650", "TỒN KHO · ĐANG NỢ", s2=16)
box(X0, 462, W0, 62, "LỊCH SỬ MƯỢN – TRẢ", s1=19)
box(X0, 536, W0, 52, "BÁO HỎNG DỤNG CỤ", s1=19)

f.text(X0 + W0 / 2, 650, "(b) Trang sinh viên (điện thoại)", 22, "middle", italic=True)
f.save()
