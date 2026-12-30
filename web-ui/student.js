// Trang sinh viên: dữ liệu thật từ backend (api.js). Trạng thái quầy đẩy qua WebSocket, danh sách tải lại khi có thay đổi.
var me = null;           // thông tin người đăng nhập
var live = {};           // trạng thái mới nhất từ WebSocket (phiên quẹt thẻ, hộp, kết quả...)
var tools = [];          // /api/tools
var giaoDich = [];       // /api/transactions (chỉ của mình)
var nhanKetNoi = false;
var soLuongPin = 1;
var HAN_MUC_PIN = 4;
var dauVanCu = "";

// Mã lỗi của /api/borrow -> câu tiếng Việt
var LOI_MUON = {
  no_session: "Chưa quẹt thẻ ở quầy hoặc phiên đã hết (60 giây).",
  not_your_session: "Phiên quẹt thẻ này không phải của bạn.",
  busy: "Hộp đang mở cho người khác.",
  esp32_offline: "Thiết bị ở quầy đang offline.",
  box_not_ready: "Hộp chưa sẵn sàng, đợi vài giây rồi thử lại.",
  tool_faulty: "Dụng cụ đang chờ kiểm tra.",
  not_borrower: "Bạn chỉ báo hỏng được dụng cụ mình đã mượn.",
  bad_qty: "Số lượng không hợp lệ.",
  bad_duration: "Thời gian mượn vượt mức quản lý đặt, hãy chọn lại.",
  over_limit: "Vượt hạn mức " + HAN_MUC_PIN + " cell mỗi người.",
  out_of_stock: "Không đủ tồn kho.",
  blocked: "Bạn đang quá hạn hoặc nợ pin: hãy trả đồ trước, chưa mượn thêm được."
};

function tenKetQua(st) {
  var ten = { borrowed: "ĐANG MƯỢN", cancelled: "ĐÃ HỦY (KHÔNG LẤY ĐỒ)", anomaly: "KHỐI LƯỢNG LỆCH, ĐÃ BÁO QUẢN LÝ",
              pending: "CHỜ LẤY ĐỒ", returned: "ĐÃ TRẢ", checking: "ĐÓNG NẮP ĐỂ KIỂM TRA CÂN" };
  return ten[st] || st;
}

// Chỉ vẽ lại khi nội dung đổi, để nút bấm không bị thay mất giữa lúc đang click
function datHtml(el, html) {
  if (el.getAttribute("data-html") !== html) {
    el.innerHTML = html;
    el.setAttribute("data-html", html);
  }
}

function laPinTool(t) { return t.kind === "battery"; }

// Số cái người này còn phải trả của một giao dịch (đang giữ, hoặc đã ghi nợ pin)
function conGiu(g) {
  if (g.status === "borrowed") { return g.qty - g.qty_returned; }
  return g.debt_qty > 0 ? g.debt_qty : 0;
}

function phienCuaToi() {
  return live.session && live.session.user_id === me.user_id;
}

// ---------- vẽ ----------
function veDinhDanh() {
  document.getElementById("sv-name").textContent = me.name;
  document.getElementById("sv-mssv").textContent = me.mssv;
  document.getElementById("sv-card").textContent = me.has_card ? "ĐÃ ĐĂNG KÝ" : "CHƯA ĐĂNG KÝ";
  var online = live.status && live.status.value === "online";
  var el = document.getElementById("sv-link");
  el.textContent = !nhanKetNoi ? "MẤT KẾT NỐI" : online ? "● ONLINE" : "▲ THIẾT BỊ OFFLINE";
  el.className = "meta-v mono" + (nhanKetNoi && online ? "" : " is-warn");
}

