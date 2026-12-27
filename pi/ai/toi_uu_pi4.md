# MobileNetV2 trên Raspberry Pi 4: có cần tối ưu không?

Ngày 26/12/2026. **Đã đo trên Pi 4 của nhóm** (Rev 1.5, 1,8 GHz, Debian 13, Python 3.13.5, `ai-edge-litert` 2.4.1, backend và Mosquitto đang chạy rảnh).

> Các phép đo dưới đây làm trên model 5 lớp còn có kìm bấm cos. Ngày 26/12 nhóm bỏ món này, trạm còn 6 lớp; số tốc độ vẫn dùng được, model thì phải train lại.

## Kết luận

- **Không cần tối ưu model vì tốc độ.** Model đang dùng (1.0 @224 INT8, 4 luồng) suy luận **14,2 ms** (p95 14,4), mục tiêu ≤ 500 ms. XNNPACK có được dùng.
- **Giữ MobileNetV2 1.0 @224.** Bản 0.75 @224 đáng thử lại khi đã có ảnh camera trạm: trên phép thử khó nó đúng 231/243 so với 221, tin sai 3,7 so với 10, file nhỏ hơn (1,77 so với 2,74 MB). Chưa đổi vì phép thử chỉ có một lớp, một loại nền.
- **Việc đáng làm nằm ngoài tốc độ:** model chưa có lớp khay trống / vật lạ (mục cuối).

## Một lần trả đồ mất thời gian ở đâu

| Bước | Thời gian | Nguồn |
|---|---|---|
| Cân khay báo ổn định | ≥ 1 s, có thể hơn vì còn bộ lọc | Đọc `firmware/common/scale_logic.h` (10 mẫu), chưa đo |
| Chờ đèn sáng (`LAMP_SETTLE`) | 300 ms | Cấu hình |
| Tải ảnh `shot.jpg` qua Wi-Fi | khoảng 170 ms (chậm nhất 196 ms) khi mỗi lần cách nhau 3 s; gọi liên tiếp 59 ms nhưng p95 546 ms | Đo trên Pi, ảnh 1280×720, ~55 KB, Wi-Fi nhà |
| Giải mã + resize | 17 ms (1024×576), 30 ms (1280×720), 65 ms (1920×1080), 334 ms (4000×3000) | Đo trên Pi, ảnh chụp thật đổi cỡ |
| Suy luận | 14 ms | Đo trên Pi |
| Lần đầu sau khởi động | khoảng 1 s: import 715 ms + nạp và chạy đầu 240 ms | Đo trên Pi ngay sau khi bật |

Từ lúc bật đèn đến lúc có kết quả: 300 + 170 + 24 + 14 ≈ **0,5 s**, chưa kể cân. Phần lớn là chờ đèn và tải ảnh; thu nhỏ model tiết kiệm vài ms, người dùng không nhận ra.

## Số đo trên Pi

| Model | Nạp + chạy lần đầu | 1 luồng | 2 luồng | 4 luồng (p95) |
|---|---|---|---|---|
| **1.0 @224 INT8 (đang dùng)** | 240 ms | 45,3 ms | 24,7 ms | **14,2 ms** (14,4) |
| 0.75 @224 INT8 | 25 ms | 34,8 ms | 19,6 ms | 11,4 ms (11,6) |
| 1.0 @224 FP32 | 68 ms | 69,6 ms | 46,3 ms | 33,6 ms (34,0) |
| 0.75 @224 FP32 | 44 ms | 51,3 ms | 33,9 ms | 27,6 ms (29,7) |

- INT8 nhanh gấp khoảng 2,4 lần FP32; 4 luồng nhanh gấp 3,2 lần 1 luồng. Giữ INT8 và `num_threads=4`.
- Cột nạp lần đầu: model đứng đầu gánh thêm phần khởi tạo runtime, nên các dòng không so được với nhau.
- Nhiệt độ lên từ 42 đến 54 °C trong lúc đo, `throttled=0x0`.
- **Chạy liên tục** (1.0 INT8, 4 luồng), sau 2 phút: 83 °C, `throttled=0x80008` (đang bị giới hạn vì nóng), trung vị từ 14,1 lên 15,1 ms. Trạm chỉ suy luận một ảnh mỗi lần trả nên không chạy kiểu này, nhưng nếu đóng Pi vào hộp kín thì nên gắn tản nhiệt.

## Đề xuất

| # | Việc | Được gì | Giá phải trả | Đã làm? |
|---|---|---|---|---|
| 1 | Lúc backend khởi động, nạp model và chạy thử một lần ở luồng riêng | Lần trả đầu bớt khoảng 1 s | Không; vài dòng trong `pi/backend` | Chưa (ngoài phạm vi việc này) |
| 2 | Giữ IP Webcam ở 1280×720 như hiện nay | Giải mã 30 ms; nếu để 4000×3000 sẽ là 334 ms | Ảnh train phải cùng cỡ, cùng `CAMERA_CROP` | Đang đúng |

