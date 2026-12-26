# Huấn luyện MobileNetV2 trên máy có GPU (WSL), cùng cấu hình với train_colab.ipynb.
# Cài: python3 -m venv ~/venv-ai && ~/venv-ai/bin/pip install "tensorflow[and-cuda]" pillow
# Chạy: ~/venv-ai/bin/python pi/ai/train.py --data /mnt/d/Project/smart-tool-data/dataset_ai/dataset --out /mnt/d/Project/smart-tool-data/model_ai
# Lớp = các thư mục có trong val/ (đủ 7 lớp thì dùng được cho backend; ít hơn chỉ là bản chạy thử).
# Ra: model.keras (train tiếp được), model_int8.tflite, model_fp32.tflite, lop.txt. Chỉ đọc train/ và val/, chưa đụng test/.
import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import tensorflow as tf
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.ai import CLASSES, IMAGE_SIZE as SIZE   # noqa: E402


def doc(thu_muc, lop):
    """Ảnh (N, 224, 224, 3) uint8 và nhãn. Ép vuông bằng PIL đúng như TfliteClassifier của backend."""
    ds = [(f, i) for i, c in enumerate(lop) for f in sorted((thu_muc / c).glob("*.jpg"))]
    with ThreadPoolExecutor(16) as tp:
        x = list(tp.map(lambda m: np.asarray(Image.open(m[0]).convert("RGB").resize((SIZE, SIZE))), ds))
    return np.stack(x), np.array([i for _, i in ds])


def ma_tran(blob, x, y, n):
    it = tf.lite.Interpreter(model_content=blob, num_threads=8)
    it.allocate_tensors()
    i, o = it.get_input_details()[0]["index"], it.get_output_details()[0]["index"]
    m = np.zeros((n, n), int)
    for anh, that in zip(x, y):
        it.set_tensor(i, anh[None].astype(np.float32))
        it.invoke()
        m[that, int(np.argmax(it.get_tensor(o)[0]))] += 1
    return m


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", default="/mnt/d/Project/smart-tool-data/dataset_ai/dataset")
    p.add_argument("--out", default="/mnt/d/Project/smart-tool-data/model_ai")
    p.add_argument("--seed", type=int, default=0, help="đổi hạt giống để xem kết quả dao động bao nhiêu")
    a = p.parse_args()
    data, out = Path(a.data), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    tf.keras.utils.set_random_seed(a.seed)
    print("GPU:", tf.config.list_physical_devices("GPU"), flush=True)

    co = {d.name for d in (data / "val").iterdir() if d.is_dir()}
    assert co <= set(CLASSES), f"thư mục lớp lạ: {co - set(CLASSES)}"
    lop = [c for c in CLASSES if c in co]
    x, y = doc(data / "train", lop)
    xv, yv = doc(data / "val", lop)
    dem = np.bincount(y, minlength=len(lop))
    print("Lớp:", lop, "\nTrain:", dem.tolist(), "Val:", np.bincount(yv).tolist(), flush=True)
    assert dem.all(), "có lớp không có ảnh train"
    nang = {i: len(y) / (len(lop) * d) for i, d in enumerate(dem)}   # bù lớp ít ảnh

    aug = tf.keras.Sequential([tf.keras.layers.RandomFlip("horizontal"), tf.keras.layers.RandomRotation(0.05),
                               tf.keras.layers.RandomZoom(0.1), tf.keras.layers.RandomBrightness(0.2)])
    train = (tf.data.Dataset.from_tensor_slices((x, y)).shuffle(len(y)).batch(32)
             .map(lambda a_, b: (aug(tf.cast(a_, tf.float32), training=True), b)).prefetch(2))
    val = tf.data.Dataset.from_tensor_slices((xv, yv)).batch(32)

    base = tf.keras.applications.MobileNetV2((SIZE, SIZE, 3), include_top=False, weights="imagenet")
    base.trainable = False
    vao = tf.keras.Input((SIZE, SIZE, 3))                       # pixel 0-255
    h = base(tf.keras.layers.Rescaling(1 / 127.5, offset=-1)(vao))
    h = tf.keras.layers.Dropout(0.2)(tf.keras.layers.GlobalAveragePooling2D()(h))
    model = tf.keras.Model(vao, tf.keras.layers.Dense(len(lop), activation="softmax")(h))

    def fit(lr, epochs):
        model.compile(tf.keras.optimizers.Adam(lr), "sparse_categorical_crossentropy", metrics=["accuracy"])
        model.fit(train, validation_data=val, epochs=epochs, class_weight=nang, verbose=2,
                  callbacks=[tf.keras.callbacks.EarlyStopping(patience=3, restore_best_weights=True)])

    fit(1e-3, 12)
    base.trainable = True                                       # tinh chỉnh 30 lớp cuối của mạng nền
    for layer in base.layers[:-30]:
        layer.trainable = False
    fit(1e-5, 8)
    model.save(out / "model.keras")
    (out / "lop.txt").write_text("\n".join(lop) + "\n", encoding="utf-8")

    def dai_dien():   # ~200 ảnh train trải đều mọi lớp
        for i in np.random.default_rng(0).permutation(len(x))[:200]:
            yield [x[i:i + 1].astype(np.float32)]

    for kieu in ("fp32", "int8"):
        conv = tf.lite.TFLiteConverter.from_keras_model(model)
        if kieu == "int8":
            conv.optimizations = [tf.lite.Optimize.DEFAULT]
            conv.representative_dataset = dai_dien
            conv.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
        blob = conv.convert()
        (out / f"model_{kieu}.tflite").write_bytes(blob)
        m = ma_tran(blob, xv, yv, len(lop))
        print(f"\n{kieu}: {len(blob) / 1e6:.2f} MB, val {m.trace() / m.sum():.2%} ({m.trace()}/{m.sum()}). Hàng = thật, cột = đoán:")
        for ten, hang in zip(lop, m):
            print(f"  {ten:18s} {' '.join(f'{v:5d}' for v in hang)}")


if __name__ == "__main__":
    main()
