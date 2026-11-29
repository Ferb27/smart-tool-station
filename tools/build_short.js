// Bản báo cáo rút gọn (khoảng 6 - 8 trang). Chạy: node build_short.js  ->  docs/BaoCaoRutGon.docx
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, AlignmentType, Footer, PageNumber, LevelFormat,
} = require("docx");
const lib = require("./lib");
const { SCR, FONT, numberingConfigs } = lib;

// Định dạng theo file mẫu: Times New Roman 13 pt, lề trái 3 cm, các lề còn lại 2 cm, thụt đầu dòng 1 cm
const S = 26, TW = 9071, LH = 288;
const run = (t, o = {}) => new TextRun({ text: t, font: FONT, size: S, ...o });
const B = (t) => run(t, { bold: true });
const kids = (c) => (Array.isArray(c) ? c : [run(c)]);
const p = (c, o = {}) => new Paragraph({ spacing: { after: 80, line: LH }, indent: { firstLine: 567 }, alignment: AlignmentType.JUSTIFIED, ...o, children: kids(c) });
const h1 = (t) => new Paragraph({ spacing: { before: 200, after: 80 }, keepNext: true, children: [B(t)] });
const h2 = (t) => new Paragraph({ spacing: { before: 120, after: 60 }, keepNext: true, children: [B(t)] });
const bl = (c) => new Paragraph({ spacing: { after: 40, line: LH }, indent: { left: 454 }, alignment: AlignmentType.JUSTIFIED, children: [run("- "), ...kids(c)] });
const gap = () => new Paragraph({ spacing: { after: 60 }, children: [] });
const tcap = (t) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 60, after: 60 }, keepNext: true, children: [run(t, { bold: true, size: 24 })] });
let nn = 0;
const numList = (items) => {
  const ref = "s" + nn++;
  numberingConfigs.push({ reference: ref, levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 794, hanging: 340 } } } }] });
  return items.map((c) => new Paragraph({ numbering: { reference: ref, level: 0 }, spacing: { after: 40, line: LH }, alignment: AlignmentType.JUSTIFIED, children: kids(c) }));
};
// bảng co theo bề rộng chữ 9071 dxa, tiêu đề đậm không tô nền
const table = (cols, header, rows, cc, mc, keep) => {
  const k = TW / cols.reduce((a, b) => a + b, 0);
  return lib.table(cols.map((c) => Math.round(c * k)), header, rows, cc, mc, keep, { sz: 22, shade: false });
};
const img = (f, w, h, cap) => lib.img(f, w, h, cap, { bold: true, size: 24 });

const OUT = process.env.OUT || path.join(__dirname, "..", "docs", "BaoCaoRutGon.docx");

const P = [];
// Tên đề tài, tên sinh viên và giảng viên nằm ở bìa (docs/BiaBaoCao.docx), được ghép vào bằng add_cover.py ở cuối file này.