function veThongBao() {
  if (live.borrow_minutes) { document.getElementById("borrow-time").textContent = "TỐI ĐA " + live.borrow_minutes + " PHÚT"; }
  var el = document.getElementById("sv-notice");
  var box = document.getElementById("sv-notice-box");
  var text = "Quẹt thẻ ở quầy để bắt đầu mượn.";
  var canhBao = false;
  if (!nhanKetNoi) {
    text = "▲ Mất kết nối tới trạm, đang thử nối lại...";
    canhBao = true;
  } else if (!live.status || live.status.value !== "online") {
    text = "▲ Thiết bị ở quầy đang offline, chưa mượn được.";
    canhBao = true;
  } else if ((live.borrow && live.borrow.checking) || (live.return && live.return.checking)) {
    text = "▲ Đóng nắp hộp: đang kiểm tra khối lượng...";
    canhBao = true;
  } else if ((live.borrow && live.borrow.taken) || (live.return && live.return.taken)) {
    var du = live.borrow || live.return;
    var can = live.borrow ? du.qty : du.held;
    text = "▲ Đang " + (live.borrow ? "lấy ra " : "bỏ vào ") + du.taken + " viên, nhiều hơn số " + can +
      (live.borrow ? " đã chọn. Cất lại " : " đang mượn. Lấy lại ") + (du.taken - can) + " viên.";
    canhBao = true;
  } else if (live.return && live.return.missing) {
    text = "▲ Còn thiếu " + live.return.missing + " viên so với số đang mượn: bỏ nốt vào hộp. Còn " +
      Math.max(0, giayDen(live.return.deadline)) + " giây.";
    canhBao = true;
  } else if (live.return) {
    text = "Hộp đang mở: cất " + live.return.qty + " × " + live.return.tool + " vào hộp rồi đóng nắp. Còn " +
      Math.max(0, giayDen(live.return.deadline)) + " giây.";
  } else if (live.borrow) {
    text = "Hộp đang mở: lấy " + live.borrow.qty + " × " + live.borrow.tool + " rồi đóng nắp. Còn " +
      Math.max(0, giayDen(live.borrow.deadline)) + " giây.";
  } else if (phienCuaToi() && live.session.blocked) {
    text = "▲ " + (live.session.blocked === "Dang no pin" ? "Bạn đang nợ pin" : "Bạn đang quá hạn") +
      ": chỉ trả được, chưa mượn thêm. Đặt đồ cần trả lên khay, còn " + Math.max(0, giayDen(live.session.expires)) + " giây.";
    canhBao = true;
  } else if (phienCuaToi()) {
    text = "Đã quẹt thẻ. Chọn món bên dưới để mượn, hoặc đặt đồ cần trả lên khay. Còn " +
      Math.max(0, giayDen(live.session.expires)) + " giây.";
  } else if (live.session) {
    text = "Quầy đang có người khác chọn món, vui lòng đợi.";
  } else if (live.last_result && live.last_result.status === "anomaly") {
    text = "▲ Khối lượng hộp lệch, đã báo quản lý. Giao dịch chưa được ghi nhận.";
    canhBao = true;
  } else if (live.last_result && live.last_result.kind === "return" && live.last_result.status === "returned" &&
             live.last_result.shortage > 0) {
    text = "▲ Đã nhận phần trả, còn thiếu " + live.last_result.shortage + " cell: đã ghi nợ và báo quản lý.";
    canhBao = true;
  } else if (live.last_result && (live.last_result.status === "borrowed" || live.last_result.status === "returned") &&
             live.last_result.qty !== live.last_result.expected) {
    text = "▲ Số pin " + (live.last_result.kind === "return" ? "bỏ vào" : "lấy ra") + " là " + live.last_result.qty +
      ", khác số " + live.last_result.expected + ": đã ghi lại và báo quản lý.";
    canhBao = true;
  }
  el.textContent = text;
  el.className = canhBao ? "mono is-warn" : "mono";
  box.hidden = false;
  var viec = live.borrow || live.return;       // nút chỉ hiện cho đúng người đang mở hộp
  document.getElementById("close-box-btn").hidden = !(nhanKetNoi && viec && viec.user_id === me.user_id);
}

function veTomTat() {
  var dungCu = 0, pin = 0, quaHan = 0;
  for (var i = 0; i < giaoDich.length; i++) {
    var g = giaoDich[i], n = conGiu(g);
    if (n <= 0) { continue; }
    if (g.tool_name === "Pin AA") { pin += n; } else { dungCu += n; }
    if (g.status === "borrowed" && giayDen(g.due_at) < 0) { quaHan++; }
  }
  var text = dungCu + " DỤNG CỤ" + (pin > 0 ? " + " + pin + " PIN" : "");
  var el = document.getElementById("sv-borrow-summary");
  el.innerHTML = quaHan > 0 ? esc(text) + " · <span class=\"is-warn\">▲ " + quaHan + " QUÁ HẠN</span>" : esc(text);
}

