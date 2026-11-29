# Sơ đồ nguyên lý và nối dây (KiCad)

Trạng thái: **chưa vẽ** (khung thư mục).

Phụ trách: TV2 vẽ sơ đồ nguyên lý toàn hệ trên KiCad (T07), TV3 lập bảng nối chân đế vít và sơ đồ nối dây breadboard (T08); TV1 duyệt. Chi tiết trong `docs/PhanCongNhiemVu.xlsx`.

Mạch **lắp trên breadboard**, ESP32 cắm đế mở rộng cổng vít, không dùng PCB đục lỗ (thiết kế cũ). Vẫn vẽ sơ đồ nguyên lý vì thầy yêu cầu quy trình thiết kế đầy đủ. Nội dung cần có: một ESP32 với RC522, LCD qua BSS138, 2 HX711, servo, LED, DHT11, còi và đèn khay qua S8050, nút báo hỏng; nguồn: jack USB-C → domino → ba nhánh (servo riêng có tụ 1000 µF, thanh nguồn 5 V breadboard, VIN qua 1N5819), polyfuse 2 A, chung GND. Bảng chân: `README.md` gốc, mục 3.2.