// ================= 1
P.push(h1("1. Đặt vấn đề, nhu cầu người dùng và mục tiêu"));
P.push(h2("1.1. Đặt vấn đề"));
P.push(p("Phòng thực hành điện tử có các dụng cụ cầm tay dùng chung không dùng điện (kìm cắt chân linh kiện, kìm tuốt dây, bộ tua vít, nhíp) và pin 18650 có mạch bảo vệ cho mượn theo số lượng. Hiện nay việc mượn - trả được ghi sổ thủ công: không định danh được người đang giữ, không kiểm tra được dụng cụ trả có đúng loại và đủ phụ kiện hay không (ví dụ bộ tua vít thiếu một cây), không đếm được số pin trả và không có dữ liệu tồn kho tức thời. Dụng cụ mất hoặc hỏng thường chỉ phát hiện ở buổi thực hành sau."));
P.push(p("Đề tài thiết kế trạm mượn - trả tự động: sinh viên quẹt thẻ RFID MFRC522, dụng cụ trả được kiểm tra đồng thời bằng camera (bản demo dùng một điện thoại dư làm camera IP) với mô hình TFLite INT8 chạy trên Raspberry Pi 4 và bằng load cell HX711 để cân khối lượng, một ESP32 điều khiển khóa servo và truyền dữ liệu về Pi 4 qua MQTT. Mỏ hàn và đồng hồ VOM không đưa vào phạm vi: mỏ hàn còn nóng khoảng 300 °C làm chảy khay, còn VOM không kiểm tra được chức năng điện bằng ảnh và cân."));
P.push(h2("1.2. Nhu cầu người dùng"));
P.push(
  bl("Sinh viên mượn và trả dụng cụ bằng thẻ chỉ với vài thao tác, xem được mình đang giữ gì và hạn trả trên điện thoại, báo hỏng dụng cụ ngay khi trả."),
  bl("Người quản lý biết ai đang giữ món nào, tồn kho tức thời, nhận cảnh báo qua Telegram hoặc Email khi quá hạn hoặc có dụng cụ hỏng, và khóa được dụng cụ chờ kiểm tra."),
  bl("Hệ thống tự kiểm tra khi trả: đúng loại dụng cụ, đủ phụ kiện, đúng số lượng pin; trả sai thì hộp chứa đồ không mở."),
  bl("Hệ thống hoạt động độc lập với Wi-Fi của trường và vẫn chạy khi không có Internet."),
  bl("Mạch gọn, chi phí linh kiện hợp lý, lắp được trên breadboard và đế vít tại phòng thực hành của nhóm, hầu như không phải hàn."),
);
P.push(h2("1.3. Mục tiêu đề tài"));
P.push(p("Mục tiêu tổng quát: thiết kế và chế tạo mẫu thử trạm mượn - trả dụng cụ tự động, định danh người dùng bằng thẻ, kiểm tra vật phẩm khi trả bằng camera và cân, truyền dữ liệu qua MQTT và theo dõi trên web."));
P.push(p("Mục tiêu cụ thể:", { indent: { firstLine: 567 } }));
P.push(
  bl("Định danh người dùng bằng thẻ 13,56 MHz qua MFRC522 (SPI); cấp quyền và kiểm soát hạn mức tại gateway, tối đa 4 cell pin mỗi người."),
  bl("Đo khối lượng khay trả và hộp chứa đồ bằng 2 load cell 1 kg và HX711 với sai số ≤ ±2 g; đếm pin 18650 theo công thức n = làm tròn(|Δm| / m_unit)."),
  bl("Nhận diện 6 lớp (4 loại dụng cụ, pin 18650, khay trống/vật lạ) bằng mô hình TFLite INT8 trên Pi 4 với độ chính xác ≥ 90 %, thời gian suy luận ≤ 0,5 s; ảnh không rời mạng nội bộ."),
  bl("Truyền dữ liệu giữa ESP32 và Pi 4 bằng MQTT 3.1.1 (QoS 1, loại trùng bằng eid/cid, Last Will), Pi 4 tự phát Wi-Fi riêng cho ESP32 và điện thoại camera."),
  bl("Cung cấp web quản lý và web sinh viên (FastAPI, SQLite, WebSocket) hiển thị trạng thái tức thời, gửi cảnh báo qua Telegram/Email."),
);

// ================= 2
P.push(h1("2. Yêu cầu kỹ thuật"));
P.push(p("Từ các nhu cầu ở mục 1.2, nhóm xác định các chức năng kỹ thuật (mục 2.1) rồi đặt thông số cho từng chức năng (mục 2.2). Sơ đồ khối ở mục 3 được suy ra từ các chức năng này, và việc chọn linh kiện ở mục 4 dựa trên các thông số đó."));
P.push(h2("2.1. Chức năng kỹ thuật"));
P.push(
  bl("Định danh người dùng bằng thẻ, để mượn trả nhanh và biết ai đang giữ dụng cụ; thực hiện ở khối RFID nối vào ESP32."),
  bl("Đo khối lượng khay trả và hộp chứa đồ, đếm số cell pin, để kiểm tra đủ phụ kiện và đúng số lượng; thực hiện ở hai khối cân (khay và hộp) nối vào ESP32."),
  bl("Nhận diện loại vật phẩm đặt trên khay trả, để chặn trả sai loại; thực hiện ở khối camera và dịch vụ AI trên Pi 4."),
  bl("Khóa và mở nắp hộp chứa đồ, để trả sai thì hộp không mở; thực hiện ở khối servo nối vào ESP32."),
  bl("Hiển thị và báo hiệu tại chỗ bằng LCD, LED, còi và nút báo hỏng; thực hiện ở các khối ngoại vi nối vào ESP32."),
  bl("Truyền dữ liệu hai chiều giữa ESP32 và gateway mà không phụ thuộc Wi-Fi của trường; thực hiện bằng Wi-Fi và MQTT giữa ESP32 và Pi 4."),
  bl("Xử lý nghiệp vụ, lưu trữ, giao diện web và cảnh báo từ xa; thực hiện ở backend, cơ sở dữ liệu và web trên Pi 4, sao lưu ra USB flash."),
  bl("Giám sát nhiệt độ, độ ẩm trong hộp; thực hiện ở khối DHT22."),
  bl("Cấp nguồn cho các khối; thực hiện bằng củ sạc 65 W (cổng USB-C qua jack USB-C có dây) cho ESP32, servo và breadboard, và nguồn USB-C riêng cho Pi 4."),
);
P.push(h2("2.2. Thông số kỹ thuật"));
P.push(tcap("Bảng 1. Thông số kỹ thuật mục tiêu (sẽ đo lại khi đánh giá)"));
P.push(table([3600, 2800, 3000],
  ["Thông số", "Giá trị mục tiêu", "Căn cứ"],
  [
    ["Đọc thẻ: khoảng cách", "≥ 3 cm, UID ổn định", "Thao tác quẹt thẻ tại quầy"],
    ["Cân: dải đo / sai số", "0 - 1000 g / ≤ ±2 g", "Phân biệt nhíp (khoảng 15 - 20 g)"],
    ["Cân: thời gian ổn định", "≤ 1 s (dao động < 1 g)", "Mốc kích hoạt chụp ảnh"],
    ["Cân: dung sai khối lượng khi trả", "± min(10 g; ½ phụ kiện nhẹ nhất)", "Bộ tua vít thiếu 1 cây (≈ 20 g) bị phát hiện"],
    ["Đếm pin 18650", "Đúng 100 % với 1 - 4 cell; ≤ 4 cell/người", "m_unit ≈ 46 g ≫ sai số cân; dung sai 2 g + 1,5 g × n"],
    ["Nhận diện: độ chính xác / thời gian suy luận", "≥ 90 % / ≤ 0,5 s", "Ảnh đầu vào 320 × 320, Pi 4"],
    ["Mở hộp: độ trễ từ lúc đặt đồ lên khay", "≤ 3 s", "Ước tính 1,9 - 2,2 s, chưa đo"],
    ["Mạng: phát hiện ESP32 mất kết nối", "≤ 60 s", "Keepalive 30 s, Last Will"],
    ["Môi trường: sai số nhiệt độ / độ ẩm", "≤ ±0,5 °C / ≤ ±5 %RH", "Cảnh báo khi độ ẩm > 70 %"],
    ["Nguồn: công suất trung bình", "5 V / dưới 10 W", "Ước tính khoảng 6 W, chưa đo"],
  ], [], [], false));
