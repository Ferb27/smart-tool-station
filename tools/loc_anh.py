# Lọc ảnh huấn luyện hỏng trước khi chia tập. Chạy trên PC, không cần tải model; chỉ cần Pillow và numpy.
# Chạy: python tools/loc_anh.py --raw D:/Project/smart-tool-data/dataset_raw            (chuyển ảnh hỏng vào D:/Project/smart-tool-data/dataset_raw/_loai/<lý do>/)
#       python tools/loc_anh.py --raw D:/Project/smart-tool-data/dataset_raw --chi-bao  (chỉ in danh sách, không di chuyển)
# Ảnh bị loại chỉ được CHUYỂN sang _loai (không xóa); muốn giữ lại thì chép về thư mục lớp. chia_tap.py bỏ qua _loai.
# Phân tích trong vùng cắt đã lưu (roi.json) nếu có, để mép bàn và nền ngoài khay không làm lệch số đo.
# Lý do loại: mo (nhòe/rung), qua_toi, chay_sang, trung (gần giống ảnh trước trong cùng phiên),
#             khong_thay_vat (dụng cụ mà ảnh trông như khay trống), cham_mep (vật hoặc tay chạm sát mép khung: vật bị cắt
#             hoặc tay thò vào). Hai lý do cuối cần ít nhất một ảnh khay_trong_vat_la cùng phiên làm nền, nếu không thì bỏ qua.
import argparse
import io
import json
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from chup_anh import TIEN_TO

BLUR_RATIO = 0.35     # độ nét thấp hơn 35 % trung vị của cùng lớp thì coi là nhòe (so trong lớp: khay trống vốn ít nét hơn ảnh có vật)
TOI, SANG = 40, 235   # độ sáng trung bình (0..255) ngoài khoảng này là hỏng
TRUNG_BIT = 3         # dHash 64 bit: lệch tối đa ngần này bit thì coi là trùng
KHAC_VAT = 0.01       # dưới 1 % điểm ảnh khác ảnh khay trống thì coi là không có vật
MEP = 0.05            # trên 5 % dải viền ngoài (rộng 4 %) khác nền khay trống thì vật/tay đang chạm mép


def doc_xam(f, crop):
    """Ảnh xám 0..255 (rộng 320) trong vùng cắt."""
    img = Image.open(f).convert("RGB")
    if crop:
        w, h = img.size
        img = img.crop((round(crop[0] * w), round(crop[1] * h), round(crop[2] * w), round(crop[3] * h)))
    img = img.resize((320, max(1, round(320 * img.height / img.width))))
    return np.asarray(img.convert("L")).astype(np.float32)


def do_net(g):
    lap = 4 * g[1:-1, 1:-1] - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:]
    return float(lap.var())


def vien(khac):
    """Tỉ lệ điểm ảnh 'khác nền' trong dải viền ngoài rộng 4 % mỗi cạnh."""
    h, w = khac.shape
    r, c = max(1, round(h * 0.04)), max(1, round(w * 0.04))
    ring = np.ones_like(khac, dtype=bool)
    ring[r:-r, c:-c] = False
    return float(khac[ring].mean())


def dhash(g):
    nho = np.asarray(Image.fromarray(g.astype(np.uint8)).resize((9, 8)), dtype=np.int16)
    d = nho[:, 1:] - nho[:, :-1]
    return (np.sign(d) * (np.abs(d) > 3)).flatten()     # chênh dưới 3 mức xám tính là phẳng, khỏi bị nhiễu làm lệch bit


def loc(raw, crop=None):
    """Trả {file: lý do} cho các ảnh nên loại."""
    ds = {}   # lớp -> [(file, phiên, xám)]
    for lop, tt in TIEN_TO.items():
        for f in sorted((raw / lop).glob(f"{tt}_s??_???.jpg")):
            ds.setdefault(lop, []).append((f, int(f.name.split("_s")[1][:2]), doc_xam(f, crop)))
    tat_ca = [x for v in ds.values() for x in v]
    if not tat_ca:
        return {}
    net = {x[0]: do_net(x[2]) for x in tat_ca}
    trung_vi = {lop: float(np.median([net[x[0]] for x in v])) for lop, v in ds.items()}
    bo = {}
    # nền khay trống theo từng phiên: trung vị các ảnh khay trống của phiên đó
    nen = {}
    for f, s, g in ds.get("khay_trong_vat_la", []):
        nen.setdefault(s, []).append(g)
    nen = {s: np.median(np.stack(v), axis=0) for s, v in nen.items()}
    for lop, anh in ds.items():
        giu = {}   # phiên -> [hash đã giữ]
        for f, s, g in anh:
            m = g.mean()
            if m < TOI:
                bo[f] = "qua_toi"
            elif m > SANG:
                bo[f] = "chay_sang"
            elif lop != "khay_trong_vat_la" and s in nen and nen[s].shape == g.shape and \
                    (khac := np.abs(g - nen[s]) > 25).mean() < KHAC_VAT:
                bo[f] = "khong_thay_vat"
            elif lop != "khay_trong_vat_la" and s in nen and nen[s].shape == g.shape and vien(khac) > MEP:
                bo[f] = "cham_mep"
            elif net[f] < BLUR_RATIO * trung_vi[lop]:
                bo[f] = "mo"
            else:
                h = dhash(g)
                if any(int((h != k).sum()) <= TRUNG_BIT for k in giu.get(s, [])):
                    bo[f] = "trung"
                else:
                    giu.setdefault(s, []).append(h)
    return bo


