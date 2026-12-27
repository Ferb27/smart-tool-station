// Trang quản lý: dữ liệu thật từ backend (api.js). Cảm biến đẩy qua WebSocket, các bảng tải lại mỗi 5 giây
// và ngay khi phiên, hộp hoặc đăng ký thẻ đổi trạng thái.
var live = {};
var nhanKetNoi = false;
var mqttOk = false;
var tools = [];
var giaoDich = [];
var canhBao = [];
var suKien = [];
var nguoiDung = [];
var dauVanCu = "";

var DIEM_TOI_DA = 150;            // 150 điểm x 2 giây = 5 phút
var lichSu = { khay: [], hop: [], nhiet: [], am: [] };

var LOI_NGUOI_DUNG = {
  bad_mssv: "MSSV gồm 6 - 12 chữ số.", bad_name: "Họ tên dài 1 - 60 ký tự.", bad_pin: "PIN gồm đúng 6 chữ số.",
  mssv_exists: "MSSV này đã có.", esp32_offline: "Thiết bị ở quầy đang offline.", busy: "Hộp đang mở, đợi xong rồi thử lại.",
  no_user: "Không có sinh viên này.", not_outstanding: "Giao dịch này không còn gì phải trả.",
  not_anomaly: "Giao dịch này đã được xử lý."
};

function datHtml(el, html) {
  if (el.getAttribute("data-html") !== html) {
    el.innerHTML = html;
    el.setAttribute("data-html", html);
  }
}

function so(x, soLe) {
  return typeof x === "number" ? x.toLocaleString("vi-VN", { minimumFractionDigits: soLe, maximumFractionDigits: soLe }) : "—";
}

function laPin(t) { return t.kind === "battery"; }

// Dùng khi đồ đã vào hộp mà hệ thống chưa ghi (ví dụ Pi khởi động lại giữa lúc trả)
function nutDaTra(g, soLuong) {
  return " <button type=\"button\" class=\"btn-action\" data-return=\"" + g.id + "\" data-mon=\"" +
         soLuong + " " + esc(g.tool_name) + "\">Ghi đã trả</button>";
}

function ketQuaGiaoDich(g) {
  if (g.status === "returned" && g.debt_qty > 0) {
    return "<span class=\"mono is-warn\">▲ ĐÃ TRẢ, NỢ " + g.debt_qty + "</span>" + nutDaTra(g, g.debt_qty) +
           " <button type=\"button\" class=\"btn-action\" data-cleardebt=\"" + g.id + "\">Xóa nợ</button>";
  }
  if (g.status === "borrowed" && g.qty > g.qty_returned) {
    var muon = giayDen(g.due_at) < 0 ? "<span class=\"mono is-warn\">▲ QUÁ HẠN</span>"
                                     : "<span class=\"mono is-muted\">○ ĐANG MƯỢN</span>";
    return muon + nutDaTra(g, g.qty - g.qty_returned);
  }
  if (g.status === "anomaly") {
    var nut = function (to, chu) {
      return " <button type=\"button\" class=\"btn-action\" data-resolve=\"" + g.id + "\" data-to=\"" + to + "\">" + chu + "</button>";
    };
    return "<span class=\"mono is-warn\">▲ KHỐI LƯỢNG LỆCH</span>" + nut("borrowed", "Ghi đã mượn") + nut("cancelled", "Hủy");
  }
  var ten = { cancelled: "<span class=\"mono\">ĐÃ HỦY</span>",
              pending: "<span class=\"mono is-muted\">CHỜ LẤY ĐỒ</span>",
              returned: "<span class=\"mono\">ĐÃ TRẢ</span>" };
  return ten[g.status] || esc(g.status);
}