P.push(gap());
P.push(p([run("Hai loại sai số của phép cân. "), run("Sai số so với giá trị thật được loại bằng hiệu chuẩn hai điểm (khay rỗng và vật mẫu đã cân bằng cân tiểu ly). Sai số giữa các lần đo do nhiễu được giảm bằng bộ lọc trung bình nhiều mẫu của HX711 (thực chất là bộ lọc thông thấp), đổi lại thời gian ổn định dài hơn; vì vậy sai số cân và thời gian ổn định ở Bảng 1 phải được đo cùng nhau.")]));

// ================= 3
P.push(h1("3. Kiến trúc và sơ đồ khối"));
P.push(p("Hệ thống gồm ba tầng (Hình 1). Camera đặt phía trên khay trả ở quầy, tách khỏi hộp chứa đồ nên chỉ cần một camera; trên khay có đèn cố định và nền một màu. Load cell dưới khay là tín hiệu kích hoạt: khi khối lượng vượt 5 g và ổn định, Pi 4 bật đèn, chụp ảnh và suy luận, rồi mới mở hộp."));
P.push(...img("kientruc2.png", 340, 224, "Hình 1. Kiến trúc hệ thống ba tầng"));
P.push(p("Mỗi chức năng ở mục 2.1 ứng với một khối trong sơ đồ khối phần cứng (Hình 2)."));
P.push(...img("khoi_phancung.png", 330, 218, "Hình 2. Sơ đồ khối phần cứng"));

