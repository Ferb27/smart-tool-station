# Tạo ảnh nền cho tools/ghep_nen.py: tấm formex trắng gần sạch (khay đặt trên module cân) và,
# cùng số lượng, nền đủ kiểu (trơn, sọc, ô, loang, hình khối, giấy có chữ) để model bớt dựa vào nền.
# Đo 26/12: nền chăn lạ (243 ảnh mỏ lết) chỉ formex đúng 67-72 %, thêm nền đủ kiểu đúng 91-93 %.
# Chạy: python tools/tao_nen_formex.py --map D:/Project/smart-tool-data/anh_dt/_nguon_nen --out D:/Project/smart-tool-data/anh_dt/nen
# --map: bản quét bụi, xước CC0 của ambientCG.com (SurfaceImperfections014-016, Scratches003), ảnh Color 1K.
# shortcut: màu và độ bẩn chọn theo mắt; khi có ảnh khay trống chụp từ camera trạm thì dùng ảnh đó thay.
import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

NGANG, CAO = 1920, 1080


def lop_ban(f, rng):
    """Cắt ngẫu nhiên một mảng CAO x NGANG từ bản quét, trả về mức xám float."""
    canh = int(rng.integers(NGANG, 2800))
    im = Image.open(f).convert("L").resize((canh, canh), Image.Resampling.BICUBIC).rotate(90 * int(rng.integers(4)))
    x, y = int(rng.integers(canh - NGANG + 1)), int(rng.integers(canh - CAO + 1))
    a = np.asarray(im.crop((x, y, x + NGANG, y + CAO)), np.float32)
    return a[:, ::-1] if rng.random() < 0.5 else a


