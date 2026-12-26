# Nhập ảnh chụp tay bằng app máy ảnh vào đúng tên, đúng thư mục lớp (cùng quy ước với chup_anh.py).
# Chạy: python tools/nhap_anh.py --src D:/Project/smart-tool-data/tu_dt/kim_cat --lop kim_cat --phien 1 --out D:/Project/smart-tool-data/dataset_raw
# Thu nhỏ cạnh dài về 1024 px, xoay đúng theo EXIF. Không xóa ảnh gốc.
# --chia 3: chia ảnh (theo thứ tự tên = thứ tự chụp) thành 3 đoạn liền nhau, ghi vào phiên p, p+1, p+2.
import argparse
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).parent))
from chup_anh import TIEN_TO, so_tiep_theo  # noqa: E402

CANH_DAI = 1024


def nhap(src, lop, phien, out, chia=1):
    dich = Path(out) / lop
    dich.mkdir(parents=True, exist_ok=True)
    lech = 0
    files = sorted(f for f in Path(src).iterdir() if f.suffix.lower() in (".jpg", ".jpeg", ".png"))
    for i, f in enumerate(files):
        ph = phien + i * chia // len(files)
        n = so_tiep_theo(dich, TIEN_TO[lop], ph)
        im = ImageOps.exif_transpose(Image.open(f)).convert("RGB")
        if im.height > im.width:   # khay đặt ngang như khung camera trạm
            im = im.rotate(90, expand=True)
        if abs(im.width / im.height - 16 / 9) > 0.1:
            lech += 1
        im.thumbnail((CANH_DAI, CANH_DAI))
        im.save(dich / f"{TIEN_TO[lop]}_s{ph:02d}_{n:03d}.jpg", quality=88)
    return len(files), lech


def tu_kiem_tra():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "a").mkdir()
        Image.new("RGB", (4000, 3000), "gray").save(d / "a" / "x.jpg")
        Image.new("RGB", (1600, 900), "gray").save(d / "a" / "y.png")
        assert nhap(d / "a", "kim_cat", 1, d / "o") == (2, 1)
        assert nhap(d / "a", "kim_cat", 1, d / "o") == (2, 1)   # chạy lại không ghi đè
        ten = sorted(f.name for f in (d / "o" / "kim_cat").iterdir())
        assert ten == [f"kimcat_s01_00{i}.jpg" for i in (1, 2, 3, 4)], ten
        assert max(Image.open(d / "o" / "kim_cat" / ten[0]).size) == 1024
        assert nhap(d / "a", "nhip", 1, d / "o", chia=2) == (2, 1)
        assert sorted(f.name for f in (d / "o" / "nhip").iterdir()) == ["nhip_s01_001.jpg", "nhip_s02_001.jpg"]
    print("tu kiem tra dat")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--src", help="thư mục ảnh chép từ điện thoại")
    p.add_argument("--lop", choices=TIEN_TO)
    p.add_argument("--phien", type=int, default=1)
    p.add_argument("--out", default="dataset_raw")
    p.add_argument("--chia", type=int, default=1, help="chia thành N phiên liền nhau")
    p.add_argument("--selftest", action="store_true")
    a = p.parse_args()
    if a.selftest:
        return tu_kiem_tra()
    if not (a.src and a.lop):
        p.error("cần --src và --lop")
    so, lech = nhap(a.src, a.lop, a.phien, a.out, a.chia)
    print(f"Đã nhập {so} ảnh vào {Path(a.out) / a.lop}")
    if lech:
        print(f"CẢNH BÁO: {lech} ảnh không phải tỉ lệ 16:9. Đặt app máy ảnh về 16:9 để giống khung camera trạm.")


if __name__ == "__main__":
    sys.exit(main())