// ================= 4
P.push(h1("4. Thiết kế chi tiết từng khối và chọn linh kiện"));
P.push(p("Mỗi khối dưới đây nêu các phương án, thông số quyết định lấy từ Bảng 1 và phương án được chọn."));
P.push(h2("4.1. Khối đầu vào"));
P.push(p([run("Định danh. "), run("Phương án: thẻ RFID 13,56 MHz, mã QR hoặc vân tay. Yêu cầu là đọc không tiếp xúc ở 3 cm trở lên, giá thấp, mức logic 3,3 V và dùng được thẻ sinh viên sẵn có. Mã QR cần camera hoặc màn hình riêng, vân tay cần đăng ký từng người và module đắt hơn, nên chọn MFRC522 (ISO/IEC 14443A, SPI, 3,3 V). Nếu thẻ sinh viên thực tế là loại 125 kHz thì đổi sang RDM6300 (UART); vì vậy cần kiểm tra loại thẻ bằng điện thoại có NFC trước khi đặt mua.")]));
P.push(p([run("Đo khối lượng và đếm pin. "), run("Dụng cụ nhẹ nhất là nhíp khoảng 18,5 g, nặng nhất là bộ tua vít khoảng 236 g, một cell 18650 có mạch bảo vệ khoảng 46 g. Sai số ≤ ±2 g trên dải 0 - 1000 g nên chọn load cell 1 kg thay cho 5 kg (độ phân giải theo gam tốt hơn 5 lần với cùng ADC), kết hợp HX711 (ADC 24 bit, gain 128). Khối lượng một cell lớn gấp khoảng 23 lần sai số cân nên với 1 - 4 cell các khoảng n·46 g ± (2 g + 1,5 g × n) tách rời nhau và đếm được từng viên; ốc vít M3 (khoảng 0,5 g) nhỏ hơn sai số cân nên không đếm được. Cần 2 load cell, mỗi cell một HX711: một cân khay trả, một cân cả hộp chứa đồ (dụng cụ và pin). Khi mượn hoặc trả, hệ thống chỉ so độ thay đổi khối lượng của hộp với khối lượng của món đã chọn trên web (một dụng cụ hoặc n cell), nên không cần load cell riêng cho từng ngăn. Tổng khối lượng trong hộp, kể cả tấm đỡ, phải dưới khoảng 0,9 kg để không vượt tải 1 kg (4 dụng cụ khoảng 512 g, 6 cell khoảng 276 g; tấm đỡ cần nhẹ, chưa cân thử). HX711 cấp 3,3 V để mức DOUT không vượt giới hạn ESP32.")]));
P.push(p([run("Thu ảnh và nhận diện. "), run("Ảnh đầu vào chỉ 320 × 320 nên camera 5 MP là đủ. Bản demo dùng một điện thoại dư làm camera IP: cố định phía trên khay trả, bắt Wi-Fi TramDungCu, chạy ứng dụng IP camera cục bộ (ví dụ IP Webcam) và Pi 4 lấy từng khung hình JPEG qua HTTP. Điện thoại tự lấy nét, ảnh rõ hơn camera Pi lấy nét cố định ở khoảng cách khay, và không chiếm cổng CSI; bản hoàn chỉnh có thể dùng Pi Camera OV5647 qua MIPI CSI-2. Ảnh huấn luyện phải chụp bằng đúng điện thoại, độ cao và góc dùng khi demo. Một camera đặt trên khay trả vì vật được kiểm tra trước khi mở hộp. Mỗi lần trả chỉ đặt một loại vật phẩm nên dùng mô hình phân loại ảnh (họ MobileNet, chưa chốt) thay cho phát hiện đối tượng kiểu YOLO, vốn phải gán khung từng ảnh và nặng hơn trên Pi 4. Bộ phân lớp softmax luôn chọn một lớp đã học nên ngoài 4 dụng cụ và pin 18650 có thêm lớp “khay trống / vật lạ”.")]));
P.push(p([run("Môi trường. "), run("DHT22 đo nhiệt độ, độ ẩm trong hộp để cảnh báo khi độ ẩm trên 70 % (ảnh hưởng dụng cụ kim loại và pin); phân giải 0,1 °C, sai số nhỏ hơn DHT11.")]));
P.push(p([run("Định vị. "), run("Đề tài không cần cảm biến định vị: vật phẩm luôn nằm trong hộp chứa đồ hoặc trên khay trả, hệ thống chỉ cần biết món nào đang được mượn hay trả (theo thẻ và lựa chọn trên web), nên không dùng GPS hay UWB.")]));
P.push(h2("4.2. Cơ cấu chấp hành và báo hiệu"));
P.push(tcap("Bảng 2. So sánh phương án khóa/mở hộp"));
P.push(table([2000, 3700, 3700],
  ["Phương án", "Điều khiển và nguồn", "Đánh giá"],
  [
    ["Servo SG90", "PWM 50 Hz, nguồn 5 V chung với mạch", "Chọn: gọn, đặt góc trực tiếp không cần công tắc hành trình, mômen khoảng 1,8 kg·cm đủ kéo chốt nhẹ (chưa thử trên chốt thật)"],
    ["Khóa điện từ 12 V", "Cần nguồn 12 V, MOSFET và diode xả", "Không chọn: thêm nguồn và mạch công suất, không biết trạng thái khóa nếu không có công tắc"],
    ["Động cơ DC", "Cần cầu H và công tắc hành trình hai đầu", "Không chọn: cơ khí và mạch điều khiển phức tạp hơn"],
    ["Động cơ bước", "Cần driver, tiêu thụ dòng khi giữ", "Không chọn: định vị chính xác không cần cho cơ cấu khóa"],
  ], [], [], false));