// ---------- tab Tổng quan ----------
function veThongKe() {
  var sanCo = [], dangMuon = [], choKiemTra = [], quaHan = [], pin = null;
  var i;
  for (i = 0; i < tools.length; i++) {
    var t = tools[i];
    if (laPin(t)) { pin = t; continue; }
    if (t.faulty) { choKiemTra.push(t.name); }
    else if (t.qty_available < 1) { dangMuon.push(t.name); }
    else { sanCo.push(t.name); }
  }
  for (i = 0; i < giaoDich.length; i++) {
    var g = giaoDich[i];
    if (g.status === "borrowed" && g.qty > g.qty_returned && giayDen(g.due_at) < 0) {
      quaHan.push(g.tool_name + " · " + g.mssv);
    }
  }
  function dat(id, text) { document.getElementById(id).textContent = text; }
  function dsc(a, rong) { return a.length ? a.join(", ") : rong; }
  dat("stat-available", sanCo.length);
  dat("stat-available-sub", dsc(sanCo, "Không có"));
  dat("stat-borrowed", dangMuon.length);
  dat("stat-borrowed-sub", dsc(dangMuon, "Không có"));
  dat("stat-overdue", quaHan.length);
  document.getElementById("stat-overdue").className = "metric-val mono" + (quaHan.length ? " is-warn" : "");
  dat("stat-overdue-sub", dsc(quaHan, "Không có quá hạn"));
  dat("stat-check", choKiemTra.length);
  dat("stat-check-sub", choKiemTra.length ? choKiemTra.join(", ") + " · báo hỏng" : "Không có");
  if (pin) {
    var thap = pin.qty_available <= 2;
    dat("stat-battery", pin.qty_available);
    dat("stat-battery-total", "/" + pin.qty_total);
    dat("stat-battery-warn", thap ? "▲" : "");
    document.getElementById("stat-battery-wrap").className = "metric-val mono" + (thap ? " is-warn" : "");
    dat("stat-battery-sub", (thap ? "Sắp hết (≤ 2 cell) · " : "") + so(pin.unit_mass_g, 1) + " g/cell · tối đa 4/người");
  }
}

function veThietBi() {
  var esp = live.status;
  var espOnline = esp && esp.value === "online";
  var html =
    "<tr><td>ESP32 (quầy + hộp)</td><td>" + (espOnline ? "<span class=\"mono\">● ONLINE</span>" : "<span class=\"mono is-warn\">▲ OFFLINE</span>") +
    "</td><td class=\"mono\">" + (esp ? gioPhut(esp.time, true) : "chưa nhận") + "</td><td class=\"is-muted\">Last Will lab/ctrl/status</td></tr>" +
    "<tr><td>Raspberry Pi 4</td><td>" + (live.pi ? "<span class=\"mono" + (live.pi.temp >= 80 ? " is-warn\">▲ " : "\">● ") + so(live.pi.temp, 1) + " °C</span>" : "<span class=\"mono\">—</span>") +
    "</td><td class=\"mono\">—</td><td class=\"is-muted\">Nhiệt độ CPU, từ 80 °C Pi giảm xung</td></tr>" +
    "<tr><td>Broker MQTT (Pi)</td><td>" + (mqttOk ? "<span class=\"mono\">● ĐÃ NỐI</span>" : "<span class=\"mono is-warn\">▲ CHƯA NỐI</span>") +
    "</td><td class=\"mono\">—</td><td class=\"is-muted\">Mosquitto, backend là một client</td></tr>" +
    "<tr><td>Trình duyệt này</td><td>" + (nhanKetNoi ? "<span class=\"mono\">● WEBSOCKET</span>" : "<span class=\"mono is-warn\">▲ MẤT KẾT NỐI</span>") +
    "</td><td class=\"mono\">—</td><td class=\"is-muted\">Tự nối lại sau 3 giây</td></tr>";
  datHtml(document.getElementById("devices-body"), html);
}

function veCanhBao() {
  var ds = [];
  if (live.env && live.env.rh > 70) {
    ds.push({ gio: gioPhut(live.env.time), kind: "humidity", message: "Độ ẩm trong hộp " + so(live.env.rh, 1) + " %RH, vượt 70 %RH: kiểm tra gói hút ẩm." });
  }
  for (var i = 0; i < canhBao.length; i++) {
    ds.push({ gio: gioPhut(canhBao[i].created_at), kind: canhBao[i].kind, message: canhBao[i].message });
  }
  document.getElementById("alerts-count-text").textContent = ds.length + " MỤC";
  var html = "";
  for (var j = 0; j < ds.length; j++) {
    html += "<tr><td class=\"mono\">" + esc(ds[j].gio) + "</td><td class=\"mono is-warn\">▲ " + esc(ds[j].kind) +
            "</td><td>" + esc(ds[j].message) + "</td></tr>";
  }
  datHtml(document.getElementById("alerts-body"), html || "<tr><td colspan=\"3\" class=\"is-muted\">Không có cảnh báo.</td></tr>");
}

