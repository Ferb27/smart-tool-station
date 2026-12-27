# Ghép nền: tách dụng cụ (và vật lạ) khỏi ảnh chụp ở nhà rồi dán lên nhiều nền, góc, cỡ khác nhau để model khỏi học theo nền.
# Lớp khay trống / vật lạ: khoảng 2/3 là vật lạ ghép, còn lại là nền trống; nền chỉ lấy từ --nen (và nền máy tự tạo).
# Chạy: python tools/ghep_nen.py --raw D:/Project/smart-tool-data/dataset_raw --nen D:/Project/smart-tool-data/anh_dt/nen --out D:/Project/smart-tool-data/dataset_ghep
#       (dùng python của môi trường đã cài onnxruntime-directml)
#       python tools/chia_tap.py --raw D:/Project/smart-tool-data/dataset_ghep --out D:/Project/smart-tool-data/dataset_ai
# Cần: pip install onnxruntime-directml numpy pillow (card đồ họa; không có thì onnxruntime, chậm hơn nhiều),
# và BiRefNet-general-epoch_244.onnx (~930 MB, github.com/danielgatis/rembg/releases/tag/v0.0.0).
# Ảnh nền tên khay*: tự tìm vùng khay (lưu ở <nen>/khung/) và chỉ đặt vật trong lòng khay.
# Chỉ các phiên TRAIN được ghép thêm. Phiên val/test (hai số lớn nhất, như chia_tap.py) giữ nguyên ảnh thật.
import argparse
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

sys.path.insert(0, str(Path(__file__).parent))
from chup_anh import TIEN_TO, so_tiep_theo  # noqa: E402

NGANG, CAO = 1024, 576   # 16:9 như khung camera của trạm
KHAY = "khay_trong_vat_la"


def tai_model(duong_dan, card=None):
    """Trả hàm tach(ảnh RGB) -> mặt nạ L cùng cỡ. Tiền xử lý theo rembg (BiRefNet)."""
    import onnxruntime
    o = onnxruntime.SessionOptions()
    o.enable_mem_pattern = False   # DirectML yêu cầu
    o.execution_mode = onnxruntime.ExecutionMode.ORT_SEQUENTIAL
    # gộp đồ thị làm BiRefNet lỗi 887A0001 trên DirectML
    o.add_session_config_entry("ep.dml.disable_graph_fusion", "1")
    o.graph_optimization_level = onnxruntime.GraphOptimizationLevel.ORT_ENABLE_BASIC
    co = onnxruntime.get_available_providers()
    phien = onnxruntime.InferenceSession(str(duong_dan), o, providers=[
        (p, {"device_id": card}) if card is not None and p.startswith("Dml") else p
        for p in ("DmlExecutionProvider", "CPUExecutionProvider") if p in co])
    print("Tách nền chạy bằng", phien.get_providers()[0], flush=True)
    ten_vao = phien.get_inputs()[0].name

    def tach(im):
        a = np.asarray(im.resize((1024, 1024), Image.Resampling.LANCZOS)).astype(np.float32)
        a = (a / max(a.max(), 1e-6) - (0.485, 0.456, 0.406)) / (0.229, 0.224, 0.225)
        ra = phien.run(None, {ten_vao: a.transpose(2, 0, 1)[None].astype(np.float32)})[0][0, 0]
        ra = 1 / (1 + np.exp(-ra))
        ra = (ra - ra.min()) / max(ra.max() - ra.min(), 1e-6)
        return Image.fromarray((ra * 255).astype(np.uint8)).resize(im.size, Image.Resampling.LANCZOS)
    return tach


def cat_vat(f, tach):
    """Ảnh RGBA chỉ còn dụng cụ; None nếu tách hỏng (vùng tách quá nhỏ hoặc chiếm gần hết ảnh)."""
    im = ImageOps.exif_transpose(Image.open(f)).convert("RGB")
    mat_na = tach(im)
    dac = mat_na.point(lambda p: 255 if p > 128 else 0)
    if not 0.002 < np.asarray(dac).mean() / 255 < 0.6:
        return None
    # ảnh chụp trong khay: máy tách hay lấy cả khay (mảng sáng, không màu) -> bỏ, chỉ giữ ảnh gốc
    # shortcut: vật trắng (phấn, tẩy) cũng bị bỏ, khi có vật lạ trắng thì cần kiểm khác
    hsv = np.asarray(im.convert("HSV"))[np.asarray(dac) > 0]
    if ((hsv[:, 2] > 130) & (hsv[:, 1] < 40)).mean() > 0.5:
        return None
    vat = im.convert("RGBA")
    vat.putalpha(mat_na)
    return vat.crop(dac.getbbox())