P.push(gap());
P.push(p([run("Hiển thị và báo hiệu. "), run("LCD 16 × 2 qua PCF8574 chỉ tốn hai chân I2C và đủ hiện tên người dùng cùng một thông báo ngắn; chi tiết xem trên web. LCD cần mức 5 V nên dùng mạch BSS138 đổi mức cho SDA/SCL. Hộp chứa đồ có một LED đỏ (khóa) và một LED xanh (mở) nối trực tiếp GPIO qua điện trở 330 Ω; còi kêu qua transistor S8050 để cảnh báo trả sai.")]));
P.push(h2("4.3. Bộ xử lý"));
P.push(p("Phương án bộ xử lý: chỉ dùng ESP32 (Wi-Fi tích hợp, 520 KB SRAM) đủ làm node nhưng không đủ chạy nhận diện ảnh 320 × 320 cùng backend và CSDL; Raspberry Pi 4 (4 GB, 4 nhân Cortex-A72, chạy Linux, có Wi-Fi, USB và cổng CSI) chạy đồng thời Mosquitto, FastAPI, SQLite, TFLite và phát Wi-Fi riêng nên được chọn làm gateway; Pi 3B+ chỉ có 1 GB RAM; Jetson Nano hoặc Coral suy luận nhanh hơn nhưng đắt, tốn điện và không cần với ảnh 320 × 320; FPGA hoặc mạch chuyên dụng nằm ngoài phạm vi môn và thời gian thực hiện."));
P.push(p("ESP32-WROOM-32 tích hợp Wi-Fi nên kết nối MQTT với Pi 4 mà không cần module mạng riêng, đủ SRAM cho bộ đệm MQTT và lọc tín hiệu cân, hỗ trợ cập nhật firmware qua mạng (OTA), mức logic 3,3 V trùng với MFRC522, HX711 và DHT22. Chỉ cần một ESP32 vì tổng số chân dùng là 18 (quầy trả 12, hộp chứa đồ 6), còn trống nhiều GPIO của board 30 chân, và trong bản demo quầy trả và hộp chứa đồ đặt sát nhau nên dây từ ESP32 tới hộp chỉ gồm tín hiệu số của HX711 (đặt sát load cell), servo, LED và DHT22. Nếu hai thiết bị đặt xa nhau thì tách thành hai ESP32."));
P.push(h2("4.4. Kết nối và xử lý khi lỗi mạng"));
P.push(tcap("Bảng 3. So sánh phương án kết nối giữa node và gateway"));
P.push(table([1900, 2700, 2300, 2500],
  ["Phương án", "Tầm và tốc độ", "Phần cứng cần có", "Đánh giá"],
  [
    ["Wi-Fi 2,4 GHz + MQTT", "Vài chục mét trong nhà, hàng Mbit/s", "ESP32 và Pi 4 có sẵn (Pi làm AP)", "Chọn: không thêm phần cứng; MQTT có QoS, retained, Last Will"],
    ["Bluetooth LE", "Khoảng 10 m, cỡ 1 Mbit/s", "ESP32 và Pi 4 có sẵn", "Không chọn: nhiều node kém ổn định hơn, không có tầng bản tin như MQTT"],
    ["Zigbee", "10 - 100 m, 250 kbit/s", "ESP32-WROOM-32 và Pi 4 không có sóng 802.15.4, cần thêm module/dongle", "Không chọn: thêm phần cứng, tốc độ thấp hơn"],
    ["LoRa", "Hàng km, vài kbit/s", "Module riêng cho mỗi node và gateway", "Không chọn: tầm xa không cần (vài mét), tốc độ thấp, độ trễ cao"],
    ["Có dây (Ethernet, RS-485)", "Ổn định, tốc độ cao", "Chip PHY hoặc MAX485 và dây tới từng node", "Không chọn: tốn dây, khó thêm hộp"],
  ], [], [], false));
P.push(gap());
P.push(p("Khi lỗi mạng, hệ thống xử lý như sau (theo thiết kế, chưa thử trên phần cứng thật):"));
P.push(
  bl([run("ESP32 mất Wi-Fi: "), run("keepalive 30 s, broker phát hiện sau tối đa 45 s và phát Last Will “offline”; backend khóa thao tác mở hộp. ESP32 nối lại với chu kỳ tăng dần 1 - 30 s rồi publish lại trạng thái thật của hộp.")]),
  bl([run("Gói tin mất hoặc trùng: "), run("QoS 1 gửi lại đến khi có xác nhận, mã eid/cid loại bản trùng; lệnh mở hộp không hoàn tất trong 30 s thì hủy và khóa lại.")]),
  bl([run("Khởi động lại: "), run("ESP32 đưa servo về vị trí khóa trước khi vào Wi-Fi; Mosquitto và backend chạy lại bằng systemd (Restart=always), đọc lại trạng thái từ SQLite và các bản tin retained.")]),
  bl([run("Mất Internet: "), run("chỉ mất Telegram, Email và NTP; mượn, trả vẫn chạy vì mạng Wi-Fi nội bộ do Pi 4 phát.")]),
);