function veNhatKy() {
  var html = "";
  for (var i = 0; i < suKien.length; i++) {
    var e = suKien[i];
    html += "<div class=\"log-line\"><span class=\"log-line-time\">" + gioPhut(e.received_at, true) + "</span> " +
            "<span class=\"log-line-eid\">" + esc(e.eid) + "</span> " + esc(e.topic.replace("lab/", "")) + " " + esc(e.payload) + "</div>";
  }
  datHtml(document.getElementById("event-log-list"), html || "<div class=\"log-line is-muted\">Chưa có sự kiện.</div>");
  var env = live.env;
  document.getElementById("overview-env-summary").textContent =
    "DHT11: " + (env ? so(env.t, 1) : "—") + " °C · " + (env ? so(env.rh, 1) : "—") + " %RH";
}

// ---------- tab Giao dịch, Kho ----------
function veGiaoDich() {
  document.getElementById("transactions-count-text").textContent = giaoDich.length + " GIAO DỊCH";
  var html = "";
  for (var i = 0; i < giaoDich.length; i++) {
    var g = giaoDich[i];
    html += "<tr><td class=\"mono\">#" + g.id + "</td><td>" + esc(g.user_name) + " <span class=\"mono cell-sub\">" + esc(g.mssv) + "</span></td>" +
      "<td>" + esc(g.tool_name) + (g.qty > 1 ? " × " + g.qty : "") + "</td><td class=\"mono\">" + gioPhut(g.borrowed_at) + "</td>" +
      "<td class=\"mono\">" + (g.status === "borrowed" ? gioPhut(g.due_at) : "—") + "</td><td>" + ketQuaGiaoDich(g) +
      (g.note ? " <span class=\"cell-sub\">" + esc(g.note) + "</span>" : "") + "</td></tr>";
  }
  datHtml(document.getElementById("transactions-body"), html || "<tr><td colspan=\"6\" class=\"is-muted\">Chưa có giao dịch.</td></tr>");
}

function trangThaiKho(t) {
  if (t.faulty) { return "<span class=\"mono is-warn\">▲ CHỜ KIỂM TRA</span>"; }
  if (laPin(t)) {
    return t.qty_available <= 2 ? "<span class=\"mono is-warn\">▲ SẮP HẾT</span>" : "<span class=\"mono\">● CÒN HÀNG</span>";
  }
  return t.qty_available < 1 ? "<span class=\"mono is-muted\">○ ĐANG MƯỢN</span>" : "<span class=\"mono\">● SẴN CÓ</span>";
}

function veKho() {
  var html = "";
  for (var i = 0; i < tools.length; i++) {
    var t = tools[i];
    var nut = laPin(t) ? "<span class=\"mono is-muted\">—</span>" :
      (t.faulty ? "<button type=\"button\" class=\"btn-action\" data-clear=\"" + t.id + "\">Đã kiểm tra</button>"
                : "<button type=\"button\" class=\"btn-action\" data-fault=\"" + t.id + "\">Đặt chờ kiểm tra</button>");
    html += "<tr><td class=\"mono\">#" + t.id + "</td><td>" + esc(t.name) + "</td>" +
      "<td class=\"mono col-right\">" + t.qty_available + " / " + t.qty_total + "</td>" +
      "<td class=\"mono col-right\">" + so(t.unit_mass_g, 1) + " g" + (laPin(t) ? " / cell" : "") + "</td>" +
      "<td class=\"mono col-right\">± " + so(t.tolerance_g, 1) + " g</td><td>" + trangThaiKho(t) + "</td>" +
      "<td class=\"col-right\">" + nut + "</td></tr>";
  }
  datHtml(document.getElementById("inventory-body"), html);

  var box = live.box || {};
  var dong = "";
  for (var j = 0; j < tools.length; j++) {
    dong += "<div class=\"schematic-tool-row\"><span>" + esc(tools[j].name) + "</span><span>" + trangThaiKho(tools[j]) + "</span></div>";
  }
  var coCanhBao = tools.some(function (t) { return t.faulty; });
  datHtml(document.getElementById("compartment-schematic"),
    "<div class=\"schematic-box" + (coCanhBao ? " is-warn-border" : "") + "\">" +
    "<div class=\"schematic-head\"><span class=\"schematic-title\">HỘP CHỨA ĐỒ</span><span class=\"schematic-lock\">" +
    (box.lock === "open" ? "ĐANG MỞ" : box.lock === "locked" ? "KHÓA" : "—") + "</span></div>" +
    "<div class=\"schematic-weight\"><span class=\"section-label\">CÂN HIỆN TẠI</span><span class=\"schematic-weight-val\">" +
    so(box.g, 1) + " g" + (box.stable === false ? " (đang dao động)" : "") + "</span></div>" +
    "<div class=\"schematic-tools\">" + dong + "</div></div>");
}

