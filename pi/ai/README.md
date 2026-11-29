# Edge AI trên Raspberry Pi 4

Trạng thái: **chưa có mã, chưa có dữ liệu, chưa chọn model** (khung thư mục).

Phụ trách: TV1 huấn luyện và viết dịch vụ suy luận (T23, T30); TV4 cài camera điện thoại và thu ảnh (T13, T21); TV5 gán nhãn (T22).

- Bài toán phân loại ảnh 6 lớp: kìm cắt, kìm tuốt dây, bộ tua vít, nhíp, pin 18650, khay trống / vật lạ.
- Ảnh lấy từ **điện thoại dư làm camera IP** (HTTP, `192.168.4.12:8080`), không dùng Picamera2. Ảnh huấn luyện phải chụp bằng đúng điện thoại, độ cao và góc dùng khi demo.
- Suy luận bằng `tflite-runtime` (XNNPACK), TFLite INT8, ảnh 320 × 320. Model chưa chốt: so MobileNetV2 (hệ số 0,5 và 1,0) với EfficientNet-Lite0, chọn model nhỏ nhất đạt ≥ 90 % và ≤ 0,5 s (mục tiêu, chưa đo).
- Dữ liệu: ≥ 150 ảnh mỗi lớp, chia 70/15/15 theo phiên chụp, gán nhãn bằng cách xếp ảnh vào thư mục theo lớp. Ảnh để ngoài repo (`dataset/` đã nằm trong `.gitignore`).

Cách chụp, đặt tên, duyệt và chia tập ảnh: `docs/HuongDanChupAnh.md`. Chi tiết thiết kế: `README.md` gốc, mục 3.7.