// ================= 4
P.push(h1("5. Sơ đồ nguyên lý (sơ bộ)"));
P.push(p("Sơ đồ nguyên lý chi tiết vẽ bằng KiCad; mạch lắp trên breadboard, ESP32 cắm đế mở rộng cổng vít (screw terminal) và nối sang breadboard bằng dây đơn lõi. Chỉ còn hàn dây load cell vào HX711 và chân header của một số module. Không dùng chân flash (GPIO 6 - 11); chân strapping GPIO 5 chỉ làm SS của RC522; DOUT của HX711 dùng chân chỉ vào (GPIO 34); HX711 cấp 3,3 V để mức logic không vượt 3,3 V của ESP32."));
P.push(tcap("Bảng 4. Phân bố chân ESP32"));
P.push(table([1300, 3300, 2700, 2100],
  ["Nhóm", "Linh kiện", "Chân ESP32", "Giao tiếp"],
  [
    ["Quầy", "MFRC522", "SCK 18, MISO 19, MOSI 23, SS 5, RST 27", "SPI, 3,3 V"],
    ["Quầy", "LCD 16 × 2 + PCF8574 (qua BSS138)", "SDA 21, SCL 22", "I2C, 0x27"],
    ["Quầy", "HX711 khay", "DOUT 34, SCK 32", "Nối tiếp 2 dây"],
    ["Quầy", "Còi, đèn khay", "GPIO 25, 26", "S8050"],
    ["Quầy", "Nút báo hỏng", "GPIO 4", "Kéo lên nội, ngắt"],
    ["Hộp", "HX711 hộp chứa đồ", "DOUT 35, SCK 33", "Nối tiếp 2 dây"],
    ["Hộp", "Servo SG90", "GPIO 13", "PWM 50 Hz"],
    ["Hộp", "LED đỏ, LED xanh", "GPIO 16, 17", "Điện trở 330 Ω"],
    ["Hộp", "DHT22", "GPIO 14", "1-Wire"],
  ], [], [], false));
P.push(gap());
P.push(p([run("Nguồn: "), run("Pi 4 dùng nguồn USB-C 5,1 V, 3 A riêng. Từ cổng USB-C của củ sạc 65 W, qua jack USB-C có dây (có điện trở 5,1 kΩ ở chân CC để củ sạc chỉ cấp 5 V), 5 V vào domino rồi chia ba nhánh: servo (nguồn riêng, tụ 1000 µF sát servo), thanh nguồn 5 V của breadboard (LCD, đèn khay, còi) và VIN của ESP32 qua diode Schottky. Servo chỉ nhận tín hiệu từ ESP32 và phải nối chung GND với ESP32; 3,3 V cho RC522, HX711, DHT22 lấy từ chân 3V3 của ESP32. Đầu vào 5 V có polyfuse 2 A. Điện thoại camera sạc riêng qua cổng USB-C còn lại của củ sạc.")]));

// ================= 5
P.push(h1("6. Nguyên lý hoạt động"));
P.push(p("Phân chia xử lý: ESP32 chỉ xử lý tín hiệu cấp thấp (đọc RC522, lọc cân HX711, phát xung servo, đọc DHT22) và gửi/nhận bản tin MQTT; mọi quyết định nghiệp vụ và suy luận AI tập trung ở Pi 4 (Mosquitto, backend FastAPI + SQLite, dịch vụ AI TFLite lấy ảnh từ camera điện thoại qua HTTP). Các bản tin dùng MQTT QoS 1, có mã sự kiện eid để loại trùng, retained cho trạng thái hộp và Last Will cho trạng thái ESP32 (Bảng 5); quầy trả và hộp chứa đồ vẫn dùng hai nhóm topic kioskA và cabB nhưng do cùng một ESP32 publish."));
P.push(tcap("Bảng 5. Các chủ đề MQTT chính"));
P.push(table([2700, 1300, 1400, 4000],
  ["Topic", "Chiều", "QoS / Retain", "Nội dung"],
  [
    ["lab/kioskA/card", "A → Pi", "1 / không", "UID thẻ"],
    ["lab/kioskA/tray", "A → Pi", "1 / không", "Khối lượng khay m, cờ ổn định"],
    ["lab/kioskA/cmd", "Pi → A", "1 / không", "Lệnh LCD, đèn, còi, chế độ đăng ký thẻ"],
    ["lab/cabB/cmd", "Pi → B", "1 / không", "Mở/khóa hộp chứa đồ (slot 1)"],
    ["lab/cabB/slot/1/state", "B → Pi", "1 / có", "Khối lượng hộp, trạng thái khóa, số cell pin n"],
    ["lab/cabB/env", "B → Pi", "1 / không", "Nhiệt độ, độ ẩm DHT22"],
    ["lab/ctrl/status", "ESP32 → Pi", "1 / có", "online / offline (Last Will)"],
  ], [1, 2], [0], false));