function veDangMuon() {
  var box = document.getElementById("borrowing-list");
  var html = "";
  for (var i = 0; i < giaoDich.length; i++) {
    var g = giaoDich[i];
    if (conGiu(g) <= 0) { continue; }
    if (g.status === "returned") {                       // nợ pin: không có hạn trả, chỉ nhắc
      html += "<div class=\"borrow-block is-overdue\"><div class=\"borrow-top\"><div>" +
        "<div class=\"borrow-code mono\">#" + g.id + "</div><div class=\"borrow-name\">" + esc(g.tool_name) + " × " + g.debt_qty + "</div>" +
        "<div class=\"borrow-sub mono\">Trả thiếu, chưa đủ " + g.qty + " cell</div></div>" +
        "<div><span class=\"borrow-status-label mono is-warn\">▲ ĐANG NỢ</span></div></div>" +
        "<div class=\"progress-foot mono\"><span>Mang pin còn thiếu đến quầy hoặc gặp quản lý.</span></div></div>";
      continue;
    }
    var conLai = giayDen(g.due_at);
    var quaHan = conLai < 0;
    var tong = (new Date(g.due_at) - new Date(g.borrowed_at)) / 1000 || 1;
    var phanTram = quaHan ? 100 : Math.min(100, Math.max(4, Math.round((tong - conLai) / tong * 100)));
    html +=
      "<div class=\"borrow-block" + (quaHan ? " is-overdue" : "") + "\">" +
      "  <div class=\"borrow-top\"><div>" +
      "    <div class=\"borrow-code mono\">#" + g.id + "</div>" +
      "    <div class=\"borrow-name\">" + esc(g.tool_name) + (g.qty > 1 || laPinGiaoDich(g) ? " × " + conGiu(g) : "") + "</div>" +
      "    <div class=\"borrow-sub mono\">Mượn " + gioPhut(g.borrowed_at) + " → Hạn " + gioPhut(g.due_at) + "</div>" +
      "  </div><div>" + (quaHan ? "<span class=\"borrow-status-label mono is-warn\">▲ QUÁ HẠN TRẢ</span>"
                                : "<span class=\"borrow-status-label mono\">● CÒN HẠN</span>") + "</div></div>" +
      "  <div class=\"borrow-clock mono\">" + (quaHan ? "+" : "") + dinhDangGiay(conLai) + "</div>" +
      "  <div class=\"progress-track\"><div class=\"progress-fill" + (quaHan ? " is-overdue" : "") +
      "\" style=\"width:" + phanTram + "%\"></div></div>" +
      "  <div class=\"progress-foot mono\"><span>" + (quaHan ? "Thời gian trễ hạn" : "Thời gian còn lại") +
      "</span><span>" + phanTram + "%</span></div>" +
      "</div>";
  }
  datHtml(box, html || "<div class=\"panel\" style=\"padding:14px 16px;\"><span class=\"is-muted\">Hiện không mượn gì.</span></div>");
}

function laPinGiaoDich(g) { return g.tool_name === "Pin AA"; }

function veDungCu() {
  var box = document.getElementById("student-tools");
  var chonDuoc = phienCuaToi() && !live.borrow;
  var html = "";
  for (var i = 0; i < tools.length; i++) {
    var t = tools[i];
    if (laPinTool(t)) { continue; }
    var trangThai;
    if (t.faulty) {
      trangThai = "<span class=\"mono is-warn\">▲ CHỜ KIỂM TRA</span>";
    } else if (t.qty_available < 1) {
      trangThai = "<span class=\"mono is-muted\">○ ĐANG MƯỢN</span>";
    } else {
      trangThai = "<span class=\"mono\">● SẴN CÓ</span>";
      if (chonDuoc) {
        trangThai += " <button type=\"button\" class=\"btn-action\" data-borrow=\"" + t.id + "\">MƯỢN</button>";
      }
    }
    html +=
      "<div class=\"tool-row\">" +
      "  <span class=\"mono\">#" + t.id + "</span><span>" + esc(t.name) + "</span>" +
      "  <span class=\"tool-row-slot mono\">" + t.qty_available + "/" + t.qty_total + "</span>" +
      "  <span class=\"tool-row-status\">" + trangThai + "</span></div>";
  }
  datHtml(box, html);
  veGio(chonDuoc);
}

