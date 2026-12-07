from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import FormulaRule

import os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "PhanCongNhiemVu.xlsx")

# Thiết kế hiện tại: quầy trả + 1 hộp chứa đồ do MỘT ESP32 điều khiển (hàn trên tấm đồng đục lỗ), 2 load cell, 1 servo, camera là điện thoại dư.
ROLES = [
    ('TV1', 'Nhóm trưởng: viết toàn bộ code (firmware ESP32, backend, web, dịch vụ AI; Claude hỗ trợ) và huấn luyện mô hình AI; tích hợp hệ thống'),
    ('TV2', 'Quầy trả: sơ đồ nguyên lý, hàn mạch quầy và mạch chính trên tấm đồng đục lỗ, hàn dây load cell, nguồn chung, hiệu chuẩn và đo cân khay, thẻ RFID'),
    ('TV3', 'Hộp chứa đồ: sơ đồ nối dây, dựng servo, cân hộp, LED, DHT11, hàn phần hộp vào tấm mạch chính, cơ khí hộp, hiệu chuẩn cân hộp, đếm pin, đo điện'),
    ('TV4', 'Quầy trả và dữ liệu ảnh: cơ khí quầy, camera điện thoại, vật phẩm, thu thập ảnh huấn luyện'),
    ('TV5', 'Raspberry Pi 4 và mạng, mua hàng, gán nhãn ảnh, kiểm thử hệ thống, báo cáo, slide, video'),
]