P.push(gap());
P.push(h2("Luồng trả dụng cụ"));
P.push(...numList([
  "Quẹt thẻ: MFRC522 đọc UID qua SPI, ESP32 publish lên Mosquitto; backend tra SQLite, quyết định quyền và gửi lệnh hiển thị LCD.",
  "Đặt dụng cụ lên khay: HX711 báo khối lượng ổn định, ESP32 publish; Pi 4 bật đèn, lấy một khung hình từ camera điện thoại qua HTTP và chạy mô hình INT8 (6 lớp).",
  "Backend chỉ mở hộp khi lớp nhận diện trùng dụng cụ đang mượn, độ tin cậy ≥ 0,8 và khối lượng khớp trong dung sai; ngược lại hiển thị lý do và bật còi.",
  "ESP32 nhận lệnh, servo mở chốt, LED chuyển xanh; khi cân hộp tăng đúng khối lượng thì backend đóng giao dịch, khóa hộp, cập nhật web.",
]));
P.push(...img("seq_tra.png", 260, 179, "Hình 3. Sơ đồ tuần tự luồng trả dụng cụ"));
P.push(p([run("Mượn dụng cụ và pin: "), run("backend gửi lệnh mở hộp; khi khối lượng giảm đúng khối lượng chuẩn thì ghi giao dịch rồi khóa lại (quá 30 s không đổi thì hủy lệnh). Với pin, số cell n = làm tròn(|Δm| / m_unit), chấp nhận khi |Δm − n·m_unit| ≤ 2 g + 1,5 g × n, kiểm tra hạn mức 4 cell/người và ghi nợ nếu trả thiếu. Trả pin phải đặt riêng trên khay, không lẫn dụng cụ, và cất vào ngăn pin có vách ngăn trong hộp; còn ≤ 2 cell thì cảnh báo sắp hết.")]));

// ================= 6
P.push(h1("7. Hạ tầng mạng và giao diện web"));
P.push(p("Raspberry Pi 4 phát Wi-Fi riêng, nên hệ thống không phụ thuộc Wi-Fi của trường (thường phải đăng nhập qua trang web hoặc dùng WPA2-Enterprise, ESP32 khó kết nối). Cấu hình và địa chỉ cụ thể xem Hình 4."));
P.push(...img("so_do_mang.png", 280, 187, "Hình 4. Sơ đồ mạng và kết nối dịch vụ"));
P.push(
  bl([run("Mạng: "), run("hostapd + dnsmasq trên wlan0, SSID TramDungCu, WPA2-PSK, dải 192.168.4.0/24, Pi tại 192.168.4.1; ESP32 (.11) và điện thoại camera (.12) giữ IP cố định theo địa chỉ MAC. Internet cho Telegram, Email và NTP lấy qua điện thoại chia sẻ mạng bằng USB (usb0), không bật NAT.")]),
  bl([run("Web: "), run("FastAPI (uvicorn, systemd) trên Pi phục vụ giao diện, REST và WebSocket ở cổng 8000, truy cập qua http://tram.local:8000 hoặc mã QR; chỉ dùng HTTP trong mạng kín. Bố cục giao diện xem Hình 5.")]),
  bl([run("Dữ liệu: "), run("SQLite (WAL) trên Pi, sao lưu hằng ngày ra USB; ảnh khay lưu 30 ngày; sinh viên đăng nhập bằng MSSV + PIN, quản lý bằng mật khẩu; MQTT có user và ACL riêng cho từng node.")]),
);
P.push(...img("wf_giaodien.png", 260, 147, "Hình 5. Bố cục giao diện web: (a) trang quản lý; (b) trang sinh viên"));

// ================= 7
P.push(h1("8. Danh sách linh kiện dự kiến"));
P.push(tcap("Bảng 6. Linh kiện chính, chức năng và chân kết nối"));
P.push(table([3200, 2700, 3500],
  ["Linh kiện", "Chức năng", "Giao tiếp và chân kết nối"],
  [
    ["Raspberry Pi 4 (4 GB), nguồn 5,1 V, 3 A", "Gateway: Mosquitto, FastAPI + SQLite, suy luận AI, phát Wi-Fi riêng", "Wi-Fi 2,4 GHz (hostapd), USB; cổng MIPI CSI-2 chưa dùng ở bản demo"],
    ["Điện thoại dư làm camera IP", "Chụp ảnh dụng cụ trên khay trả", "Wi-Fi TramDungCu, IP 192.168.4.12, HTTP :8080; sạc riêng qua cổng USB-C của củ sạc"],
    ["ESP32-WROOM-32 (1 board) + đế mở rộng cổng vít", "Điều khiển quầy trả và hộp chứa đồ: đọc cảm biến, điều khiển, MQTT", "Wi-Fi 2,4 GHz tới Pi 4; chân theo Bảng 4"],
    ["Breadboard 830 lỗ", "Cắm LED, điện trở, S8050, BSS138, thanh nguồn 5 V và 3,3 V", "Nối với đế vít ESP32 bằng dây đơn lõi"],
    ["MFRC522", "Đọc thẻ sinh viên 13,56 MHz", "SPI: SCK 18, MISO 19, MOSI 23, SS 5, RST 27; cấp 3,3 V"],
    ["Load cell 1 kg × 2 và HX711 × 2", "Cân khay trả và cân hộp chứa đồ", "Khay: DOUT 34, SCK 32. Hộp: DOUT 35, SCK 33"],
    ["Servo SG90", "Khóa/mở nắp hộp chứa đồ", "PWM 50 Hz từ GPIO 13; nguồn 5 V, tụ 1000 µF"],
    ["LCD 16 × 2 + PCF8574, BSS138", "Hiển thị hướng dẫn tại quầy", "I2C: SDA 21, SCL 22, 0x27; BSS138 đổi mức 3,3 và 5 V"],
    ["DHT22", "Đo nhiệt độ, độ ẩm trong hộp", "1-Wire, GPIO 14, điện trở kéo lên"],
    ["LED đỏ/xanh × 2, còi, đèn khay, nút báo hỏng", "Báo hiệu trạng thái hộp, cảnh báo, chiếu sáng khay, báo hỏng", "Còi 25, đèn khay 26, nút 4; LED đỏ 16, LED xanh 17; điện trở 330 Ω"],
    ["Củ sạc 65 W, board breakout USB-C 5,1 kΩ, tụ lọc, polyfuse, diode Schottky", "Cấp nguồn 5 V cho ESP32, servo và breadboard", "5 V vào VIN qua diode; servo nguồn riêng, chung GND; 3,3 V lấy từ bộ điều áp trên board"],
  ], [], [], false));