// Chọn thời gian mượn: từng giờ một, cao nhất là mức quản lý đặt (chọn sẵn mức đó). Dùng cho cả pin.
function veGio(chonDuoc) {
  var toiDa = live.borrow_minutes || 0;
  var html = "";
  for (var p = 60; p < toiDa; p += 60) {
    html += "<option value=\"" + p + "\">" + p / 60 + " giờ</option>";
  }
  if (toiDa) {
    html += "<option value=\"" + toiDa + "\" selected>" + (toiDa % 60 ? toiDa + " phút" : toiDa / 60 + " giờ") + " (tối đa)</option>";
  }
  datHtml(document.getElementById("borrow-hours"), html);
  document.getElementById("borrow-hours-box").hidden = !(chonDuoc && toiDa > 60);
}

function timPin() {
  for (var i = 0; i < tools.length; i++) {
    if (laPinTool(tools[i])) { return tools[i]; }
  }
  return null;
}

function vePin() {
  var pin = timPin();
  if (!pin) { return; }
  var giu = 0, han = null;
  for (var i = 0; i < giaoDich.length; i++) {
    var g = giaoDich[i];
    if (laPinGiaoDich(g) && conGiu(g) > 0) {
      giu += conGiu(g);
      if (g.status === "borrowed" && (!han || g.due_at < han)) { han = g.due_at; }
    }
  }
  var elStock = document.getElementById("sv-pin-stock");
  elStock.textContent = (pin.qty_available <= 2 ? "▲ " : "") + pin.qty_available + " / " + pin.qty_total + " cell";
  elStock.className = "meta-v mono" + (pin.qty_available <= 2 ? " is-warn" : "");
  document.getElementById("sv-pin-debt").textContent = giu + " / " + HAN_MUC_PIN + " cell";
  var elDue = document.getElementById("sv-pin-due");
  if (!han) {
    elDue.textContent = "Không giữ";
    elDue.className = "meta-v mono";
  } else {
    var conLai = giayDen(han);
    elDue.textContent = gioPhut(han) + " (" + (conLai < 0 ? "trễ +" : "còn ") + dinhDangGiay(conLai) + ")";
    elDue.className = "meta-v mono" + (conLai < 0 ? " is-warn" : "");
  }
  document.getElementById("pin-qty-val").textContent = soLuongPin;
  // như nút mượn dụng cụ: chỉ hiện sau khi quẹt thẻ (ô báo lỗi cạnh đó vẫn giữ)
  var chonDuoc = phienCuaToi() && !live.borrow;
  var nut = document.getElementById("borrow-pin-btn");
  nut.hidden = document.querySelector(".battery-qty-group").hidden = !chonDuoc;
  nut.disabled = pin.qty_available < 1;
}

function veLichSu() {
  var html = "";
  for (var i = 0; i < Math.min(10, giaoDich.length); i++) {
    var g = giaoDich[i];
    var quaHan = g.status === "borrowed" && conGiu(g) > 0 && giayDen(g.due_at) < 0;
    var no = g.status === "returned" && g.debt_qty > 0;
    var loi = g.status === "anomaly" || quaHan || no;
    var kq = quaHan ? "QUÁ HẠN" : no ? "ĐÃ TRẢ, CÒN NỢ " + g.debt_qty : tenKetQua(g.status);
    html +=
      "<div class=\"history-row\"><div class=\"history-line1\">" +
      "<span><span class=\"mono\">#" + g.id + "</span> · " + esc(g.tool_name) + (g.qty > 1 ? " × " + g.qty : "") + "</span>" +
      "<span class=\"mono" + (loi ? " is-warn" : "") + "\">" + (loi ? "▲ " : "") + kq + "</span></div>" +
      "<div class=\"history-line2 mono\">" + gioPhut(g.borrowed_at) + " → " + gioPhut(g.returned_at) + "</div></div>";
  }
  datHtml(document.getElementById("student-history-list"),
    html || "<div class=\"history-row\"><span class=\"is-muted\">Chưa có lượt nào.</span></div>");
}

function veTatCa() {
  veDinhDanh();
  veThongBao();
  veTomTat();
  veDangMuon();
  veDungCu();
  vePin();
  veLichSu();
}

function veMenuBaoHong() {
  var opts = "";
  for (var i = 0; i < tools.length; i++) {
    if (!laPinTool(tools[i])) { opts += "<option value=\"" + tools[i].id + "\">#" + tools[i].id + " — " + esc(tools[i].name) + "</option>"; }
  }
  var sel = document.getElementById("report-tool-select");
  var dangChon = sel.value;
  sel.innerHTML = opts;
  if (dangChon) { sel.value = dangChon; }
}