// ---------- tab Thiết lập ----------
function veNguoiDung() {
  document.getElementById("users-count-text").textContent = nguoiDung.length + " NGƯỜI";
  var html = "";
  for (var i = 0; i < nguoiDung.length; i++) {
    var u = nguoiDung[i];
    html += "<tr><td class=\"mono\">" + esc(u.mssv) + "</td><td>" + esc(u.name) + "</td>" +
      "<td>" + (u.has_card ? "<span class=\"mono\">● ĐÃ CÓ THẺ</span>" : "<span class=\"mono is-warn\">▲ CHƯA CÓ THẺ</span>") + "</td>" +
      "<td>" + (u.active ? "<span class=\"mono\">● HOẠT ĐỘNG</span>" : "<span class=\"mono is-warn\">▲ BỊ KHÓA</span>") + "</td>" +
      "<td class=\"col-right\"><button type=\"button\" class=\"btn-action\" data-enroll=\"" + u.id + "\">" + (u.has_card ? "Đổi thẻ" : "Đăng ký thẻ") + "</button> " +
      "<button type=\"button\" class=\"btn-action\" data-active=\"" + u.id + "\" data-to=\"" + (u.active ? 0 : 1) + "\">" + (u.active ? "Khóa" : "Mở khóa") + "</button></td></tr>";
  }
  datHtml(document.getElementById("users-body"), html || "<tr><td colspan=\"5\" class=\"is-muted\">Chưa có sinh viên.</td></tr>");
}

function veDangKyThe() {
  var e = live.enroll;
  var box = document.getElementById("enroll-status-box");
  var huy = document.getElementById("enroll-cancel-btn");
  var text = "Chọn một sinh viên trong danh sách bên dưới rồi bấm \"Đăng ký thẻ\".";
  var canhBaoText = false;
  if (e) {
    if (e.status === "waiting") { text = "Đang chờ quẹt thẻ cho " + e.name + " ở quầy... còn " + Math.max(0, giayDen(e.expires)) + " giây."; }
    else if (e.status === "done") { text = "● Đã đăng ký thẻ cho " + e.name + "."; }
    else if (e.status === "duplicate") { text = "▲ Thẻ này đã thuộc người khác. Quẹt thẻ khác cho " + e.name + "."; canhBaoText = true; }
    else if (e.status === "timeout") { text = "▲ Hết giờ, chưa nhận được thẻ cho " + e.name + "."; canhBaoText = true; }
    else if (e.status === "cancelled") { text = "Đã hủy đăng ký thẻ cho " + e.name + "."; }
  }
  box.textContent = text;
  box.className = "enroll-status mono" + (canhBaoText ? " is-warn" : "");
  huy.hidden = !(e && (e.status === "waiting" || e.status === "duplicate"));
}

function veFirmware() {
  var o = live.ota;
  var box = document.getElementById("ota-status-box");
  var text = "Chưa biết phiên bản đang chạy.";
  var canh = false;
  if (o && o.fw) { text = "Đang chạy bản " + o.fw + "."; }
  if (o && o.state === "sent") { text = "Đang cập nhật lên " + o.target + "... (quầy tạm ngừng khoảng 30 giây)"; }
  else if (o && o.state === "ok") { text = "● Đã cập nhật lên " + o.fw + "."; }
  else if (o && o.state === "failed") { text = "▲ Cập nhật " + o.target + " thất bại: " + o.detail + ". Đang chạy bản " + o.fw + "."; canh = true; }
  box.textContent = text;
  box.className = "enroll-status mono" + (canh ? " is-warn" : "");
}

