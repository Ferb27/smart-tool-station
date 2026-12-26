# Chụp ảnh huấn luyện AI từ điện thoại (IP Webcam) và lưu đúng tên, đúng thư mục lớp.
# Chạy: python tools/chup_anh.py --url http://192.168.1.131:8080 --lop kim_cat --phien 1 --out D:/Project/smart-tool-data/dataset_raw
# Enter = chụp một ảnh; x = xóa ảnh vừa chụp; q = thoát. Chỉ dùng thư viện chuẩn.
import argparse
import re
import sys
import tempfile
import urllib.request
from pathlib import Path

TIEN_TO = {"kim_cat": "kimcat", "kim_bam_cos": "kimbam", "bo_tua_vit": "tuavit",
           "mo_let": "molet", "nhip": "nhip", "pin_18650": "pin", "khay_trong_vat_la": "lachay"}
ANH_NHO = 30_000   # ảnh JPEG 1280x720 dưới ngần này thường là ảnh đen hoặc bị che ống kính


def so_tiep_theo(thu_muc, tien_to, phien):
    """Số thứ tự ảnh kế tiếp của phiên này, nối tiếp ảnh đã có (chạy lại không ghi đè)."""
    mau = re.compile(rf"^{tien_to}_s{phien:02d}_(\d{{3}})\.jpg$")
    da_co = [int(m.group(1)) for f in thu_muc.glob("*.jpg") if (m := mau.match(f.name))]
    return max(da_co, default=0) + 1


def lay_anh(url):
    with urllib.request.urlopen(url.rstrip("/") + "/shot.jpg", timeout=8) as r:
        data = r.read()
    if data[:2] != b"\xff\xd8":
        raise ValueError("Phản hồi không phải ảnh JPEG")
    return data


def tu_kiem_tra():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        assert so_tiep_theo(d, "kimcat", 1) == 1
        (d / "kimcat_s01_001.jpg").touch()
        (d / "kimcat_s01_007.jpg").touch()
        (d / "kimcat_s02_020.jpg").touch()
        assert so_tiep_theo(d, "kimcat", 1) == 8
        assert so_tiep_theo(d, "kimcat", 2) == 21
        assert so_tiep_theo(d, "kimcat", 3) == 1
    print("tu kiem tra dat")


def main():
    sys.stdout.reconfigure(encoding="utf-8")   # in tiếng Việt được cả khi chuyển hướng đầu ra
    p = argparse.ArgumentParser()
    p.add_argument("--url", help="địa chỉ IP Webcam, ví dụ http://192.168.1.131:8080")
    p.add_argument("--lop", choices=TIEN_TO)
    p.add_argument("--phien", type=int, help="số phiên (1, 2, 3...)")
    p.add_argument("--out", default="dataset_raw", help="thư mục gốc, để NGOÀI repo (Drive của nhóm)")
    p.add_argument("--selftest", action="store_true")
    a = p.parse_args()
    if a.selftest:
        return tu_kiem_tra()
    if not (a.url and a.lop and a.phien):
        p.error("cần --url, --lop và --phien")

    thu_muc = Path(a.out) / a.lop
    thu_muc.mkdir(parents=True, exist_ok=True)
    tien_to = TIEN_TO[a.lop]
    n = so_tiep_theo(thu_muc, tien_to, a.phien)
    cuoi = None
    print(f"Lớp {a.lop}, phiên {a.phien:02d}, lưu vào {thu_muc}. Enter = chụp, x = xóa ảnh vừa chụp, q = thoát.")
    while True:
        lenh = input(f"[{n - 1} ảnh] > ").strip().lower()
        if lenh == "q":
            break
        if lenh == "x":
            if cuoi:
                cuoi.unlink()
                print("đã xóa", cuoi.name)
                n -= 1
                cuoi = None
            else:
                print("chưa có ảnh nào để xóa")
            continue
        try:
            data = lay_anh(a.url)
        except Exception as e:
            print("LỖI không lấy được ảnh:", e, "(kiểm tra IP điện thoại, ứng dụng còn bật không)")
            continue
        cuoi = thu_muc / f"{tien_to}_s{a.phien:02d}_{n:03d}.jpg"
        cuoi.write_bytes(data)
        n += 1
        print("đã lưu", cuoi.name, f"({len(data) // 1024} KB)" + ("  CẢNH BÁO: ảnh nhỏ, có thể đen hoặc bị che" if len(data) < ANH_NHO else ""))


if __name__ == "__main__":
    sys.exit(main())
