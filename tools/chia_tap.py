# Chia ảnh đã chụp thành train / val / test THEO PHIÊN rồi nén thành dataset.zip cho notebook Colab (pi/ai/train_colab.ipynb).
# Chạy: python tools/chia_tap.py --raw D:/dataset_raw --out D:/dataset_ai
# Phiên có số lớn nhất vào test, lớn thứ hai vào val, còn lại vào train (cùng số phiên cho mọi lớp). Chỉ sao chép, không xóa ảnh gốc.
import argparse
import re
import shutil
import sys
import tempfile
from pathlib import Path

from chup_anh import TIEN_TO

TEN = re.compile(r"^[a-z]+_s(\d{2})_\d{3}\.jpg$")


def chia(raw, out):
    """Sao chép ảnh vào out/dataset/{train,val,test}/<lớp>/. Trả về ({tập: {lớp: số ảnh}}, các phiên theo tập)."""
    phien_cua = {}   # lớp -> {phiên: [file]}
    for lop in TIEN_TO:
        for f in (raw / lop).glob("*.jpg"):
            if m := TEN.match(f.name):
                phien_cua.setdefault(lop, {}).setdefault(int(m[1]), []).append(f)
    tat_ca = sorted({s for p in phien_cua.values() for s in p})
    if len(tat_ca) < 3:
        raise SystemExit(f"Cần ít nhất 3 phiên để chia train/val/test, mới có {tat_ca}")
    tap_cua = {tat_ca[-1]: "test", tat_ca[-2]: "val"}
    dem = {t: {} for t in ("train", "val", "test")}
    dich = out / "dataset"
    if dich.exists():
        shutil.rmtree(dich)
    for lop, theo_phien in phien_cua.items():
        for s, files in theo_phien.items():
            tap = tap_cua.get(s, "train")
            (dich / tap / lop).mkdir(parents=True, exist_ok=True)
            for f in files:
                shutil.copy2(f, dich / tap / lop / f.name)
            dem[tap][lop] = dem[tap].get(lop, 0) + len(files)
    return dem, {"train": [s for s in tat_ca if s not in tap_cua], "val": [tat_ca[-2]], "test": [tat_ca[-1]]}


def tu_kiem_tra():
    with tempfile.TemporaryDirectory() as d:
        raw, out = Path(d) / "raw", Path(d) / "out"
        for lop, tt in (("kim_cat", "kimcat"), ("nhip", "nhip")):
            (raw / lop).mkdir(parents=True)
            for s in (1, 2, 3, 4):
                for i in (1, 2):
                    (raw / lop / f"{tt}_s{s:02d}_{i:03d}.jpg").write_bytes(b"x")
        dem, phien = chia(raw, out)
        assert phien == {"train": [1, 2], "val": [3], "test": [4]}, phien
        assert dem == {"train": {"kim_cat": 4, "nhip": 4}, "val": {"kim_cat": 2, "nhip": 2}, "test": {"kim_cat": 2, "nhip": 2}}, dem
        assert len(list((out / "dataset" / "test" / "nhip").glob("*.jpg"))) == 2
        assert len(list((raw / "nhip").glob("*.jpg"))) == 8      # ảnh gốc còn nguyên
    print("tu kiem tra dat")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--raw", default="dataset_raw", help="thư mục ảnh đã chụp (tools/chup_anh*.py)")
    p.add_argument("--out", default="dataset_ai", help="nơi đặt dataset/ và dataset.zip")
    p.add_argument("--selftest", action="store_true")
    a = p.parse_args()
    if a.selftest:
        return tu_kiem_tra()
    raw, out = Path(a.raw), Path(a.out)
    dem, phien = chia(raw, out)
    print("Phiên:", {t: p for t, p in phien.items()})
    print(f"{'lớp':20s} {'train':>6s} {'val':>5s} {'test':>5s}")
    for lop in TIEN_TO:
        print(f"{lop:20s} {dem['train'].get(lop, 0):6d} {dem['val'].get(lop, 0):5d} {dem['test'].get(lop, 0):5d}")
    thieu = [l for l in TIEN_TO if not all(dem[t].get(l) for t in dem)]
    if thieu:
        print("CẢNH BÁO: lớp thiếu ảnh ở ít nhất một tập:", ", ".join(thieu))
    zip_path = shutil.make_archive(str(out / "dataset"), "zip", root_dir=out, base_dir="dataset")
    print("Đã tạo", zip_path, "- tải file này lên Colab (notebook pi/ai/train_colab.ipynb)")


if __name__ == "__main__":
    sys.exit(main())