// ---------- tab Cảm biến ----------
function veSoDoCamBien() {
  var tray = live.tray, box = live.box, env = live.env;
  function dat(id, text) { document.getElementById(id).textContent = text; }
  dat("live-khay", tray ? so(tray.m, 1) : "—");
  dat("live-hop", box ? so(box.g, 1) : "—");
  dat("live-hop-note", box ? (box.lock === "open" ? "đang mở" : "khóa") : "—");
  dat("weight-updated", gioPhut((tray || box || {}).time, true));
  dat("live-rh", env ? so(env.rh, 1) : "—");
  dat("live-temp", env ? so(env.t, 1) : "—");
  document.getElementById("live-rh-wrap").className = "readout-num mono" + (env && env.rh > 70 ? " is-warn" : "");
  dat("env-updated", gioPhut((env || {}).time, true));
}

// Lấy mẫu mỗi 2 giây (giữ giá trị gần nhất; khay trống thì ESP32 đã gửi một bản tin 0 g)
function layMau() {
  function them(mang, v) { mang.push(v); if (mang.length > DIEM_TOI_DA) { mang.shift(); } }
  var tray = live.tray, box = live.box, env = live.env;
  them(lichSu.khay, tray ? tray.m : null);
  them(lichSu.hop, box ? box.g : null);
  them(lichSu.nhiet, env ? env.t : null);
  them(lichSu.am, env ? env.rh : null);
  veBieuDo();
}

// Biểu đồ đường vẽ tay bằng canvas (không dùng Chart.js vì mạng Wi-Fi của trạm không có Internet).
// series: [{v: mảng, mau, khung}]; chung = true thì dùng chung một thang đo.
// khung: thang đo tối thiểu [thấp, cao], để nhiễu nhỏ không bị phóng to; số vượt khung thì thang tự nới.
function veDuong(canvas, series, chung) {
  if (!canvas.offsetParent) { return; }                  // tab đang ẩn
  // canvas nằm tuyệt đối trong .chart-box và có kích thước tường minh, nếu không điểm ảnh làm phình bố cục
  var dpr = window.devicePixelRatio || 1;
  var w = canvas.parentNode.clientWidth, h = canvas.parentNode.clientHeight;
  canvas.style.cssText = "position:absolute;left:0;top:0;width:" + w + "px;height:" + h + "px";
  canvas.width = w * dpr;
  canvas.height = h * dpr;
  var c = canvas.getContext("2d");
  c.scale(dpr, dpr);
  var trai = 46, phai = chung ? 10 : 46, tren = 8, duoi = 18;
  var thang = [];
  var i, j;
  for (i = 0; i < series.length; i++) {
    var nguon = chung ? series : [series[i]];
    var lo = series[i].khung[0], hi = series[i].khung[1];
    for (var k = 0; k < nguon.length; k++) {
      for (j = 0; j < nguon[k].v.length; j++) {
        var x = nguon[k].v[j];
        if (x !== null) { lo = Math.min(lo, x); hi = Math.max(hi, x); }
      }
    }
    thang.push([lo, hi]);
  }
  c.font = "11px monospace";
  c.strokeStyle = "#d8dde0";
  c.lineWidth = 1;
  for (i = 0; i <= 4; i++) {                              // lưới ngang
    var y = tren + (h - tren - duoi) * i / 4;
    c.beginPath(); c.moveTo(trai, y); c.lineTo(w - phai, y); c.stroke();
  }
  for (i = 0; i < series.length; i++) {
    var s = series[i], t = thang[i];
    c.fillStyle = s.mau;
    c.textAlign = (chung || i === 0) ? "right" : "left";
    var xNhan = (chung || i === 0) ? trai - 4 : w - phai + 4;
    if (!chung || i === 0) {
      for (j = 0; j <= 4; j++) {                           // số ở từng đường lưới
        c.fillText(String(+(t[1] - (t[1] - t[0]) * j / 4).toFixed(1)), xNhan, tren + (h - tren - duoi) * j / 4 + 4);
      }
    }
    c.strokeStyle = s.mau;
    c.lineWidth = 1.5;
    c.beginPath();
    var dangVe = false;
    for (j = 0; j < s.v.length; j++) {
      if (s.v[j] === null) { dangVe = false; continue; }
      var px = (w - phai) - (w - trai - phai) * (s.v.length - 1 - j) / (DIEM_TOI_DA - 1);   // mới nhất ở bên phải
      var py = tren + (h - tren - duoi) * (1 - (s.v[j] - t[0]) / (t[1] - t[0]));
      if (dangVe) { c.lineTo(px, py); } else { c.moveTo(px, py); dangVe = true; }
    }
    c.stroke();
  }
}