# khóa: (tuần, người, việc, [khóa phụ thuộc], tiêu chí xong). Mã T01... được gán theo thứ tự.
S = [
 ('mqtt', 1, 'TV1', 'Chốt đặc tả MQTT cho thiết kế 1 ESP32 điều khiển cả quầy trả và hộp (hai nhóm topic kioskA và cabB, hộp dùng slot 1, thêm trường n; Last Will ở lab/ctrl/status) và quyết 4 mục còn mở trong docs/mqtt_spec.md (nội dung LCD chỉ ASCII 16 ký tự, action chỉ unlock/lock, ack riêng, ngưỡng stable < 1 g trong 1 s)', [], 'docs/mqtt_spec.md cập nhật, cả nhóm đã đọc'),
 ('repo', 1, 'TV1', 'Thêm 4 thành viên vào repo GitHub (Ferb27/smart-tool-station), cài môi trường code (PlatformIO hoặc ESP-IDF, Python 3, Claude Code); thống nhất quy ước thư mục và cách nộp file (ảnh mạch, PDF, số đo) vào docs/ hoặc hardware/', [], 'Cả 5 người clone và push được'),
 ('mua', 1, 'TV5', 'Đặt mua linh kiện theo Google Sheet (cột J, K, L), ưu tiên Thế Giới IC; mua đủ trong một đợt: ghi lại hóa đơn và tồn kho. Lưu ý: tấm đồng đục lỗ 9 × 15 cm (mua 2 tấm), header cái 2,54 mm, mỏ hàn (mượn được thì thôi), S8050 mua tối thiểu 20 con, jack USB-C có dây, điện trở 5,1 kΩ × 2, ống co nhiệt, domino', [], 'Đơn hàng đã đặt, danh sách món chưa mua được đã báo nhóm'),
 ('hang', 1, 'TV5', 'Kiểm hàng khi nhận và chạy mục A của docs/hardware_checklist.md: ESP32 đúng WROOM-32 30 chân, chân RATE của HX711, cỡ ren load cell, địa chỉ I2C của LCD, header cái đủ hai hàng 15 chân cho DevKit 30 chân, đo 6 cell pin ≥ 3,0 V và không phồng', ['mua'], 'Mục A điền kết quả, món sai gửi lại'),
 ('pi', 1, 'TV5', 'Cài Raspberry Pi OS 64-bit, SSH khóa công khai; hostapd (SSID TramDungCu, kênh 6) + dnsmasq (192.168.4.1; giữ IP ESP32 .11 và điện thoại camera .12; tram.local); chrony; ufw; Mosquitto (user esp32/backend + ACL); file /etc/tram/env quyền 600; dùng file mẫu trong pi/backend/config/', [], 'Laptop vào Wi-Fi TramDungCu, mở được tram.local, mosquitto_pub/sub đúng ACL; Pi ra Internet qua điện thoại chia sẻ USB (usb0)'),
 ('the', 1, 'TV2', 'Kiểm tra thẻ sinh viên bằng điện thoại có NFC (mục A1: 13,56 MHz hay 125 kHz); nếu không phải 13,56 MHz thì báo nhóm trước khi hàn (đổi sang RDM6300 hoặc mua thẻ MIFARE)', [], 'Kết luận loại thẻ, ảnh chụp kết quả'),
 ('kicad', 1, 'TV2', 'Vẽ sơ đồ nguyên lý toàn hệ trên KiCad theo Bảng 4 của báo cáo rút gọn: một ESP32 với RC522, LCD qua BSS138, 2 HX711, servo, LED, DHT11, còi và đèn khay qua S8050, nút báo hỏng; nguồn: jack USB-C → domino → ba nhánh (servo riêng, thanh nguồn 5 V trên tấm hàn, VIN qua 1N5819), polyfuse 2 A. Bản đầu đã có ở Duy_tra_ket_qua/ (netlist + PDF + bảng chân): cần sửa DHT22 thành DHT11, bỏ chữ Breadboard 830 ở tiêu đề, bỏ điện trở kéo lên 4,7 kΩ ngoài của DHT, đổi điện trở nền đèn khay 220 Ω thành 470 Ω, nộp file .kicad_sch', [], 'File KiCad (.kicad_sch) + PDF, TV1 duyệt'),
 ('noiday', 1, 'TV3', 'Bố trí linh kiện trên tấm đồng đục lỗ theo lưới 2,54 mm (vị trí header ESP32, RC522, LCD, 2 HX711, S8050, BSS138, domino, tụ; đường dây nguồn ≥ 0,5 mm², dây tín hiệu 0,2 - 0,3 mm²) và bảng nối chân; vẽ bố trí mặt trên và mặt dưới; ghi rõ: servo chỉ lấy tín hiệu từ ESP32, nguồn 5 V riêng từ domino, GND chung với ESP32, tụ 1000 µF sát servo; 3,3 V cho RC522, HX711, DHT11 lấy từ chân 3V3', [], 'Bản vẽ/sơ đồ nối dây, TV1 duyệt; chân khớp Bảng 4'),
 ('cokhiB', 1, 'TV3', 'Thiết kế cơ khí hộp chứa đồ: một nắp có bản lề và chốt servo, ngăn pin có vách ngăn nhựa tách khỏi dụng cụ kim loại, khay nhựa chia từng cell, tấm đỡ load cell, chỗ bắt tấm mạch chính bằng đệm nhựa (tổng khối lượng trong hộp kể cả tấm đỡ dưới 0,9 kg)', [], 'Bản vẽ có kích thước, TV1 duyệt'),
 ('cokhiA', 1, 'TV4', 'Thiết kế cơ khí quầy trả: khay trên load cell (tấm đế, long đen đệm, ốc chặn quá tải 1 mm), đèn khay, giá đỡ điện thoại phía trên khay (ghi độ cao và góc, nền khay một màu), chỗ gắn RFID, LCD, nút báo hỏng', [], 'Bản vẽ có kích thước; độ cao và góc camera ghi rõ (ảnh huấn luyện phải chụp đúng vị trí này)'),
 ('vatpham', 1, 'TV4', 'Chuẩn bị 4 dụng cụ nguội và 6 cell pin 18650; cân khối lượng chuẩn từng món, phụ kiện nhẹ nhất, cân từng cell pin lấy m_unit trung bình và độ lệch chuẩn; ghi bảng gửi TV1 để nhập CSDL', [], 'Bảng khối lượng chuẩn + dung sai + m_unit'),
 ('sketch', 1, 'TV1', 'Viết sketch kiểm tra riêng từng module để TV2, TV3 thử trước khi hàn: RC522 đọc UID, LCD hiện chữ, HX711 in giá trị thô, servo mở/khóa, DHT11, LED, còi, đèn khay, nút', [], 'Mỗi module có một sketch chạy được, hướng dẫn nạp ngắn trong firmware/README'),
 ('camdt', 2, 'TV4', 'Cài ứng dụng IP camera cục bộ (ví dụ IP Webcam) trên điện thoại dư: bắt Wi-Fi TramDungCu, IP .12, tắt khóa màn hình và tiết kiệm pin, sạc bằng cổng USB-C còn lại của củ sạc; từ Pi dùng curl lấy ảnh JPEG; đo thời gian lấy một khung hình', ['pi'], 'Pi lấy được ảnh JPEG, ghi độ phân giải và thời gian lấy ảnh'),
 ('dungA', 2, 'TV2', 'Thử từng module bằng sketch của TV1 (mục B của checklist); hàn dây load cell vào HX711 khay (4 dây) và chân header cho module chưa hàn sẵn; hàn tấm mạch chính theo bố trí của T08: header cái cho ESP32, nguồn (polyfuse, domino, tụ, 1N5819), BSS138, S8050 còi và đèn khay, header cho RC522, LCD, HX711 khay, nút', ['kicad', 'hang', 'sketch'], 'Tấm mạch chính và phần quầy chạy được bằng sketch, không chập nguồn (kiểm thông mạch bằng VOM trước khi cấp điện)'),
 ('dungB', 2, 'TV3', 'Hàn dây load cell vào HX711 hộp (4 dây), hàn phần hộp vào tấm mạch chính (header HX711 hộp, dây ra servo nguồn riêng chung GND, LED đỏ/xanh, DHT11) và kiểm tra bằng sketch của TV1', ['noiday', 'hang', 'sketch', 'dungA'], 'Phần hộp chạy được bằng sketch; servo không làm ESP32 khởi động lại'),
 ('giacongB', 2, 'TV3', 'Gia công hộp chứa đồ (Formex 5 mm): nắp, bản lề, chốt servo gắn vào khung cố định, vách ngăn pin, lắp load cell giữa 2 tấm đế; cân tấm đỡ thật và báo TV1', ['cokhiB', 'hang'], 'Hộp lắp xong, tấm đỡ nhẹ, servo không đè lên phần cân (mục C3, C4)'),
 ('giacongA', 2, 'TV4', 'Gia công quầy trả: khay, tấm đế load cell, đèn khay, giá đỡ điện thoại (chắc, không rung), gắn RFID, LCD, nút báo hỏng', ['cokhiA', 'hang'], 'Quầy lắp xong, điện thoại đặt đúng độ cao và góc đã ghi'),
 ('nguon', 2, 'TV2', 'Đi dây nguồn chung: củ sạc 65 W → jack USB-C → domino → ba nhánh (servo riêng có tụ 1000 µF, thanh nguồn 5 V trên tấm hàn, VIN ESP32 qua 1N5819); nối chung GND; đo 5 V đúng cực bằng VOM; đo 5 V khi servo chạy (không tụt dưới 4,7 V); nếu củ không ra 5 V thì hàn 2 điện trở 5,1 kΩ vào CC', ['dungA', 'dungB'], 'ESP32, servo và tấm hàn chạy bằng một nguồn, mục D1, D2 của checklist điền kết quả'),
 ('be', 2, 'TV1', 'Backend khung: FastAPI (uvicorn, systemd Restart=always) phục vụ web và REST/WebSocket cổng 8000, paho-mqtt subscribe lab/#, SQLite WAL, bảng users, tools, transactions, processed_events (hỗ trợ số lượng và nợ pin)', ['mqtt', 'pi'], 'Gửi tin bằng mosquitto_pub thấy xuất hiện trong SQLite; truy cập được http://tram.local:8000'),
 ('fw1', 2, 'TV1', 'Firmware bản 1: đọc UID RC522 (chống lặp 2 s), LCD qua I2C, còi và đèn khay qua S8050, nút báo hỏng (ngắt + chống dội 50 ms); đưa servo về vị trí khóa và bật LED đỏ ngay khi khởi động, mở/khóa servo, LED, DHT11 (cách nhau ≥ 1 s)', ['dungA'], 'Quẹt thẻ hiện UID, còi/đèn/servo theo lệnh Serial, DHT11 đọc được'),
 ('chup', 3, 'TV4', 'Chụp ảnh huấn luyện theo docs/HuongDanChupAnh.md: bằng đúng điện thoại, độ cao, góc, khay và đèn khay bật như khi demo; mỗi lớp ít nhất 150 ảnh, chia thành ít nhất 5 phiên (mỗi phiên dựng lại khay: đổi vị trí, hướng đặt, ánh sáng phòng); 6 lớp: kìm cắt, kìm tuốt dây, bộ tua vít, nhíp, pin 18650 (1 - 4 cell, nhiều kiểu xếp), khay trống / vật lạ (điện thoại, ví, chìa khóa, bút); lưu thẳng vào thư mục đúng lớp, tên file dạng kimcat_s03_017.jpg', ['camdt', 'giacongA', 'vatpham'], 'Thư mục ảnh thô dataset_raw/<lớp>/ có tên file theo quy ước, bảng đếm ảnh từng lớp và từng phiên'),
 ('nhan', 3, 'TV5', 'Duyệt và làm sạch ảnh cho TV1 huấn luyện (không cần phần mềm gán nhãn, nhãn chính là tên thư mục): xem ảnh thu nhỏ từng thư mục, xóa ảnh mờ, vật bị cắt, trùng gần giống, có hai loại lẫn nhau, chuyển ảnh nằm sai thư mục; chia train/val/test 70/15/15 theo phiên chụp (ảnh cùng phiên không nằm ở hai tập) bằng cách chép vào dataset/train, val, test; đếm lại số ảnh. Nhờ TV2, TV3 kiểm chéo mỗi người 2 lớp', ['chup'], 'Bộ dữ liệu 6 lớp sạch dataset/train|val|test/<lớp>/ trên Drive, bảng đếm ảnh, mỗi lớp ≥ 150 ảnh sau khi lọc, ảnh trùng phiên không xuất hiện ở hai tập'),
 ('train', 3, 'TV1', 'Huấn luyện và chọn model (Colab): mặc định MobileNetV2 hệ số 1,0 @ 224, xuất TFLite INT8, đo độ chính xác, kích thước và thời gian suy luận trên Pi 4; đạt ≥ 90 % và ≤ 0,5 s thì chốt, không đạt mới thử hệ số 0,5, EfficientNet-Lite0 hoặc ảnh 320', ['nhan', 'pi'], 'Bảng so sánh model, file .tflite đã chốt trong pi/ai/'),
 ('fw2', 3, 'TV1', 'Firmware bản 2: hai HX711 (khay và hộp, DOUT 34/SCK 32 và DOUT 35/SCK 33): hiệu chuẩn hai điểm (lưu hệ số vào NVS), lọc trung vị 5 mẫu + trung bình trượt, phát hiện ổn định, ngưỡng kích hoạt 5 g ở khay, deadband 1 g và bù trôi điểm 0 ở hộp', ['fw1', 'giacongA'], 'Giá trị hai cân ổn định in ra Serial, tự phát hiện stable'),
 ('calA', 3, 'TV2', 'Hiệu chuẩn và đo thực tế cân khay: vật mẫu 10/50/100/500 g, 5 vị trí trên khay (mục C1), trôi sau 10 phút (C2); ghi bảng số liệu', ['fw2'], 'Sai số ≤ ±2 g ở mọi vị trí; trôi ≤ 1 g'),
 ('calB', 3, 'TV3', 'Hiệu chuẩn và đo thực tế cân hộp: vật mẫu, trôi, tải thật (4 dụng cụ + 6 cell), thả nhẹ vật nặng thử ốc chặn quá tải (C4); lấy một cell ra/vào 20 lần kiểm tra đếm', ['fw2'], 'Sai số ≤ ±2 g, hộp đầy vẫn dưới tải 1 kg'),
 ('rule', 3, 'TV1', 'Backend luật nghiệp vụ: quẹt thẻ → quyền; mượn dụng cụ và mượn pin (1 - 4 cell, hạn mức, tồn kho, mở hộp, hủy nếu quá 30 s); so độ đổi khối lượng của hộp với món đã chọn; loại trùng eid/cid; báo hỏng', ['be'], 'Chạy đúng khi giả lập ESP32 bằng mosquitto_pub'),
 ('auth', 3, 'TV1', 'Đăng nhập (MSSV + PIN băm pbkdf2, mật khẩu quản lý, cookie phiên 8 giờ), phân quyền, luồng đăng ký thẻ mới; web sinh viên và web quản lý dùng giao diện mẫu trong web-ui/, WebSocket đẩy trạng thái', ['be'], 'Đăng nhập đúng vai trò, trạng thái hộp và số pin đổi trên web không cần tải lại trang'),
 ('fw3', 4, 'TV1', 'Firmware bản 3: Wi-Fi + esp-mqtt (QoS 1, Last Will lab/ctrl/status, keepalive 30 s, eid lưu NVS); publish kioskA/card, kioskA/tray, cabB/slot/1/state (retained, kèm n ước lượng); nhận lệnh LCD, đèn, còi, unlock/lock, gửi ack; khởi động lại vẫn khóa', ['fw2', 'mqtt', 'pi'], 'Bản tin đúng đặc tả, khởi động lại vẫn khóa'),
 ('ai', 4, 'TV1', 'Dịch vụ AI trên Pi: backend yêu cầu → bật đèn khay → lấy một khung hình JPEG từ điện thoại (HTTP) → suy luận INT8 → trả {lớp, độ tin cậy}, lưu ảnh kèm eid', ['train', 'be', 'camdt'], 'Một lần trả suy luận ≤ 0,5 s trên Pi'),
 ('tra', 4, 'TV1', 'Luồng trả hoàn chỉnh: khối lượng khay + AI 6 lớp + dung sai; mở hộp, chờ độ tăng khối lượng đúng món, khóa lại; trả pin: đếm n, kiểm tra dung sai, từ chối nếu lẫn dụng cụ, xử lý trả thiếu', ['rule', 'ai', 'fw3'], 'Trả đúng mở đúng, trả sai / thiếu / lẫn bị xử lý đúng'),
 ('tele', 4, 'TV5', 'Tạo Telegram bot và tài khoản email gửi thông báo; lưu token trong /etc/tram/env (không đưa lên Git); thử gửi tin qua đường Internet của điện thoại chia sẻ USB (usb0)', ['pi'], 'Nhận được tin nhắn và email thật từ Pi'),
 ('thongbao', 4, 'TV1', 'Thông báo Telegram/Email (nhắc quá hạn, pin sắp hết, trả thiếu, báo hỏng), sao lưu 02:00 ra USB giữ 7 bản, dọn ảnh quá 30 ngày, nút tắt hệ thống an toàn; thử khôi phục CSDL từ USB', ['rule', 'tele'], 'Nhận thông báo thật, khôi phục thành công từ bản sao lưu'),
 ('ota', 4, 'TV1', 'OTA cho ESP32: Pi phục vụ file .bin, ESP32 tải qua HTTP, kiểm tra SHA-256, rollback nếu lỗi; chỉ cập nhật khi không có giao dịch mở', ['fw3'], 'Cập nhật được qua Wi-Fi và thử rollback'),
 ('ghep', 4, 'TV1', 'Ghép đầu – cuối trên phần cứng thật: quẹt thẻ → mượn/trả dụng cụ và pin; TV2, TV3, TV4 thao tác thực tế, ghi lỗi và giao lại; chạy 10 lượt liên tiếp', ['tra', 'nguon'], '10 lượt mượn - trả liên tiếp không lỗi'),
 ('webdt', 4, 'TV5', 'Thử web trên điện thoại Android và iPhone nối Wi-Fi TramDungCu không có Internet: http://tram.local:8000, mã QR dán trên hộp, hành vi tự chuyển 4G (mục E4, E5); ghi biên bản và số kết nối đồng thời', ['auth'], 'Biên bản thử nghiệm Android/iPhone'),
 ('testA', 5, 'TV2', 'Kiểm thử cân khay: vật mẫu 10/50/100/500 g, mỗi mức 20 lần; đo thời gian ổn định; đọc thẻ ở 3 cm 20 lần; điền vào bảng đánh giá', ['calA', 'fw3'], 'Bảng số liệu và sai số'),
 ('testB', 5, 'TV3', 'Kiểm thử cân hộp và đếm pin: lấy/trả 1 - 4 cell, mỗi mức 20 lần; đo dòng đỉnh của ESP32 và servo, điện áp 5 V khi servo chạy, nhiệt bộ điều áp (mục D1 - D3)', ['calB', 'ghep'], 'Đúng 100 % số cell, bảng điện'),
 ('testAI', 5, 'TV4', 'Chụp tập kiểm thử riêng (30 ảnh mỗi lớp, ánh sáng và vị trí khác, thêm vật lạ) và chạy script đánh giá của TV1; ghi ma trận nhầm lẫn', ['ai'], 'Ma trận nhầm lẫn và độ chính xác trên tập chưa dùng khi huấn luyện'),
 ('aieval', 5, 'TV1', 'Đánh giá AI: so FP32 và INT8 (kích thước, thời gian, độ chính xác, RAM); đo 100 lần suy luận trên Pi; cải thiện dữ liệu nếu < 90 %', ['ai'], 'Bảng so sánh cho báo cáo'),
 ('trelat', 5, 'TV5', 'Đo độ trễ đầu – cuối từ lúc đặt đồ lên khay đến lúc mở hộp (đối chiếu mốc thời gian trong log ESP32 và backend), đo thời gian phát hiện node mất kết nối', ['ghep'], 'Bảng độ trễ thực đo, so với 3 s và 60 s'),
 ('congsuat', 5, 'TV5', 'Đo công suất bằng đồng hồ đo công suất USB (Pi 4 và mạch ESP32); theo dõi vcgencmd get_throttled khi chạy AI và phát Wi-Fi (mục D4)', ['ghep'], 'Bảng công suất, so với 10 W'),
 ('loi', 5, 'TV1', 'Kiểm thử lỗi: ngắt Wi-Fi của ESP32, khởi động lại Pi, ngắt nguồn ESP32 khi hộp đang mở, gửi lặp eid; trả nhầm món, bộ tua vít thiếu 1 cây, đặt vật lạ, đặt lẫn pin và dụng cụ, trả thiếu pin', ['ghep'], 'Không mở sai, không ghi trùng, lỗi pin báo đúng'),
 ('vA', 6, 'TV2', 'Viết phần quầy trả cho báo cáo (mạch, nguồn, hiệu chuẩn cân khay, kết quả đo); xuất PDF sơ đồ nguyên lý KiCad, chụp ảnh tấm mạch hàn phần quầy', ['testA', 'dungA'], 'Phần viết + ảnh/PDF trong hardware/'),
 ('vB', 6, 'TV3', 'Viết phần hộp chứa đồ và cơ khí cho báo cáo (nối dây, cơ khí, đếm pin, đo điện); xuất sơ đồ nối dây, chụp ảnh tấm mạch hàn phần hộp', ['testB', 'dungB'], 'Phần viết + ảnh/PDF trong hardware/'),
 ('vAI', 6, 'TV4', 'Viết phần camera điện thoại và dữ liệu ảnh cho báo cáo (cách thu, số ảnh, tập test); quay và dựng video demo 3 - 5 phút (quẹt thẻ, mượn/trả dụng cụ và pin, trả sai/thiếu, web, Telegram)', ['testAI', 'ghep'], 'Phần viết + video'),
 ('vcode', 6, 'TV1', 'Viết phần phần mềm và AI cho báo cáo (kiến trúc, MQTT, model đã chọn và vì sao, kết quả); hoàn thiện README và hướng dẫn chạy lại', ['aieval', 'loi'], 'Phần viết + README chạy lại được'),
 ('bc', 6, 'TV5', 'Tổng hợp báo cáo cuối: ghép các phần của 4 bạn, điền kết quả đo vào bảng đánh giá, chỗ nào chưa đạt thì giải thích nguyên nhân và cách cải tiến; kiểm tra số liệu khớp với số đo thật', ['vA', 'vB', 'vAI', 'vcode', 'trelat', 'congsuat'], 'Báo cáo hoàn chỉnh, mọi con số có số đo'),
 ('slide', 6, 'TV5', 'Làm slide và tổ chức tập dượt cả nhóm, chuẩn bị trả lời câu hỏi (vì sao chọn linh kiện, vì sao dùng điện thoại làm camera, xử lý lỗi mạng, vì sao không dùng LoRa/Zigbee)', ['bc', 'vAI'], 'Đã tập ít nhất 1 lần đủ giờ'),
]
code = {s[0]: f"T{i:02d}" for i, s in enumerate(S, 1)}
T = [(code[k], wk, who, task, ", ".join(code[d] for d in deps), done) for k, wk, who, task, deps, done in S]

