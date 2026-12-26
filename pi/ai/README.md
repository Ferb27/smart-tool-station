# Edge AI trên Raspberry Pi 4

Trạng thái: **chưa có dữ liệu, chưa có model.** Phần chạy suy luận (T30) đã viết trong backend, xem `pi/backend/app/ai.py` và mục "Dịch vụ AI" của `pi/backend/README.md`; nó đợi file `pi/ai/model.tflite` từ T23.

Phụ trách: TV1 huấn luyện và viết dịch vụ suy luận (T23, T30); TV4 cài camera điện thoại và thu ảnh (T13, T21); TV5 gán nhãn (T22).

- Bài toán phân loại ảnh 7 lớp: kìm cắt, kìm bấm cos, bộ tua vít, mỏ lết, nhíp, pin 18650, khay trống / vật lạ.
- Ảnh lấy từ **điện thoại dư làm camera IP** (HTTP, `192.168.4.12:8080`), không dùng Picamera2. Ảnh huấn luyện phải chụp bằng đúng điện thoại, độ cao và góc dùng khi demo.
- Suy luận bằng `ai-edge-litert` (Pi Trixie, Python 3.13, không có `tflite-runtime`) hoặc `tflite-runtime` (Python cũ hơn), XNNPACK, TFLite INT8, ảnh 224 × 224. Mặc định MobileNetV2 hệ số 1,0; đạt ≥ 90 % và ≤ 0,5 s (mục tiêu, chưa đo) thì dừng, không đạt mới thử hệ số 0,5, EfficientNet-Lite0 hoặc ảnh 320 × 320.
- Dữ liệu: ≥ 150 ảnh mỗi lớp, chia 70/15/15 theo phiên chụp, gán nhãn bằng cách xếp ảnh vào thư mục theo lớp. Ảnh để ngoài repo (`dataset/` đã nằm trong `.gitignore`).

Cách chụp, đặt tên, duyệt và chia tập ảnh: `docs/HuongDanChupAnh.md`. Chi tiết thiết kế: `README.md` gốc, mục 3.7.

## Hợp đồng giữa huấn luyện (T23) và dịch vụ suy luận (T30)

- File `pi/ai/model.tflite`, đầu vào `[1, 224, 224, 3]` (uint8, int8 hoặc float32 đều đọc được), **nhận pixel 0 - 255**: lớp chia 255 hoặc chuẩn hóa của MobileNetV2/EfficientNet-Lite phải nằm trong model, không để ở phần mã Pi.
- Đầu ra `[1, 7]` xác suất (softmax trong model), thứ tự lớp = tên thư mục xếp A-Z: `bo_tua_vit`, `khay_trong_vat_la`, `kim_bam_cos`, `kim_cat`, `mo_let`, `nhip`, `pin_18650` (Keras `image_dataset_from_directory` xếp đúng thứ tự này).
- Ảnh được **ép về hình vuông** (resize thẳng, không cắt, không giữ tỉ lệ) rồi mới đưa vào model; lúc huấn luyện phải resize giống vậy, nếu không độ chính xác trên Pi sẽ thấp hơn trên Colab.

## Công cụ trong thư mục này

- `train_colab.ipynb` (T23): notebook Colab so MobileNetV2 hệ số 0,5 và 1,0, xuất TFLite FP32 và INT8, in kích thước và độ chính xác trên tập `val`. **Chưa chạy lần nào** (chưa có ảnh). EfficientNet-Lite0 chưa có sẵn trong Keras nên chưa cài vào notebook, xem ghi chú trong đó. File được sinh từ `make_notebook.py` (sửa ô ở đó rồi chạy lại).
- `train.py`: huấn luyện MobileNetV2 1,0 trên máy có GPU (WSL), cùng cấu hình với notebook, lưu thêm `model.keras`; lệnh cài và chạy ở đầu file. Đã chạy thử 5 lớp ngày 24/12.
- `evaluate.py` (T39, T40): đo độ chính xác, ma trận nhầm lẫn, "tin nhầm" (đoán sai mà độ tin cậy ≥ 0,8), thời gian 100 lần và RAM thêm; so được nhiều model một lần, xuất bảng markdown:

```powershell
python pi/ai/evaluate.py --data pi/ai/dataset/test --model int8=pi/ai/model.tflite --model fp32=pi/ai/model_fp32.tflite --out ketqua.md
```

  Chạy trên Pi 4 để số thời gian là thật (cần `ai-edge-litert` hoặc `tflite-runtime`). RAM chỉ đo được trên Linux và là phần tăng thêm khi nạp từng model nối tiếp trong một lần chạy, nên chạy riêng từng model nếu cần số chính xác. Test: `pi/backend/tests/test_evaluate.py` (dùng classifier giả).