def tu_kiem_tra():
    rng = np.random.default_rng(0)

    def luu(path, arr):
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(arr.astype(np.uint8)).save(path, "JPEG", quality=95)

    def nen():
        return np.full((120, 160, 3), 150, np.uint8) + rng.integers(0, 6, (120, 160, 3), dtype=np.uint8)

    def vat(x, y):
        a = nen()
        a[y:y + 40, x:x + 50] = (30, 30, 200)
        return a
    with tempfile.TemporaryDirectory() as d:
        raw = Path(d)
        luu(raw / "khay_trong_vat_la" / "lachay_s01_001.jpg", nen())
        tot = [vat(10, 10), vat(80, 60), vat(20, 70), vat(90, 5), vat(40, 40)]
        for i, a in enumerate(tot):
            luu(raw / "kim_cat" / f"kimcat_s01_{i + 1:03d}.jpg", a)
        luu(raw / "kim_cat" / "kimcat_s01_010.jpg", vat(10, 10))                      # trùng ảnh 1
        luu(raw / "kim_cat" / "kimcat_s01_011.jpg", np.zeros((120, 160, 3)))          # tối
        luu(raw / "kim_cat" / "kimcat_s01_012.jpg", np.full((120, 160, 3), 250))      # cháy sáng
        luu(raw / "kim_cat" / "kimcat_s01_013.jpg", nen())                            # không có vật
        mo = np.asarray(Image.fromarray(tot[1]).filter(__import__("PIL.ImageFilter", fromlist=["x"]).GaussianBlur(6)))
        luu(raw / "kim_cat" / "kimcat_s01_014.jpg", mo)                               # nhòe
        luu(raw / "kim_cat" / "kimcat_s01_015.jpg", vat(0, 0))                        # vật chạm mép khung
        kq = {f.name: v for f, v in loc(raw).items()}
        assert kq == {"kimcat_s01_010.jpg": "trung", "kimcat_s01_011.jpg": "qua_toi", "kimcat_s01_012.jpg": "chay_sang",
                      "kimcat_s01_013.jpg": "khong_thay_vat", "kimcat_s01_014.jpg": "mo", "kimcat_s01_015.jpg": "cham_mep"}, kq
    print("tu kiem tra dat")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--raw", default="dataset_raw")
    p.add_argument("--chi-bao", action="store_true", help="chỉ in danh sách, không di chuyển ảnh")
    p.add_argument("--selftest", action="store_true")
    a = p.parse_args()
    if a.selftest:
        return tu_kiem_tra()
    raw = Path(a.raw)
    roi = raw / "roi.json"
    crop = tuple(json.loads(roi.read_text())["crop"] or ()) or None if roi.is_file() else None
    bo = loc(raw, crop)
    dem = {}
    for f, ly_do in bo.items():
        dem.setdefault((f.parent.name, ly_do), 0)
        dem[(f.parent.name, ly_do)] += 1
        print(f"{ly_do:16s} {f.parent.name}/{f.name}")
        if not a.chi_bao:
            dich = raw / "_loai" / ly_do / f.parent.name
            dich.mkdir(parents=True, exist_ok=True)
            shutil.move(str(f), dich / f.name)
    print(f"\nLoại {len(bo)} ảnh" + (" (chỉ báo cáo, chưa di chuyển)" if a.chi_bao else f", đã chuyển vào {raw / '_loai'}"))
    for (lop, ly_do), n in sorted(dem.items()):
        print(f"  {lop:20s} {ly_do:16s} {n}")


if __name__ == "__main__":
    sys.exit(main())