Không nên: giảm `LAMP_SETTLE` khi chưa thử (ảnh có thể tối hoặc phơi sáng chưa ổn); hạ cỡ ảnh hay dùng hệ số 0.5 (kém rõ); đổi sang kiến trúc khác (tốc độ đã đủ).

## Biến thể đã train thử

Cùng dữ liệu `D:\Project\smart-tool-data\dataset_ai_nen2`, 5 lớp, 3 seed mỗi bản, model INT8. Phép thử khó: 243 ảnh mỏ lết trên nền chăn, không dùng để train. "Tin sai" = đoán sai mà độ tin ≥ 0,8. Số là trung bình 3 seed (trong ngoặc: từng seed).

| Hệ số @ cỡ ảnh | Triệu phép nhân-cộng | MB | Đúng / 243 | Tin sai | FP32 đúng | Suy luận trên Pi, ms |
|---|---|---|---|---|---|---|
| **1.0 @224 (đang dùng)** | 299 | 2,74 | 221 (227, 217, 219) | 10 | 222 | 14,2 (đo) |
| **0.75 @224** | 208 | 1,77 | **231** (230, 231, 233) | 3,7 | 233 | 11,4 (đo) |
| 0.5 @224 | 96 | 1,00 | 198 (188, 195, 210) | 22 | 213 | chưa đo |
| 0.35 @224 | 58 | 0,65 | 226 (216, 237, 226) | 6,7 | 232 | chưa đo |
| 1.0 @192 | 220 | 2,74 | 222 (221, 226, 220) | 7,7 | 229 | chưa đo |
| 1.0 @160 | 153 | 2,74 | 211 (214, 209, 209) | 21 | 217 | chưa đo |
| 0.75 @160 | 106 | 1,77 | 219 (217, 217, 224) | 7,7 | 228 | chưa đo |
| 0.5 @160 | 49 | 1,00 | 189 (188, 175, 203) | 26 | 193 | chưa đo |

Đọc bảng này cẩn thận:
- Tập test sạch đúng 840/840 ở mọi biến thể (riêng 1.0 @160 FP32 là 839), nên không phân biệt được gì.
- Phép thử khó chỉ đo "nhận ra mỏ lết trên một nền lạ". Thứ tự 0.35 > 1.0 > 0.5 cho thấy còn nhiều may rủi. Đã dùng nó để so biến thể thì nó không còn là tập kiểm thử sạch.
- **Không đưa các model 5 lớp này vào backend:** backend ánh xạ đầu ra theo danh sách lớp của trạm (nay 6 lớp) nên sẽ đọc sai tên lớp. Vì vậy cũng chưa chạy `evaluate.py` với chúng.
- Nếu sau này đổi sang 0.75 hay cỡ 192/160 thì backend không phải sửa (đọc cỡ ảnh từ model).

## Đã thử tăng phóng/thu và dịch ảnh: không dùng

Ngày 26/12, cùng dữ liệu 5 lớp, 3 seed mỗi bản, model INT8, số là trung bình 3 seed. `RandomZoom(0.1)` là bản đang dùng; "vừa" = zoom (-0,1; 0,5) + dịch 0,1; "mạnh" = zoom (-0,1; 1,0) + dịch 0,15 (số dương là thu nhỏ, viền lấp bằng phản chiếu).

| Phép thử | Đang dùng | Vừa | Mạnh |
|---|---|---|---|
| Mỏ lết nền chăn lạ, đúng / 243 | **221** | 189 | 167 |
| Vật cỡ 12 - 25 % khung trên nền formex mới, đúng / 200 | 163 | 167 | 176 |
| Ảnh test thu còn 1/2, đúng / 200 | 189 | 193 | 195 |
| Ảnh test thu còn 1/3, đúng / 200 | 134 | 127 | 120 |
| Test sạch, đúng / 840 | 840 | 840 | 840 |