def nen_tu_tao(rng):
    mau = rng.integers(60, 211) + rng.integers(-30, 31, 3)   # màu dịu như bàn, giấy, vải
    chuyen = np.linspace(-30, 30, NGANG)[None, :, None] * rng.uniform(-1, 1)
    a = mau + chuyen + rng.normal(0, rng.uniform(2, 12), (CAO, NGANG, 1))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def khung_cua(f):
    """Mặt nạ vùng khay của một ảnh nền (chỉ ảnh tên khay* mới có)."""
    return f.parent / "khung" / (f.stem + ".png")


def cat_khay(im, khung, rng):
    """Cắt khung 16:9 chứa trọn khay, khay chiếm phần lớn ảnh như lúc demo. Trả (ảnh, mặt nạ)."""
    hop = lambda m: m.point(lambda p: 255 if p > 128 else 0).getbbox()
    trai, tren, phai, duoi = hop(khung)
    if duoi - tren > phai - trai:   # khay dọc: xoay cho nằm ngang
        im, khung = im.rotate(90, expand=True), khung.rotate(90, expand=True)
        trai, tren, phai, duoi = hop(khung)
    rong = max(phai - trai, (duoi - tren) * 16 / 9) * rng.uniform(1.0, 1.3)
    cao = rong * 9 / 16
    x = (trai + phai - rong) / 2 + rng.uniform(-0.5, 0.5) * (rong - (phai - trai))
    y = (tren + duoi - cao) / 2 + rng.uniform(-0.5, 0.5) * (cao - (duoi - tren))
    le = int(max(0, -x, -y, x + rong - im.width, y + cao - im.height)) + 1   # thiếu thì kéo dài mép giấy
    im = Image.fromarray(np.pad(np.asarray(im), ((le, le), (le, le), (0, 0)), mode="edge"))
    khung = Image.fromarray(np.pad(np.asarray(khung), le))
    o = (x + le, y + le, x + le + rong, y + le + cao)
    return im.resize((NGANG, CAO), box=o), khung.resize((NGANG, CAO), box=o)


def lay_nen(kho, rng):
    """(ảnh nền 16:9, mặt nạ khay hoặc None). 10 % (hoặc khi chưa có ảnh nền) là nền máy tự tạo;
    còn lại 75 % lấy ảnh khay nếu có."""
    if not kho or rng.random() < 0.1:
        return nen_tu_tao(rng), None
    khay = [f for f in kho if khung_cua(f).is_file()]
    khac = [f for f in kho if f not in khay]
    nhom = khay if khay and (not khac or rng.random() < 0.75) else khac
    f = nhom[rng.integers(len(nhom))]
    im = ImageOps.exif_transpose(Image.open(f)).convert("RGB")
    khung = None
    if f in khay:
        im, khung = cat_khay(im, Image.open(khung_cua(f)).convert("L"), rng)
    else:
        w, h = im.size
        rong = min(w, h * 16 / 9) * rng.uniform(0.5, 1.0)
        cao = rong * 9 / 16
        x, y = rng.uniform(0, w - rong), rng.uniform(0, h - cao)
        im = im.resize((NGANG, CAO), box=(x, y, x + rong, y + cao))
    for lat in (ImageOps.mirror, ImageOps.flip):
        if rng.random() < 0.5:
            im, khung = lat(im), khung and lat(khung)
    return im, khung