// ---------- tải dữ liệu ----------
function taiDuLieu() {
  return Promise.all([goiApi("GET", "/api/tools"), goiApi("GET", "/api/transactions?limit=50"),
                      goiApi("GET", "/api/me")]).then(function (kq) {
    tools = kq[0];
    giaoDich = kq[1];
    me = kq[2];
    veMenuBaoHong();
    veTatCa();
  });
}

function khiCoTrangThai(state) {
  live = state;
  // chỉ tải lại danh sách khi phiên, hộp hoặc kết quả đổi (cân nhảy số liên tục thì không cần)
  var dauVan = JSON.stringify([state.session, state.borrow, state.last_result, state.enroll]);
  if (dauVan !== dauVanCu) {
    dauVanCu = dauVan;
    taiDuLieu();
  } else {
    veTatCa();
  }
}

// ---------- thao tác ----------
function muonDungCu(toolId, qty, nhanPhanHoi) {
  var phut = Number(document.getElementById("borrow-hours").value) || null;
  goiApi("POST", "/api/borrow", { tool_id: toolId, qty: qty, minutes: phut }).then(function () {
    nhanPhanHoi.className = "report-feedback mono";
    nhanPhanHoi.textContent = "Hộp đang mở, hãy lấy đồ trong 30 giây.";
  }).catch(function (loi) {
    nhanPhanHoi.className = "report-feedback mono is-warn";
    nhanPhanHoi.textContent = "▲ " + (LOI_MUON[loi.error] || loi.message);
  });
}

document.getElementById("logout-btn").addEventListener("click", dangXuat);

document.getElementById("close-box-btn").addEventListener("click", function () {
  var nhan = document.getElementById("sv-pin-feedback");
  goiApi("POST", "/api/box/close").then(function (kq) {
    nhan.className = "report-feedback mono";
    nhan.textContent = "Đã đóng tủ: " + tenKetQua(kq.status).toLowerCase() + ".";
  }).catch(function (loi) {
    nhan.className = "report-feedback mono is-warn";
    nhan.textContent = "▲ " + loi.message;
  });
});

document.getElementById("student-tools").addEventListener("click", function (e) {
  var id = e.target.getAttribute("data-borrow");
  if (id) { muonDungCu(Number(id), 1, document.getElementById("sv-pin-feedback")); }
});

document.getElementById("pin-qty-minus").addEventListener("click", function () {
  if (soLuongPin > 1) { soLuongPin--; vePin(); }
});
document.getElementById("pin-qty-plus").addEventListener("click", function () {
  if (soLuongPin < HAN_MUC_PIN) { soLuongPin++; vePin(); }
});
document.getElementById("borrow-pin-btn").addEventListener("click", function () {
  muonDungCu(timPin().id, soLuongPin, document.getElementById("sv-pin-feedback"));
});

document.getElementById("report-broken-form").addEventListener("submit", function (e) {
  e.preventDefault();
  var nhan = document.getElementById("report-feedback");
  var id = document.getElementById("report-tool-select").value;
  goiApi("POST", "/api/tools/" + id + "/fault").then(function () {
    nhan.textContent = "Đã gửi báo hỏng, quản lý sẽ kiểm tra.";
    taiDuLieu();
  }).catch(function (loi) {
    nhan.textContent = "▲ " + loi.message;
  });
});

[["toggle-report-btn", "report-broken-box", "return-guide-box"], ["toggle-guide-btn", "return-guide-box", "report-broken-box"]]
  .forEach(function (b) {
    document.getElementById(b[0]).addEventListener("click", function () {
      var box = document.getElementById(b[1]);
      box.hidden = !box.hidden;
      document.getElementById(b[2]).hidden = true;
    });
  });
document.getElementById("close-report-btn").addEventListener("click", function () { document.getElementById("report-broken-box").hidden = true; });
document.getElementById("close-guide-btn").addEventListener("click", function () { document.getElementById("return-guide-box").hidden = true; });

// ---------- khởi động ----------
canDangNhap("student").then(function (nguoi) {
  me = nguoi;
  taiDuLieu();
  noiTrangThai(khiCoTrangThai, function (noi) {
    nhanKetNoi = noi;
    veTatCa();
  });
  setInterval(veTatCa, 1000);            // đếm ngược hạn trả và thời gian phiên
  setInterval(taiDuLieu, 30000);         // phòng khi lỡ bản tin
});
