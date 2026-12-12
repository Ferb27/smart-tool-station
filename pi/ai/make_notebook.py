# Sinh train_colab.ipynb từ các ô dưới đây (sửa ô ở đây rồi chạy lại: python make_notebook.py).
import json

CELLS = []


def md(text):
    CELLS.append({"cell_type": "markdown", "metadata": {}, "source": text.strip("\n").splitlines(True)})


def code(text):
    CELLS.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
                  "source": text.strip("\n").splitlines(True)})


md("""
# T23: huấn luyện và chọn model (7 lớp, ảnh 224 x 224)

Chạy trên Google Colab (Runtime > Change runtime type > GPU). **Chưa chạy thử lần nào** (chưa có ảnh): nếu một ô lỗi, sửa tại chỗ và báo lại để cập nhật `make_notebook.py`.

Hợp đồng với `pi/backend/app/ai.py` (xem `pi/ai/README.md`): đầu vào `[1, 224, 224, 3]` nhận pixel 0 - 255 (chuẩn hóa nằm TRONG model), đầu ra 7 xác suất theo thứ tự tên thư mục A-Z, ảnh ép vuông (resize thẳng).

Cần: `dataset.zip` gồm `train/`, `val/`, `test/`, mỗi thư mục có 7 thư mục lớp (xem `docs/HuongDanChupAnh.md`). Tập `test` chỉ dùng ở ô cuối.
""")

code("""
import pathlib, zipfile, time
import numpy as np
import tensorflow as tf
from google.colab import files

uploaded = files.upload()                      # chọn dataset.zip
zipfile.ZipFile(next(iter(uploaded))).extractall("/content")
DATA = pathlib.Path("/content/dataset")
SIZE, BATCH = 224, 32
train = tf.keras.utils.image_dataset_from_directory(DATA / "train", image_size=(SIZE, SIZE), batch_size=BATCH, label_mode="int")
val = tf.keras.utils.image_dataset_from_directory(DATA / "val", image_size=(SIZE, SIZE), batch_size=BATCH, label_mode="int", shuffle=False)
CLASSES = train.class_names
print(CLASSES)
assert CLASSES == ["bo_tua_vit", "khay_trong_vat_la", "kim_cat", "kim_tuot_day", "mo_let", "nhip", "pin_18650"], "thu tu lop sai, xem pi/backend/app/ai.py"
""")

md("## Các model so sánh\nMobileNetV2 hệ số 0,5 và 1,0; EfficientNet-Lite0 (từ Kaggle Models). Mỗi model gồm: lớp chuẩn hóa trong model, mạng nền đóng băng, lớp cuối 7 đầu ra.")

code("""
AUG = tf.keras.Sequential([tf.keras.layers.RandomFlip("horizontal"), tf.keras.layers.RandomRotation(0.05),
                           tf.keras.layers.RandomZoom(0.1), tf.keras.layers.RandomBrightness(0.2)])

train_aug = train.map(lambda x, y: (AUG(x, training=True), y))   # tăng cường ảnh ngoài model, để file TFLite không mang theo

def head(base, rescale):
    x_in = tf.keras.Input((SIZE, SIZE, 3))                  # pixel 0-255
    x = rescale(x_in)
    x = base(x)
    x = tf.keras.layers.GlobalAveragePooling2D()(x) if len(x.shape) == 4 else x
    x = tf.keras.layers.Dropout(0.2)(x)
    return tf.keras.Model(x_in, tf.keras.layers.Dense(len(CLASSES), activation="softmax")(x))

def mobilenet(alpha):
    base = tf.keras.applications.MobileNetV2((SIZE, SIZE, 3), alpha=alpha, include_top=False, weights="imagenet")
    base.trainable = False
    return head(base, tf.keras.layers.Rescaling(1 / 127.5, offset=-1)), base       # MobileNetV2 cần [-1, 1]

MODELS = {"mobilenetv2_1.0": lambda: mobilenet(1.0)}      # thêm "mobilenetv2_0.5": lambda: mobilenet(0.5) nếu cần so sánh
""")

md("""
EfficientNet-Lite0 không có sẵn trong `keras.applications` (chỉ có B0, nặng hơn). Cách thử: cài `tf-models-official` rồi dùng `official.vision.modeling.backbones.EfficientNet` hoặc nạp bản Keras từ Kaggle Models. Nếu phải thử mà không làm được thì **ghi rõ trong báo cáo** lý do. Thêm vào `MODELS` khi có.
""")