P.push(gap());

// ================= 9
P.push(h1("9. Phương án đánh giá"));
P.push(p("Sau khi lắp ráp, nhóm đo lại từng thông số ở Bảng 1 theo cách ở Bảng 7 và ghi vào cột kết quả. Thông số nào chưa đạt thì giải thích nguyên nhân và cải tiến, không đánh giá bằng nhận xét định tính như “ổn định”, “tiết kiệm năng lượng” khi chưa có số đo."));
P.push(tcap("Bảng 7. Đối chiếu thông số mục tiêu với kết quả đo"));
P.push(table([2600, 3700, 1700, 1400],
  ["Thông số mục tiêu", "Cách đo", "Kết quả đo", "Đạt"],
  [
    ["Đọc thẻ ≥ 3 cm", "Quẹt thẻ 20 lần ở 3 cm, đếm số lần đọc đúng UID", "", ""],
    ["Sai số cân ≤ ±2 g", "Vật mẫu 10/50/100/500 g, lặp 20 lần, 5 vị trí trên khay; so với cân tiểu ly", "", ""],
    ["Ổn định số cân ≤ 1 s", "Từ lúc đặt vật đến khi cờ ổn định, đo 20 lần", "", ""],
    ["Đếm pin đúng 100 %", "Đặt/lấy 1 - 4 cell, 20 lần mỗi mức", "", ""],
    ["Nhận diện chính xác ≥ 90 %", "Tập kiểm thử riêng 6 lớp, không dùng khi huấn luyện", "", ""],
    ["Suy luận ≤ 0,5 s", "Đo 100 lần trên Pi 4", "", ""],
    ["Độ trễ mở hộp ≤ 3 s", "Đối chiếu mốc thời gian trong log ESP32 và backend", "", ""],
    ["Phát hiện mất kết nối ≤ 60 s", "Ngắt nguồn ESP32, ghi thời gian đến khi báo “offline”", "", ""],
    ["Nhiệt độ ±0,5 °C, độ ẩm ±5 %RH", "So với nhiệt ẩm kế chuẩn", "", ""],
    ["Công suất < 10 W", "Đồng hồ đo công suất USB ở tải đầy", "", ""],
  ], [], [], false));
P.push(gap());
P.push(p("Lưu ý: mọi số liệu hiệu năng trong bản này là mục tiêu hoặc ước tính, chưa đo."));


P.push(h2("Tài liệu tham khảo"));
P.push(...numList([
  "NXP Semiconductors, “MFRC522 Standard performance MIFARE and NTAG frontend,” datasheet.",
  "Avia Semiconductor, “HX711 24-bit ADC for weigh scales,” datasheet.",
  "OASIS, “MQTT Version 3.1.1,” OASIS Standard, 29/10/2014.",
  "Eclipse Foundation, “mosquitto.conf(5) manual,” Eclipse Mosquitto.",
  "S. Kelley, “Dnsmasq man page,” Dnsmasq documentation.",
  "SQLite Consortium, “Write-Ahead Logging,” SQLite documentation.",
]));

const doc = new Document({
  creator: "Nhóm sinh viên",
  title: "Báo cáo tóm tắt - Trạm mượn trả dụng cụ thông minh ứng dụng Edge AI",
  styles: { default: { document: { run: { font: FONT, size: S } } } },
  numbering: { config: numberingConfigs },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1134, bottom: 1134, left: 1701, right: 1134 } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER,
      children: [new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 22 })] })] }) },
    children: P,
  }],
});
Packer.toBuffer(doc).then((buf) => {
  fs.writeFileSync(OUT, buf);
  console.log("written", buf.length);
  // ghép bìa vào đầu file (cần Python); đặt NO_COVER=1 để bỏ qua
  if (!process.env.NO_COVER) {
    require("child_process").execFileSync("python", ["-X", "utf8", path.join(__dirname, "add_cover.py"), OUT], { stdio: "inherit" });
  }
});
