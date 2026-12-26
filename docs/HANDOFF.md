# Bàn giao (26/12/2026)

Đọc [AGENTS.md](../AGENTS.md) và [README.md](../README.md) mục 1 trước.

## Việc đang mở

Chia hai mảng để hai session không sửa trùng file.

### Phần mềm và tích hợp (`firmware/`, `pi/backend/` trừ `app/ai.py`, `web-ui/`, `docs/mqtt_spec.md`)

1. **Cân** nhiễu 8 - 10 g, không đổi khi đặt đồ (24/12). Người dùng kiểm: load cell bắt một đầu đế một đầu đĩa có đệm, không chạm đế; dây E+ E- A- A+ hàn chắc; đặt chai 500 ml giữa đĩa khay. Cân hộp chưa hiệu chuẩn thì web từ chối mượn.
2. **Pi:** bật hotspot `TramDungCu` (cắm dây mạng trước để không mất SSH), gắn điện thoại camera, đặt `CAMERA_CROP`, đổi mật khẩu Pi (đang yếu).
3. **Ghép đầu - cuối** mượn - trả (T35), đo độ trễ, công suất, sai số cân.
4. **Lỗ hổng đã biết:** Pi khởi động lại giữa lúc trả đồ thì giao dịch vẫn là `borrowed`; web chưa có nút "ghi đã trả" cho quản lý (`docs/KiemThuLoi.md`).
5. **Đèn khay, servo:** điện trở riêng cho từng LED; chỉnh góc 0/90; cân khối lượng kìm bấm cos và mỏ lết.

### AI (`pi/ai/`, `pi/backend/app/ai.py`, `tools/` phần ảnh và dataset)

1. **Ảnh còn thiếu:** pin 18650 (1 - 4 viên, mỗi số lượng 50 - 75 ảnh), vật lạ (khoảng 100 ảnh, 8 - 10 món), ảnh từ camera trạm cho cả 7 lớp (khoảng 150 mỗi lớp, ít nhất 3 buổi, giữ riêng một buổi để test). Cố định giá điện thoại, độ cao, đèn, `CAMERA_CROP` trước khi chụp.
2. **`tools/ghep_nen.py`** chưa ghép được vật lạ: cần tách vật lạ rồi ghép như dụng cụ, chỉ lấy nền từ `anh_dt/nen`.
3. **Train lại đủ 7 lớp:** tăng phóng/thu và dịch ảnh trong `pi/ai/train.py` (vật nhỏ còn một nửa thì đúng 189/200).
4. **Sau khi có bộ test từ trạm:** thử lại MobileNetV2 0.75, chỉnh ngưỡng 0,8, cân nhắc lấy đa số 2 - 3 khung. Chi tiết số đo: `pi/ai/toi_uu_pi4.md`.
5. **Pi nóng khi chạy liên tục:** mẫu cuối 85 °C, giảm xung, suy luận 15,9 ms; phép đo dừng giữa chừng và chưa ghi vào báo cáo.

Điểm `val` 100 % chụp cùng buổi, cùng nền với train nên không dùng làm độ chính xác thật. Người dùng đã chọn giữ MobileNetV2 (DINOv2 chậm hơn khoảng 35 lần trên máy bàn).

### Tài liệu (làm sau)

Báo cáo cuối, slide, video; cập nhật `tools/parts.json` và hai Google Sheet theo mạch phay và OLED.

## Cách cập nhật thiết bị

- ESP32 không cần cáp: tăng `firmware/station/src/version.h`, `pio run`, `scp` `firmware.bin` tới `/var/lib/tram/ota/esp32.bin`, bấm Cập nhật ở tab Thiết lập.
- Đọc cân qua mạng (trên Pi): `bash ~/can.sh weights "cal show"`.
- Mã trên Pi (`~/smart-tool-station`) không phải git: cập nhật bằng `git archive`/`tar` qua SSH, sao lưu trước; khởi động lại dịch vụ cần người dùng gõ sudo.

## Dữ liệu (ngoài repo, `D:\Project\smart-tool-data\`)

`anh_dt` (ảnh gốc), `dataset_raw` (đã thu nhỏ, chia phiên), `dataset_ai_nen2` (bộ train dùng cho báo cáo tối ưu), `model_ai`, `model_tach_nen`. Train: WSL Ubuntu-24.04, `~/venv-ai`, `pi/ai/train.py`.