code("""
def fit(name):
    model, base = MODELS[name]()
    model.compile(tf.keras.optimizers.Adam(1e-3), "sparse_categorical_crossentropy", metrics=["accuracy"])
    model.fit(train_aug, validation_data=val, epochs=12, callbacks=[tf.keras.callbacks.EarlyStopping(patience=3, restore_best_weights=True)])
    base.trainable = True                                   # tinh chỉnh: mở khóa phần cuối của mạng nền
    for layer in base.layers[:-30]:
        layer.trainable = False
    model.compile(tf.keras.optimizers.Adam(1e-5), "sparse_categorical_crossentropy", metrics=["accuracy"])
    model.fit(train_aug, validation_data=val, epochs=8, callbacks=[tf.keras.callbacks.EarlyStopping(patience=3, restore_best_weights=True)])
    return model

trained = {name: fit(name) for name in MODELS}
""")

md("## Xuất TFLite FP32 và INT8\nINT8 dùng ~200 ảnh `train` làm dữ liệu đại diện. Đầu vào/ra giữ float32 (pixel 0-255) để khớp `ai.py`; phần tính bên trong là INT8.")

code("""
def representative():
    for x, _ in train.unbatch().batch(1).take(200):
        yield [tf.cast(x, tf.float32)]

def export(name, model):
    out = {}
    conv = tf.lite.TFLiteConverter.from_keras_model(model)
    out["fp32"] = conv.convert()
    conv = tf.lite.TFLiteConverter.from_keras_model(model)
    conv.optimizations = [tf.lite.Optimize.DEFAULT]
    conv.representative_dataset = representative
    conv.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
    out["int8"] = conv.convert()
    for kind, blob in out.items():
        pathlib.Path(f"/content/{name}_{kind}.tflite").write_bytes(blob)
        print(name, kind, round(len(blob) / 1e6, 2), "MB")
    return out

exports = {name: export(name, m) for name, m in trained.items()}
""")

md("## So sánh trên tập `val` (chưa dùng `test`)\nĐộ chính xác của file TFLite thật (không phải model Keras), vì lượng tử hóa có thể làm giảm. Thời gian suy luận **đo trên Pi bằng `pi/ai/evaluate.py`**, không phải trên Colab.")

code("""
def tflite_accuracy(blob, ds):
    it = tf.lite.Interpreter(model_content=blob)
    it.allocate_tensors()
    i, o = it.get_input_details()[0], it.get_output_details()[0]
    ok = n = 0
    for x, y in ds.unbatch():
        it.set_tensor(i["index"], tf.cast(x, tf.float32).numpy()[None])
        it.invoke()
        ok += int(np.argmax(it.get_tensor(o["index"])[0]) == int(y))
        n += 1
    return ok / n

for name, kinds in exports.items():
    for kind, blob in kinds.items():
        print(f"{name:18s} {kind:5s} {len(blob)/1e6:6.2f} MB   val acc {tflite_accuracy(blob, val)*100:.1f}%")
""")

md("""
## Chọn model và đánh giá cuối

1. Nếu INT8 của model mặc định đạt ≥ 90 % trên `val` thì dừng; không đạt mới thêm model khác và chọn cái **nhỏ nhất** đạt. Tải file về: `files.download("/content/<tên>_int8.tflite")`.
2. Chép thành `pi/ai/model.tflite` (đã nằm ngoài Git nếu quá lớn; kiểm tra `.gitignore`).
3. Trên Pi (hoặc máy có `tensorflow`), chạy `python pi/ai/evaluate.py --data dataset/test --model int8=model.tflite --model fp32=<tên>_fp32.tflite` để có độ chính xác trên **tập test**, ma trận nhầm lẫn, thời gian 100 lần và RAM (T40).
4. Dưới 90 % thì xem ma trận nhầm lẫn để biết lớp nào lẫn với lớp nào, bổ sung ảnh cho các lớp đó (T22) rồi chạy lại.
""")

nb = {"cells": CELLS, "metadata": {"accelerator": "GPU", "colab": {"provenance": []},
      "kernelspec": {"display_name": "Python 3", "name": "python3"}}, "nbformat": 4, "nbformat_minor": 5}
json.dump(nb, open("train_colab.ipynb", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("Da tao train_colab.ipynb:", len(CELLS), "o")