def meo(vat, rng, muc=0.12):
    """Méo phối cảnh nhẹ để giả góc nhìn khác."""
    w, h = vat.size
    goc = [(0, 0), (w, 0), (w, h), (0, h)]
    moi = [(x + rng.uniform(-muc, muc) * w, y + rng.uniform(-muc, muc) * h) for x, y in goc]
    x0, y0 = min(x for x, _ in moi), min(y for _, y in moi)
    moi = [(x - x0, y - y0) for x, y in moi]
    a, b = [], []
    for (x, y), (u, v) in zip(moi, goc):
        a += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        b += [u, v]
    co = (int(max(x for x, _ in moi)) + 1, int(max(y for _, y in moi)) + 1)
    return vat.transform(co, Image.Transform.PERSPECTIVE, np.linalg.solve(a, b), Image.Resampling.BICUBIC)


def doi_mau(im, rng):
    im = ImageEnhance.Brightness(im).enhance(rng.uniform(0.7, 1.3))
    return ImageEnhance.Color(im).enhance(rng.uniform(0.8, 1.2))


def ghep_mot(vat, nen, rng, khung=None):
    v = meo(vat, rng)
    if rng.random() < 0.5:
        v = ImageOps.mirror(v)
    v = v.rotate(rng.uniform(0, 360), Image.Resampling.BICUBIC, expand=True)
    v = v.crop(v.getbbox())
    trong = None if khung is None else np.asarray(khung) > 128
    if trong is None:
        ys, xs, co = (0, CAO), (0, NGANG), rng.uniform(0.25, 0.75) * NGANG
    else:   # cỡ và chỗ đặt tính theo khay
        ys, xs = [(int(i.min()), int(i.max()) + 1) for i in np.nonzero(trong)]
        co = rng.uniform(0.3, 0.8) * max(xs[1] - xs[0], ys[1] - ys[0])
    for _ in range(30):
        k = min(co / max(v.size), 0.95 * NGANG / v.width, 0.95 * CAO / v.height)
        rong, cao = max(1, int(v.width * k)), max(1, int(v.height * k))
        x = min(int(rng.integers(xs[0], max(xs[0], xs[1] - rong) + 1)), NGANG - rong)
        y = min(int(rng.integers(ys[0], max(ys[0], ys[1] - cao) + 1)), CAO - cao)
        if trong is None:
            break
        dac = np.asarray(v.getchannel("A").resize((rong, cao))) > 128
        if (trong[y:y + cao, x:x + rong] & dac).sum() >= 0.9 * dac.sum():
            break
        co *= 0.95   # chưa lọt lòng khay: thu nhỏ, thử chỗ khác
    v = v.resize((rong, cao), Image.Resampling.LANCZOS)
    a = v.getchannel("A").filter(ImageFilter.GaussianBlur(1))
    bong = Image.new("L", nen.size)
    bong.paste(a.point(lambda p: int(p * 0.4)), (x + int(rng.integers(-12, 13)), y + int(rng.integers(4, 17))))
    nen = Image.composite(Image.new("RGB", nen.size), nen, bong.filter(ImageFilter.GaussianBlur(8)))
    nen.paste(v.convert("RGB"), (x, y), a)
    return doi_mau(nen, rng)