function veBieuDo() {
  veDuong(document.getElementById("weight-chart"),
    [{ v: lichSu.khay, mau: "#2C6E7F", khung: [0, 100] }, { v: lichSu.hop, mau: "#242C32", khung: [0, 100] }], true);
  veDuong(document.getElementById("env-chart"),
    [{ v: lichSu.am, mau: "#2C6E7F", khung: [0, 100] }, { v: lichSu.nhiet, mau: "#C56A3D", khung: [0, 50] }], false);
}

// ---------- tải dữ liệu, WebSocket ----------
function veTatCa() {
  veThongKe();
  veThietBi();
  veCanhBao();
  veNhatKy();
  veGiaoDich();
  veKho();
  veNguoiDung();
  veDangKyThe();
  veFirmware();
  veSoDoCamBien();
  document.getElementById("link-state").textContent = nhanKetNoi ? "● TRỰC TIẾP" : "▲ MẤT KẾT NỐI";
}

function taiDuLieu() {
  return Promise.all([
    goiApi("GET", "/api/tools"), goiApi("GET", "/api/transactions?limit=100"), goiApi("GET", "/api/alerts?limit=50"),
    goiApi("GET", "/api/events?limit=30"), goiApi("GET", "/api/users"), goiApi("GET", "/api/health")
  ]).then(function (kq) {
    tools = kq[0]; giaoDich = kq[1]; canhBao = kq[2]; suKien = kq[3]; nguoiDung = kq[4]; mqttOk = kq[5].mqtt;
    veTatCa();
  });
}

function khiCoTrangThai(state) {
  live = state;
  if (live.borrow_minutes) { document.getElementById("borrow-time-box").textContent = "Đang đặt: " + live.borrow_minutes + " phút."; }
  var dauVan = JSON.stringify([state.session, state.borrow, state.last_result, state.enroll, state.status, state.ota]);
  if (dauVan !== dauVanCu) {
    dauVanCu = dauVan;
    taiDuLieu();
  } else {
    veTatCa();
  }
}

// ---------- thao tác ----------
function thongBaoLoi(loi) {
  return LOI_NGUOI_DUNG[loi.error] || loi.message;
}

document.getElementById("logout-btn").addEventListener("click", dangXuat);

document.getElementById("transactions-body").addEventListener("click", function (e) {
  var id = e.target.getAttribute("data-cleardebt");
  if (id && confirm("Xóa nợ của giao dịch #" + id + "? Người này sẽ mượn lại được.")) {
    goiApi("POST", "/api/transactions/" + id + "/clear_debt").then(taiDuLieu);
  }
  var tra = e.target.getAttribute("data-return");
  if (tra && confirm("Chỉ bấm khi đã kiểm tra hộp và thấy đủ " + e.target.getAttribute("data-mon") +
                     ". Ghi giao dịch #" + tra + " là đã trả?")) {
    goiApi("POST", "/api/transactions/" + tra + "/return").then(taiDuLieu).catch(function (loi) {
      alert(thongBaoLoi(loi));
    });
  }
  var xuLy = e.target.getAttribute("data-resolve"), to = e.target.getAttribute("data-to");
  if (xuLy && confirm("Chỉ bấm khi đã kiểm tra hộp. " +
                      (to === "borrowed" ? "Ghi giao dịch #" + xuLy + " là đã mượn?"
                                         : "Hủy giao dịch #" + xuLy + " (người này không lấy gì)?"))) {
    goiApi("POST", "/api/transactions/" + xuLy + "/resolve/" + to).then(taiDuLieu).catch(function (loi) {
      alert(thongBaoLoi(loi));
    });
  }
});

document.getElementById("inventory-body").addEventListener("click", function (e) {
  var clear = e.target.getAttribute("data-clear"), fault = e.target.getAttribute("data-fault");
  if (clear || fault) {
    goiApi("POST", "/api/tools/" + (clear || fault) + (clear ? "/clear_fault" : "/fault")).then(taiDuLieu);
  }
});