wb = Workbook()
ws = wb.active
ws.title = "Nhiệm vụ"
F = "Times New Roman"
thin = Side(style="thin", color="999999")
bd = Border(left=thin, right=thin, top=thin, bottom=thin)
week_fill = {1: "EAF1FB", 2: "EAF6EC", 3: "FFF4E0", 4: "F3EAF7", 5: "FDECEA", 6: "EEEEEE"}

ws["A1"] = "PHÂN CÔNG NHIỆM VỤ – TRẠM MƯỢN TRẢ DỤNG CỤ THÔNG MINH (nhóm 5 người, 6 tuần)"
ws["A1"].font = Font(name=F, bold=True, size=14)
ws["A2"] = "Thiết kế hiện tại: quầy trả + 1 hộp chứa đồ, camera điện thoại. Điền tên thật vào sheet “Thành viên”. Cột Trạng thái chọn từ danh sách; việc “Xong” tự gạch. Lọc theo cột Người phụ trách để giao việc."
ws["A2"].font = Font(name=F, italic=True, size=10, color="555555")

hdr = ["Mã", "Tuần", "Người phụ trách", "Tên thành viên", "Công việc", "Phụ thuộc (làm sau)", "Tiêu chí xong", "Trạng thái", "Ghi chú"]
for c, h in enumerate(hdr, 1):
    x = ws.cell(4, c, h)
    x.font = Font(name=F, bold=True)
    x.fill = PatternFill("solid", fgColor="D9D9D9")
    x.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    x.border = bd