def ghep(raw, thu_muc_nen, out, he_so, tach, seed=0):
    """Tạo out/<lớp>/ gồm ảnh gốc và ảnh ghép. Trả về ({lớp: số ảnh ghép}, [ảnh tách hỏng])."""
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} đã có dữ liệu. Chọn --out khác hoặc tự xóa thư mục đó rồi chạy lại.")
    goc = {lop: {} for lop in TIEN_TO}
    for lop, tt in TIEN_TO.items():
        for f in sorted((raw / lop).glob(f"{tt}_s??_???.jpg")):
            goc[lop].setdefault(int(f.name.split("_s")[1][:2]), []).append(f)
    phien = sorted({s for p in goc.values() for s in p})
    if len(phien) < 3:
        raise SystemExit(f"Cần ít nhất 3 phiên (chia train/val/test), mới có {phien}")
    train = phien[:-2]
    dung_cu = [l for l in TIEN_TO if l != KHAY]
    # số ảnh lớp khay trống / vật lạ của mỗi phiên = lớp dụng cụ đông nhất
    muc_tieu = {s: max(len(goc[l].get(s, [])) * (1 + he_so) for l in dung_cu) for s in train}
    for lop, theo_phien in goc.items():
        for s in train:
            files = theo_phien.get(s, [])
            them = muc_tieu[s] - len(files) if lop == KHAY else len(files) * he_so
            if (int(files[-1].stem[-3:]) if files else 0) + them > 999:
                raise SystemExit(f"{lop} phiên {s}: vượt 999 ảnh, giảm --he-so")
    for lop, theo_phien in goc.items():
        for s, files in theo_phien.items():
            for f in files:
                (out / lop).mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, out / lop / f.name)

    kho = sorted(f for f in thu_muc_nen.glob("*") if f.suffix.lower() in (".jpg", ".jpeg", ".png"))
    for f in kho:
        if f.name.startswith("khay") and not khung_cua(f).is_file():
            m = tach(ImageOps.exif_transpose(Image.open(f)).convert("RGB"))
            if (np.asarray(m) > 128).mean() > 0.05:   # không thấy khay thì coi như nền thường
                khung_cua(f).parent.mkdir(exist_ok=True)
                m.save(khung_cua(f))
    rng = np.random.default_rng(seed)
    dem, hong, so = {}, [], {}

    def ghep_len_nen(vat):
        nen, khung = lay_nen(kho, rng)
        return ghep_mot(vat, nen, rng, khung)

    def luu(im, lop, s):
        (out / lop).mkdir(parents=True, exist_ok=True)
        if (lop, s) not in so:
            so[lop, s] = so_tiep_theo(out / lop, TIEN_TO[lop], s)
        im.save(out / lop / f"{TIEN_TO[lop]}_s{s:02d}_{so[lop, s]:03d}.jpg", quality=88)
        so[lop, s] += 1
        dem[lop] = dem.get(lop, 0) + 1

    def cac_vat(lop, s):
        files = goc[lop].get(s, [])
        for i, f in enumerate(files, 1):
            vat = cat_vat(f, tach)
            if vat is None:
                hong.append(f)
            else:
                yield vat
            if i % 20 == 0:
                print(f"  {lop} phiên {s}: {i}/{len(files)}", flush=True)

    for lop in dung_cu:
        for s in train:
            for vat in cac_vat(lop, s):
                for _ in range(he_so):
                    luu(ghep_len_nen(vat), lop, s)
    # Lớp khay trống / vật lạ: vật lạ ghép như dụng cụ cho đủ 2/3, phần còn lại là nền trống
    # (lớp này cũng phải thấy đủ loại nền, nếu không model coi "nền lạ" là có dụng cụ).
    for s in train:
        that = len(goc[KHAY].get(s, []))
        vat_la = list(cac_vat(KHAY, s))
        ghep_la = max(0, muc_tieu[s] * 2 // 3 - that) if vat_la else 0
        for i in range(ghep_la):
            luu(ghep_len_nen(vat_la[i % len(vat_la)]), KHAY, s)
        for _ in range(muc_tieu[s] - that - ghep_la):
            luu(doi_mau(lay_nen(kho, rng)[0], rng), KHAY, s)
    return dem, hong


def tu_kiem_tra():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        raw, nen = d / "raw", d / "nen"
        (raw / "kim_cat").mkdir(parents=True)
        nen.mkdir()
        Image.new("RGB", (800, 600), (40, 160, 40)).save(nen / "n.jpg")
        anh = Image.new("RGB", (640, 360), (200, 200, 200))
        anh.paste((200, 0, 0), (200, 100, 400, 200))
        for s in (1, 2, 3):
            anh.save(raw / "kim_cat" / f"kimcat_s{s:02d}_001.jpg")
        Image.new("RGB", (640, 360)).save(raw / "kim_cat" / "kimcat_s01_002.jpg")   # không có vật đỏ -> tách hỏng

        (raw / KHAY).mkdir()
        for s in (1, 2, 3):
            anh.save(raw / KHAY / f"lachay_s{s:02d}_001.jpg")   # vật lạ

        def tach(im):
            a = np.asarray(im).astype(int)
            return Image.fromarray(((a[..., 0] - a[..., 1] > 80) * 255).astype(np.uint8))
        dem, hong = ghep(raw, nen, d / "out", 2, tach)
        assert dem == {"kim_cat": 2, KHAY: 5}, dem
        moi = [np.asarray(Image.open(f)).astype(int) for f in (d / "out" / KHAY).glob("lachay_s01_*.jpg") if f.name != "lachay_s01_001.jpg"]
        assert sum((a[..., 0] - a[..., 1] > 60).mean() > 0.01 for a in moi) == 3, "3 ảnh có vật lạ ghép, 2 ảnh nền trống"
        assert [f.name for f in hong] == ["kimcat_s01_002.jpg"], hong
        ten = sorted(f.name for f in (d / "out" / "kim_cat").iterdir())
        assert ten == [f"kimcat_s01_00{i}.jpg" for i in (1, 2, 3, 4)] + ["kimcat_s02_001.jpg", "kimcat_s03_001.jpg"], ten
        assert Image.open(d / "out" / "kim_cat" / "kimcat_s01_003.jpg").size == (NGANG, CAO)
        try:
            ghep(raw, nen, d / "out", 2, tach)
            raise AssertionError("phải từ chối ghi đè thư mục đã có dữ liệu")
        except SystemExit:
            pass
        # nền khay: tìm được vùng khay, vật ghép nằm trong đó
        khay = Image.new("RGB", (900, 1200), (200, 200, 200))
        khay.paste((150, 0, 0), (150, 300, 750, 900))
        khay.save(nen / "khay_1.jpg")
        ghep(raw, nen, d / "out2", 1, tach)
        assert khung_cua(nen / "khay_1.jpg").is_file()
        rng = np.random.default_rng(0)
        vat = Image.new("RGBA", (300, 80), (0, 0, 255, 255))
        for _ in range(20):
            anh, khung = lay_nen([nen / "khay_1.jpg"], rng)
            if khung is None:
                continue
            a = np.asarray(ghep_mot(vat, anh, rng, khung)).astype(int)
            xanh = a[..., 2] - a[..., 0] > 100
            assert xanh.any() and (np.asarray(khung) > 128)[xanh].mean() > 0.85, "vật phải nằm trong lòng khay"
        # tách dính cả khay (mảng trắng xám) thì bỏ
        Image.new("RGB", (640, 360), (200, 200, 200)).save(d / "khay_dinh.jpg")
        assert cat_vat(d / "khay_dinh.jpg", lambda im: Image.fromarray(np.pad(np.full((100, 100), 255, np.uint8), ((100, 160), (100, 440))))) is None
    print("tu kiem tra dat")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--raw", default="D:/Project/smart-tool-data/dataset_raw", help="ảnh thật đã nhập (tools/nhap_anh.py)")
    p.add_argument("--nen", default="D:/Project/smart-tool-data/anh_dt/nen", help="ảnh các loại nền trống")
    p.add_argument("--out", default="D:/Project/smart-tool-data/dataset_ghep")
    p.add_argument("--he-so", type=int, default=2, help="số ảnh ghép từ mỗi ảnh thật của phiên train")
    p.add_argument("--model", default="D:/Project/smart-tool-data/model_tach_nen/birefnet/BiRefNet-general-epoch_244.onnx")
    p.add_argument("--card", type=int, help="số card DirectML; BiRefNet cần gần 12 GB nên bị treo (887A0006) thì chọn card không nối màn hình")
    p.add_argument("--selftest", action="store_true")
    a = p.parse_args()
    if a.selftest:
        return tu_kiem_tra()
    dem, hong = ghep(Path(a.raw), Path(a.nen), Path(a.out), a.he_so, tai_model(a.model, a.card))
    for lop in TIEN_TO:
        print(f"{lop:20s} ghép thêm {dem.get(lop, 0)}")
    if hong:
        print(f"Tách nền hỏng {len(hong)} ảnh (vẫn giữ ảnh gốc), ví dụ: " + ", ".join(f.name for f in hong[:5]))
    print(f"Xong. Chạy tiếp: python tools/chia_tap.py --raw {a.out} --out D:/Project/smart-tool-data/dataset_ai")


if __name__ == "__main__":
    sys.exit(main())