document.getElementById("users-body").addEventListener("click", function (e) {
  var enroll = e.target.getAttribute("data-enroll"), active = e.target.getAttribute("data-active");
  if (enroll) {
    goiApi("POST", "/api/users/" + enroll + "/enroll").catch(function (loi) {
      var box = document.getElementById("enroll-status-box");
      box.textContent = "▲ " + thongBaoLoi(loi);
      box.className = "enroll-status mono is-warn";
    });
  }
  if (active) {
    goiApi("POST", "/api/users/" + active + "/active", { active: e.target.getAttribute("data-to") === "1" }).then(taiDuLieu);
  }
});

document.getElementById("enroll-cancel-btn").addEventListener("click", function () {
  goiApi("POST", "/api/enroll/cancel");
});

document.getElementById("user-form").addEventListener("submit", function (e) {
  e.preventDefault();
  var nhan = document.getElementById("user-feedback");
  goiApi("POST", "/api/users", {
    mssv: document.getElementById("user-mssv").value.trim(),
    name: document.getElementById("user-name").value,
    pin: document.getElementById("user-pin").value
  }).then(function () {
    nhan.className = "report-feedback mono";
    nhan.textContent = "Đã thêm. Bấm \"Đăng ký thẻ\" ở danh sách bên dưới.";
    document.getElementById("user-form").reset();
    taiDuLieu();
  }).catch(function (loi) {
    nhan.className = "report-feedback mono is-warn";
    nhan.textContent = "▲ " + thongBaoLoi(loi);
  });
});

function baoCamera(chu, loi) {
  var nhan = document.getElementById("camera-feedback");
  nhan.className = "report-feedback mono" + (loi ? " is-warn" : "");
  nhan.textContent = chu;
}

function xemCamera() {
  var anh = document.getElementById("camera-preview");
  anh.hidden = true;
  baoCamera("Đang lấy ảnh...");
  anh.onload = function () { anh.hidden = false; baoCamera("Camera đang nối. Kiểm tra cả khay nằm trong ảnh."); };
  anh.onerror = function () { baoCamera("▲ Không lấy được ảnh. Kiểm tra IP Webcam và địa chỉ.", true); };
  anh.src = "/api/camera/image?t=" + Date.now();
}

document.getElementById("camera-view").addEventListener("click", xemCamera);

document.getElementById("camera-form").addEventListener("submit", function (e) {
  e.preventDefault();
  var o = document.getElementById("camera-url");
  baoCamera("Đang thử...");
  goiApi("POST", "/api/camera", { url: o.value }).then(function (kq) {
    o.value = kq.camera_url;
    xemCamera();
  }).catch(function (loi) {
    baoCamera("▲ " + thongBaoLoi(loi), true);
  });
});

// ---------- debug ----------
function baoDebug(chu, loi) {
  var nhan = document.getElementById("debug-feedback");
  nhan.className = "report-feedback mono" + (loi ? " is-warn" : "");
  nhan.textContent = chu;
}

document.getElementById("tab-thiet-lap").addEventListener("click", function (e) {
  var viec = e.target.getAttribute("data-debug");
  if (!viec) { return; }
  if (viec === "reset" && !confirm("Xóa toàn bộ lịch sử mượn trả và cảnh báo, đặt kho về đầy? " +
      "Giữ sinh viên và thẻ. Dữ liệu cũ được sao lưu trên Pi. Hãy cất đủ đồ vào hộp trước.")) { return; }
  goiApi("POST", "/api/debug/" + viec).then(function (kq) {
    baoDebug(kq.backup ? "Đã xóa. Bản sao lưu: " + kq.backup : "Đã gửi lệnh.");
    if (kq.backup) { taiDuLieu(); }
  }).catch(function (loi) {
    baoDebug("▲ " + thongBaoLoi(loi), true);
  });
});

document.getElementById("ai-test-btn").addEventListener("click", function () {
  var anh = document.getElementById("ai-test-image");
  anh.hidden = true;
  baoDebug("Đang chụp...");
  goiApi("POST", "/api/ai/classify", {}).then(function (kq) {
    baoDebug("Nhận ra: " + kq.label + " (" + Math.round(kq.confidence * 100) + " %), chụp " +
             kq.capture_ms + " ms, nhận diện " + kq.infer_ms + " ms.");
    anh.src = "/api/ai/image/" + encodeURIComponent(kq.eid);
    anh.hidden = false;
  }).catch(function (loi) {
    baoDebug("▲ " + thongBaoLoi(loi), true);
  });
});

