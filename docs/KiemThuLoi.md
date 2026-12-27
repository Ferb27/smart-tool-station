# Kiểm thử lỗi (T43)

Mục tiêu: **không mở sai hộp, không ghi trùng, lỗi pin báo đúng.** Cột "Test tự động" là test đã chạy được không cần phần cứng (`pi/backend/tests/`); cột "Thử trên máy thật" là việc còn phải làm khi lắp xong (T35). Ghi kết quả vào cột cuối.

| # | Tình huống | Hành vi mong đợi | Test tự động | Thử trên máy thật | Kết quả |
|---|---|---|---|---|---|
| 1 | Gửi lặp `eid` (QoS 1 giao lại) | Chỉ xử lý một lần, không mở hộp hai lần | `test_duplicate_eid_ignored`, `test_duplicate_card_event_handled_once`, `test_duplicate_tray_eid_runs_ai_once`, `test_sim_events_reach_sqlite_and_dedup` | Bấm giữ nút / quẹt thẻ nhanh, xem log backend không có dòng lặp | |
| 2 | Ngắt Wi-Fi của ESP32 | Sau khoảng 45 s backend thấy `offline` (Last Will); không cho mượn, đăng ký thẻ; nối lại thì tự `online` | `test_last_will_sets_offline`, `test_borrow_refused`, `test_enroll_timeout_cancel_and_errors` | Tắt Wi-Fi AP 1 phút, đo thời gian web hiện offline; bật lại, xem tự khôi phục và dữ liệu cân không mất | |
| 3 | Rút nguồn ESP32 khi hộp đang mở | Servo khóa lại khi cấp điện; giao dịch hết 30 s thì hủy (chưa lấy gì) hoặc anomaly (lấy lệch), **không trừ kho** nếu chưa chắc | `test_power_cut_box_open_nothing_taken_is_cancelled`, `test_power_cut_after_odd_weight_is_anomaly_not_borrow`, `test_esp32_back_with_locked_weight_finishes_borrow_once` | Mở hộp rồi rút nguồn; cắm lại, hộp phải khóa; kiểm tra hộp có vật bị lấy mà không có giao dịch | |
| 4 | Pi khởi động lại | Dữ liệu còn nguyên (WAL), `retained` khôi phục trạng thái hộp; giao dịch đang `pending` thành anomaly và báo quản lý | `test_retained_box_state_restores_after_restart`, `test_backend_starts_before_broker`, `test_backend_restart_mid_borrow_flags_pending` | `sudo reboot` khi đang rảnh, rồi khi hộp đang mở; web tự nối lại, ESP32 tự nối lại | |
| 5 | Trả nhầm món | Từ chối, LCD báo, hộp không mở | `test_rejections`, `test_wrong_tool_returned_is_rejected` | Mượn kìm cắt, đặt nhíp lên khay | |
| 6 | Bộ tua vít thiếu 1 cây | Từ chối vì khối lượng lệch | `test_screwdriver_set_missing_one_is_rejected` | Lấy một cây ra khỏi bộ rồi đặt lên khay; **đo khối lượng một cây thật** để xem lệch có vượt dung sai 5 g | |
| 7 | Đặt vật lạ (điện thoại, ví, chìa khóa) | AI nhận là `khay_trong_vat_la`, từ chối | `test_rejections` (AI giả) | Đặt từng vật lạ; ghi lại AI có nhận đúng không (cần model thật, T23) | |
| 8 | Đặt lẫn pin và dụng cụ | Từ chối vì khối lượng không khớp món nào | `test_mixing_batteries_and_tool_is_rejected`, `test_return_battery_with_odd_weight_rejected` | Đặt kìm + 2 pin cùng lúc | |
| 9 | Trả thiếu pin | Nhận phần có, ghi nợ phần thiếu, báo quản lý, chặn mượn thêm | `test_return_battery_short_writes_debt_then_repays` | Mượn 3 pin, trả 2, xem nợ và cảnh báo `debt` (Telegram nếu đã cài) | |

## Việc chưa có cách xử lý tự động (ghi nhận để báo cáo)

- **Pi khởi động lại giữa lúc trả đồ** (hộp đang mở để cất đồ vào): giao dịch vẫn là `borrowed`, người đó bị coi là chưa trả dù đã cất. Hệ thống không tự đoán: quản lý kiểm hộp rồi bấm "Ghi đã trả" ở tab Giao dịch (kho được cộng lại; test `test_manual_return_after_restart_mid_return`). Web chưa có nút cho quản lý mở hộp.
- **Pi khởi động lại giữa lúc mượn**: giao dịch thành `anomaly`, quản lý phải kiểm kho và sửa tay; kho không tự trừ.
- Mất mạng giữa chừng không làm mất sự kiện đã gửi (QoS 1) nhưng sự kiện sinh ra **trước khi ESP32 nối được Wi-Fi** thì bị bỏ (đã ghi ở các điểm tồn đọng).
