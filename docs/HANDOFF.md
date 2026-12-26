# Bàn giao (26/12/2026)

Đọc [AGENTS.md](../AGENTS.md) và [README.md](../README.md) mục 1 trước.

## Việc đang mở

1. **Cân** nhiễu 8 - 10 g, không đổi khi đặt đồ (24/12). Kiểm: load cell bắt một đầu đế một đầu đĩa có đệm, không chạm đế; dây E+ E- A- A+ hàn chắc. Thử đặt chai 500 ml giữa đĩa khay.
2. **AI:** chụp pin 18650 (1 - 4 viên), vật lạ, khay trống, ảnh từ camera trạm; train lại đủ 7 lớp. Model hiện tại: nền lạ còn đoán sai, chưa tự loại được vật lạ.
3. **Pi:** bật hotspot `TramDungCu` (cắm dây mạng trước để không mất SSH), gắn điện thoại camera, đặt `CAMERA_CROP`.
4. **Đèn khay, servo:** điện trở riêng cho từng LED; chỉnh góc 0/90.
5. **Ghép đầu - cuối** mượn - trả, đo độ trễ, công suất, sai số cân.
6. **Tài liệu:** báo cáo cuối, slide, video; cập nhật `tools/parts.json` và hai Google Sheet theo mạch phay và OLED.

## Cách cập nhật thiết bị

- ESP32 không cần cáp: tăng `firmware/station/src/version.h`, `pio run`, `scp` `firmware.bin` tới `/var/lib/tram/ota/esp32.bin`, bấm Cập nhật ở tab Thiết lập.
- Đọc cân qua mạng (trên Pi): `bash ~/can.sh weights "cal show"`.
- Mã trên Pi (`~/smart-tool-station`) không phải git: cập nhật bằng `git archive`/`tar` qua SSH, sao lưu trước; khởi động lại dịch vụ cần người dùng gõ sudo.

## Dữ liệu (ngoài repo, `D:\Project\smart-tool-data\`)

`anh_dt` (ảnh gốc), `dataset_raw` (đã thu nhỏ, chia phiên), `dataset_ai_nen2` (bộ train dùng cho báo cáo tối ưu), `model_ai`, `model_tach_nen`. Train: WSL Ubuntu-24.04, `~/venv-ai`, `pi/ai/train.py`.