document.getElementById("borrow-time-form").addEventListener("submit", function (e) {
  e.preventDefault();
  var nhan = document.getElementById("borrow-time-feedback");
  var phut = Number(document.getElementById("borrow-minutes").value);
  goiApi("POST", "/api/settings", { borrow_minutes: phut }).then(function () {
    nhan.className = "report-feedback mono";
    nhan.textContent = "Đã lưu " + phut + " phút.";
  }).catch(function (loi) {
    nhan.className = "report-feedback mono is-warn";
    nhan.textContent = "▲ " + thongBaoLoi(loi);
  });
});

document.getElementById("shutdown-btn").addEventListener("click", function () {
  if (!confirm("Tắt trạm? Web sẽ không dùng được cho đến khi cắm lại điện.")) { return; }
  var nhan = document.getElementById("shutdown-feedback");
  goiApi("POST", "/api/system/shutdown", { confirm: true }).then(function () {
    nhan.className = "report-feedback mono";
    nhan.textContent = "Đang tắt. Chờ đèn Pi tắt hẳn rồi rút điện.";
  }).catch(function (loi) {
    nhan.className = "report-feedback mono is-warn";
    nhan.textContent = "▲ " + thongBaoLoi(loi);
  });
});

document.getElementById("zero-box-btn").addEventListener("click", function () {
  if (!confirm("Hộp đã trống hẳn (không còn dụng cụ, pin) và nắp đã đóng? Số cân hiện tại sẽ thành 0 g.")) { return; }
  var nhan = document.getElementById("zero-box-feedback");
  goiApi("POST", "/api/box/zero").then(function () {
    nhan.className = "report-feedback mono";
    nhan.textContent = "Đã gửi lệnh. Đợi vài giây, số cân hộp phải về gần 0 g.";
  }).catch(function (loi) {
    nhan.className = "report-feedback mono is-warn";
    nhan.textContent = "▲ " + thongBaoLoi(loi);
  });
});

document.getElementById("ota-form").addEventListener("submit", function (e) {
  e.preventDefault();
  var nhan = document.getElementById("ota-feedback");
  var ban = document.getElementById("ota-version").value.trim();
  if (!confirm("Cập nhật firmware ESP32 lên bản " + ban + "? Quầy tạm ngừng khoảng 30 giây.")) { return; }
  goiApi("POST", "/api/ota/start", { version: ban }).then(function () {
    nhan.className = "report-feedback mono";
    nhan.textContent = "Đã gửi lệnh.";
  }).catch(function (loi) {
    nhan.className = "report-feedback mono is-warn";
    nhan.textContent = "▲ " + thongBaoLoi(loi);
  });
});

// ---------- chuyển tab ----------
var DANH_SACH_TAB = ["tong-quan", "cam-bien", "giao-dich", "kho", "thiet-lap"];

function chonTab() {
  var ten = location.hash.replace("#", "");
  if (DANH_SACH_TAB.indexOf(ten) === -1) { ten = "tong-quan"; }
  var nut = document.querySelectorAll(".nav-tab[data-tab]");
  for (var i = 0; i < nut.length; i++) {
    nut[i].classList.toggle("active", nut[i].getAttribute("data-tab") === ten);
  }
  for (var j = 0; j < DANH_SACH_TAB.length; j++) {
    document.getElementById("tab-" + DANH_SACH_TAB[j]).classList.toggle("active", DANH_SACH_TAB[j] === ten);
  }
  veBieuDo();
}

var nutTab = document.querySelectorAll(".nav-tab[data-tab]");
for (var n = 0; n < nutTab.length; n++) {
  nutTab[n].addEventListener("click", function () { location.hash = this.getAttribute("data-tab"); });
}
window.addEventListener("hashchange", chonTab);
window.addEventListener("resize", veBieuDo);

// ---------- khởi động ----------
canDangNhap("manager").then(function () {
  chonTab();
  taiDuLieu();
  noiTrangThai(khiCoTrangThai, function (noi) {
    nhanKetNoi = noi;
    veTatCa();
  });
  setInterval(function () {
    document.getElementById("live-clock").textContent = new Date().toTimeString().substring(0, 8);
    veDangKyThe();                                      // đếm ngược thời gian chờ quẹt thẻ
  }, 1000);
  setInterval(layMau, 2000);
  setInterval(taiDuLieu, 5000);
});