r = 4
for code, wk, who, task, dep, done in T:
    r += 1
    vals = [code, wk, who, f"=IF(VLOOKUP(C{r},'Thành viên'!$A$3:$C$7,3,FALSE)=\"\",\"\",VLOOKUP(C{r},'Thành viên'!$A$3:$C$7,3,FALSE))", task, dep, done, "Chưa làm", ""]
    for c, v in enumerate(vals, 1):
        x = ws.cell(r, c, v)
        x.font = Font(name=F, size=11)
        x.border = bd
        x.fill = PatternFill("solid", fgColor=week_fill[wk])
        x.alignment = Alignment(vertical="center", wrap_text=c in (4, 5, 6, 7, 9),
                                horizontal="center" if c in (1, 2, 3, 8) else None)
last = r
dv = DataValidation(type="list", formula1='"Chưa làm,Đang làm,Xong,Bị chặn"', allow_blank=False)
ws.add_data_validation(dv)
dv.add(f"H5:H{last}")
ws.conditional_formatting.add(f"A5:I{last}", FormulaRule(formula=['$H5="Xong"'], font=Font(color="808080", strike=True)))
ws.conditional_formatting.add(f"H5:H{last}", FormulaRule(formula=['$H5="Bị chặn"'], fill=PatternFill("solid", fgColor="F4B6B6")))
ws.conditional_formatting.add(f"H5:H{last}", FormulaRule(formula=['$H5="Đang làm"'], fill=PatternFill("solid", fgColor="FFE699")))
for col, w in zip("ABCDEFGHI", [6, 6, 10, 16, 62, 16, 36, 11, 20]):
    ws.column_dimensions[col].width = w