Được thêm nhiều nhất 13/200 ở vật nhỏ, mất 54/243 ở nền lạ, nên giữ `RandomZoom(0.1)`. Chưa tách riêng ảnh hưởng của zoom, dịch và kiểu lấp viền. Nếu ảnh trạm cho thấy vật quá nhỏ: hạ giá điện thoại, hoặc nới cỡ vật lúc ghép (`ghep_mot` trong `tools/ghep_nen.py`, đang 25 - 75 %), chưa thử. Script và model: `D:\Project\smart-tool-data\model_ai\phong_thu\`.

## Đối chiếu số người khác (MobileNetV2 1.0 @224)

| Nguồn | INT8 | FP32 | Điều kiện |
|---|---|---|---|
| [XNNPACK README](https://github.com/google/XNNPACK) | 17 ms | 46 ms | C++, ARM64, đa luồng, 2022 |
| [Sch-Stef, benchmark Pi 4B](https://github.com/Sch-Stef/Benchmarking-RaspberryPi4B-JetsonOrinNanoSuper) | 38,5 ms | 43,3 ms | TFLite, 4 luồng, 500 lần |
| [DeepEdgeBench, 2021](https://arxiv.org/abs/2108.09457) | 128 ms | 193 ms | Không tối ưu, trung bình 5.000 ảnh |

- Số của nhóm (14 / 34 ms) thấp hơn cả ba. Một phần có thể do Pi này chạy 1,8 GHz và runtime mới hơn (suy đoán).
- Tham chiếu: MobileNetV3 Large / Small FP32 là 40 / 15 ms (XNNPACK README). [MobileNetV4-Conv-S](https://arxiv.org/abs/2404.10518) nhanh gấp đôi V2 trên Pixel 6, không thấy số Pi. EfficientNet-Lite0: không có số Pi đáng tin.
- Nhiệt: [tài liệu Raspberry Pi](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html) nói nhân ARM bị giảm dần ở 80–85 °C. [Benoit-Cattin 2020](https://arxiv.org/abs/2010.06291) đo suy luận liên tục: có quạt thì thông lượng cao hơn nhiều (tới khoảng 90 %). Trạm chỉ chạy một ảnh mỗi lần trả nên ít có khả năng tự nóng tới mức đó (suy đoán).
- Runtime: `ai-edge-litert` 2.5.0 có wheel `cp313` `manylinux_2_27_aarch64` ([PyPI](https://pypi.org/project/ai-edge-litert/), xem ngày 26/12/2026).

## Cách đo trên Pi

Script `pi/ai/do_pi.py` chỉ đọc model, in ra màn hình, không đụng dịch vụ đang chạy. Bốn model (1.0 và 0.75, INT8 và FP32) đã gom ở `D:\Project\smart-tool-data\model_ai\toi_uu\cho_pi\`. Thay `TEN` và địa chỉ IP cho đúng; chạy trong thư mục gốc repo:

```powershell
ssh TEN@192.168.1.2 "mkdir -p /tmp/do_ai"
```

```powershell
scp -r pi/ai/do_pi.py D:/Project/smart-tool-data/model_ai/toi_uu/cho_pi TEN@192.168.1.2:/tmp/do_ai/
```

```powershell
ssh TEN@192.168.1.2 "cd /tmp/do_ai && ~/tram-venv/bin/python do_pi.py cho_pi/*.tflite"
```

Đo thêm đường lấy ảnh (bật IP Webcam trước, thay đúng IP điện thoại theo `CAMERA_URL` trên Pi):

```powershell
ssh TEN@192.168.1.2 "cd /tmp/do_ai && ~/tram-venv/bin/python do_pi.py cho_pi/a100_224_int8.tflite --url http://IP-DIEN-THOAI:8080/shot.jpg"
```

Đọc kết quả:
- "suy luan 4 luong" p95 ≤ 500 ms là đạt. Nếu INT8 trên 100 ms thì có thể XNNPACK không được dùng, cần xem lại.
- `throttled=0x0` là chưa bị giảm xung hay sụt áp.
- "nap + lan chay dau" là phần việc 1 bỏ được (chưa gồm thời gian import in ở đầu).
- Ảnh giả được dùng khi không có `--url` hay `--jpg`; muốn số giải mã đúng thì đưa một ảnh thật.

## Quan trọng hơn tốc độ: khay trống và vật lạ

- Cho các model 5 lớp xem 885 ảnh **nền trống** (nền ghép, chưa từng train): khoảng 98 % bị đoán là `nhip`, và khoảng 90 % số ảnh có độ tin ≥ 0,8 (bản 1.0 @224).
- Lý do: `val/` không có `khay_trong_vat_la` nên `train.py` bỏ qua 885 ảnh của lớp này.
- Cần: ảnh thật từ camera trạm cho **cả 6 lớp** (không chỉ lớp vật lạ, kẻo model phân biệt "ảnh thật / ảnh ghép" thay vì vật), và thêm nhiều vật lạ thật vào lớp đó ([Outlier Exposure](https://arxiv.org/abs/1812.04606)).
- Độ tin softmax một mình không đủ để từ chối ([Hendrycks và Gimpel](https://arxiv.org/abs/1610.02136)). Backend còn đối chiếu khối lượng với món đang mượn, nên đoán sai thường dẫn tới từ chối hơn là nhận nhầm. Cách chấm [energy score](https://arxiv.org/abs/2010.03759) là việc để sau.
- Sau khi có model 6 lớp: chạy `evaluate.py` ngay trên Pi, vì INT8 trên x86 có thể ra hơi khác trên ARM ([Cruz Romero 2026](https://arxiv.org/abs/2607.23227)).

---

Đã thảo luận với agy: đồng ý không cần thu nhỏ model vì tốc độ; agy nhấn mạnh phải đo trên Pi mới chốt được tốc độ (đã đo), phép thử một lớp không đủ xếp hạng biến thể, và ảnh thật phải có cho mọi lớp. Script train và kết quả từng lượt (`kq.json`): `D:\Project\smart-tool-data\model_ai\toi_uu\`.
