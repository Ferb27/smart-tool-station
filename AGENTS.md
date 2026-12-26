# Quy tắc làm việc (người và AI)

- **Điều phối:** `Ferb27` (TV1). Không dùng GitHub Issues: việc code, AI và tích hợp của TV1 ghi ở [docs/HANDOFF.md](docs/HANDOFF.md); việc của cả nhóm (TV1 - TV5) theo dõi trên Google Sheet phân công.
- **Nguồn sự thật:** [README.md](README.md) (thiết kế, quyết định, tiến độ), [docs/mqtt_spec.md](docs/mqtt_spec.md), [docs/HANDOFF.md](docs/HANDOFF.md). Không dựa vào trí nhớ của session cũ.

## Chỗ để file

| Loại | Chỗ |
|---|---|
| Mã nguồn, tài liệu, sơ đồ | trong repo này (`firmware/`, `pi/`, `web-ui/`, `tools/`, `docs/`) |
| Mạch PCB | `hardware/`; bản mới thì thêm `hardware/pcb_banN/`, không tạo thư mục ngoài repo |
| Ảnh, dataset, model, công cụ tách nền | `D:\Project\smart-tool-data\` (không đưa lên Git) |
| File nháp, file tạm, `TEMP`/`TMP` | `D:\Project\smart-tool-data\_nhap\`, dùng xong thì dọn |
| Bản cũ không còn dùng | `..\_luu_tru\` |

Không ghi gì vào ổ C.

## Quy tắc

- Repo **công khai**: không đưa mật khẩu, token, email, `secrets.h` vào commit.
- Code viết đơn giản kiểu bài lab. Việc làm trên web thì hướng dẫn người dùng tự làm.
- Không sửa `docs/BaoCaoRutGon.*`, không chạy `tools/build_short.js` (bản đã gửi thầy).
- `tools/tasks.py` ghi đè cột trạng thái; không chạy khi Sheet đã có tiến độ.
- Số "đạt" trong báo cáo phải có số đo thật.
- Đổi trạng thái hoặc thiết kế thì cập nhật README mục 1, 3, 6, 7.