ws.freeze_panes = "A5"
ws.auto_filter.ref = f"A4:I{last}"
ws.page_setup.orientation = "landscape"
ws.sheet_properties.pageSetUpPr.fitToPage = True
ws.page_setup.fitToWidth = 1
ws.page_setup.fitToHeight = 0

m = wb.create_sheet("Thành viên")
m["A1"] = "Vai trò và tiến độ"
m["A1"].font = Font(name=F, bold=True, size=13)
for c, h in enumerate(["Mã", "Mảng phụ trách", "Tên thành viên (điền)", "Số việc", "Đã xong", "Tiến độ"], 1):
    x = m.cell(2, c, h)
    x.font = Font(name=F, bold=True)
    x.fill = PatternFill("solid", fgColor="D9D9D9")
    x.border = bd
for i, (code, role) in enumerate(ROLES):
    rr = 3 + i
    vals = [code, role, "", f"=COUNTIF('Nhiệm vụ'!$C$5:$C${last},A{rr})",
            f"=COUNTIFS('Nhiệm vụ'!$C$5:$C${last},A{rr},'Nhiệm vụ'!$H$5:$H${last},\"Xong\")",
            f"=IF(D{rr}=0,0,E{rr}/D{rr})"]
    for c, v in enumerate(vals, 1):
        x = m.cell(rr, c, v)
        x.font = Font(name=F, size=11)
        x.border = bd
    m.cell(rr, 3).fill = PatternFill("solid", fgColor="FFF2CC")
    m.cell(rr, 6).number_format = "0%"
for col, w in zip("ABCDEF", [6, 58, 24, 9, 9, 9]):
    m.column_dimensions[col].width = w
wb.save(OUT)

from collections import Counter
print("tasks", len(T), Counter(t[2] for t in T))
