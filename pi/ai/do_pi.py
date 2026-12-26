# Đo tốc độ model trên Pi 4 (xem toi_uu_pi4.md). Chỉ đọc model và ảnh, in ra màn hình, không đụng dịch vụ đang chạy.
#   python do_pi.py models/*.tflite                                  # nạp, giải mã+resize, suy luận 1/2/4 luồng
#   python do_pi.py model.tflite --url http://IP:8080/shot.jpg       # đo thêm thời gian lấy ảnh từ điện thoại
#   python do_pi.py model.tflite --soak 600                          # suy luận liên tục 600 s, xem nóng có chậm không
# Cần ai-edge-litert, numpy, pillow (venv của backend đã có).
import argparse
import io
import os
import platform
import statistics
import subprocess
import time
import urllib.request

t_import = time.perf_counter()
import numpy as np                                                   # noqa: E402
from PIL import Image                                                # noqa: E402
try:
    from ai_edge_litert.interpreter import Interpreter
except ImportError:
    import tensorflow as tf                                          # máy phát triển
    Interpreter = tf.lite.Interpreter
t_import = time.perf_counter() - t_import


def pi_state():
    """Nhiệt độ và cờ throttled (0x0 = chưa từng bị giảm xung). Ngoài Pi thì trả '-'."""
    try:
        return " ".join(subprocess.run(["vcgencmd", c], capture_output=True, text=True).stdout.strip()
                        for c in ("measure_temp", "get_throttled"))
    except OSError:
        return "-"


def ms(fn, n):
    """(trung vị, p95) mili giây của n lần gọi fn."""
    t = []
    for _ in range(n):
        a = time.perf_counter()
        fn()
        t.append((time.perf_counter() - a) * 1000)
    t.sort()
    return statistics.median(t), t[min(n - 1, int(n * 0.95))]


def load(path, threads):
    it = Interpreter(model_path=path, num_threads=threads)
    it.allocate_tensors()
    d = it.get_input_details()[0]
    x = np.random.default_rng(0).integers(0, 256, d["shape"]).astype(d["dtype"])   # pixel ngẫu nhiên đủ để đo giờ

    def run():
        it.set_tensor(d["index"], x)
        it.invoke()
    return run, int(d["shape"][1])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("models", nargs="+")
    p.add_argument("--jpg", help="một ảnh thật từ camera trạm; bỏ trống thì sinh ảnh giả 1024x771")
    p.add_argument("--url", help="đường dẫn shot.jpg của điện thoại")
    p.add_argument("--soak", type=int, default=0, help="giây suy luận liên tục với model đầu tiên, 4 luồng")
    a = p.parse_args()

    print(f"{platform.machine()} python {platform.python_version()}, {os.cpu_count()} nhân, {pi_state()}")
    print(f"import numpy + PIL + runtime: {t_import * 1000:.0f} ms")
    if a.url:
        jpeg = urllib.request.urlopen(a.url, timeout=10).read()
        med, p95 = ms(lambda: urllib.request.urlopen(a.url, timeout=10).read(), 20)
        print(f"lay anh tu dien thoai: {med:.0f} ms (p95 {p95:.0f}), {len(jpeg) // 1024} KB, "
              f"{Image.open(io.BytesIO(jpeg)).size}")
    elif a.jpg:
        with open(a.jpg, "rb") as f:
            jpeg = f.read()
    else:
        b = io.BytesIO()
        Image.effect_noise((1024, 771), 30).convert("RGB").save(b, "JPEG", quality=85)
        jpeg = b.getvalue()

    for path in a.models:
        t0 = time.perf_counter()
        run, size = load(path, 4)
        run()
        first = (time.perf_counter() - t0) * 1000
        med, _ = ms(lambda: np.asarray(Image.open(io.BytesIO(jpeg)).convert("RGB").resize((size, size))), 30)
        print(f"\n{path} ({os.path.getsize(path) / 1e6:.2f} MB, {size}x{size})")
        print(f"  nap + lan chay dau: {first:.0f} ms; giai ma + resize JPEG: {med:.0f} ms")
        for threads in (1, 2, 4):
            run = load(path, threads)[0]
            ms(run, 3)                                               # làm nóng
            med, p95 = ms(run, 50)
            print(f"  suy luan {threads} luong: {med:.1f} ms (p95 {p95:.1f}); {pi_state()}")

    if a.soak:
        run = load(a.models[0], 4)[0]
        print(f"\nsoak {a.soak} s: {a.models[0]}")
        end = time.time() + a.soak
        while time.time() < end:
            t = []
            step = time.time() + 30
            while time.time() < step:
                t.append(ms(run, 1)[0])
            print(f"  trung vi {statistics.median(t):.1f} ms; {pi_state()}", flush=True)


if __name__ == "__main__":
    main()