def tao(bui, xuoc, rng):
    yy, xx = np.mgrid[0:CAO, 0:NGANG].astype(np.float32)
    goc = rng.uniform(0, 2 * np.pi)
    sang = ((xx / NGANG - 0.5) * np.cos(goc) + (yy / CAO - 0.5) * np.sin(goc)) * rng.uniform(3, 18)   # đèn lệch một phía
    a = (rng.uniform(212, 242) + rng.uniform(-2, 2, 3).astype(np.float32)) + sang[..., None]
    b = lop_ban(bui[rng.integers(len(bui))], rng)   # đốm bụi: chỗ tối hơn trung bình của bản quét
    a = a * (1 - np.clip(1 - b / b.mean(), 0, 1) * rng.uniform(0.0, 0.05))[..., None]
    x = lop_ban(xuoc[rng.integers(len(xuoc))], rng)   # vết xước: nét sáng trên nền đen -> nét xám trên formex
    a = a * (1 - np.clip(x / 255, 0, 1) * rng.uniform(0.0, 0.08))[..., None]
    hat = rng.normal(0, rng.uniform(0.6, 1.8), (CAO, NGANG)).astype(np.float32)
    a += hat[..., None]
    vun = np.zeros((CAO, NGANG), np.uint8)   # vụn li ti
    n = int(rng.integers(0, 25))
    vun[rng.integers(0, CAO - 4, n), rng.integers(0, NGANG - 4, n)] = 255
    m = Image.fromarray(vun).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(1))
    a *= (1 - np.asarray(m, np.float32) / 255 * rng.uniform(0.1, 0.35))[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def da_dang(so):
    """Lần lượt sinh `so` nền đủ kiểu. Cố ý không có vòng cung như cái chăn dùng làm phép thử."""
    rng = np.random.default_rng(1)

    def mau():
        return tuple(int(v) for v in np.clip(rng.integers(20, 236) + rng.integers(-60, 61, 3), 0, 255))

    def tron():
        return Image.new("RGB", (NGANG, CAO), mau())

    def soc(ca_ro=False):
        a, b, buoc = mau(), mau(), int(rng.integers(30, 250))
        im = Image.new("RGB", (2400, 2400), a)
        d = ImageDraw.Draw(im)
        day = int(buoc * rng.uniform(0.1, 0.6))
        for x in range(0, 2400, buoc):
            d.rectangle([x, 0, x + day, 2400], fill=b)
            if ca_ro:
                d.rectangle([0, x, 2400, x + day], fill=b)
        return im.rotate(rng.uniform(0, 180), Image.Resampling.BILINEAR).crop((240, 660, 240 + NGANG, 660 + CAO))

    def loang():
        z = np.zeros((CAO, NGANG), np.float32)
        for o, he in ((int(rng.integers(3, 9)), 1.0), (int(rng.integers(12, 40)), 0.6), (int(rng.integers(60, 250)), 0.35)):
            nho = Image.fromarray(rng.normal(0, 1, (max(2, o * CAO // NGANG), o)).astype(np.float32))
            z += he * np.asarray(nho.resize((NGANG, CAO), Image.Resampling.BICUBIC))
        t = np.clip(0.5 + z * rng.uniform(0.15, 0.4), 0, 1)[..., None]
        return Image.fromarray((np.array(mau()) * (1 - t) + np.array(mau()) * t).astype(np.uint8))

    def khoi():
        im = loang() if rng.random() < 0.5 else tron()
        d = ImageDraw.Draw(im)
        for _ in range(int(rng.integers(8, 60))):
            x, y, r = rng.integers(0, NGANG), rng.integers(0, CAO), rng.integers(20, 300)
            if rng.random() < 0.3:
                d.ellipse([x - r, y - r // 2, x + r, y + r // 2], fill=mau())
            else:
                d.polygon([(int(x + rng.integers(-r, r)), int(y + rng.integers(-r, r))) for _ in range(int(rng.integers(3, 6)))], fill=mau())
        return im

    def giay():
        nen = int(rng.integers(180, 245))
        im = Image.new("RGB", (NGANG, CAO), (nen, nen, nen - int(rng.integers(0, 25))))
        d = ImageDraw.Draw(im)
        muc = mau()
        for y in range(40, CAO, int(rng.integers(30, 70))):
            x = int(rng.integers(20, 200))
            while x < NGANG - 100 and rng.random() < 0.93:
                dai = int(rng.integers(15, 120))
                d.rectangle([x, y, x + dai, y + int(rng.integers(6, 16))], fill=muc)
                x += dai + int(rng.integers(8, 30))
        return im

    kieu = [tron, soc, lambda: soc(True), loang, khoi, giay]
    for i in range(so):
        a = np.asarray(kieu[i % len(kieu)]().filter(ImageFilter.GaussianBlur(rng.uniform(0, 1.5)))).astype(np.float32)
        a += np.linspace(-40, 40, NGANG)[None, :, None] * rng.uniform(-1, 1) + rng.normal(0, rng.uniform(1, 8), (CAO, NGANG, 1))
        yield Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--map", default="D:/Project/smart-tool-data/anh_dt/_nguon_nen")
    p.add_argument("--out", default="D:/Project/smart-tool-data/anh_dt/nen")
    p.add_argument("--so", type=int, default=60, help="số ảnh mỗi loại (formex, đủ kiểu)")
    a = p.parse_args()
    bui = sorted(Path(a.map).glob("SurfaceImperfections*.jpg"))
    xuoc = sorted(Path(a.map).glob("Scratches*.jpg"))
    if not bui or not xuoc:
        raise SystemExit(f"Thiếu bản quét bụi hoặc xước trong {a.map}")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for i in range(1, a.so + 1):
        im = tao(bui, xuoc, np.random.default_rng(i))
        assert 140 < np.asarray(im).mean() < 250, "nền phải còn là màu trắng ngà"
        im.save(out / f"formex_{i:03d}.jpg", quality=90)
    for i, im in enumerate(da_dang(a.so), 1):
        im.save(out / f"dadang_{i:03d}.jpg", quality=90)
    print(f"Đã tạo {a.so} nền formex và {a.so} nền đủ kiểu vào {out}")


if __name__ == "__main__":
    main()
