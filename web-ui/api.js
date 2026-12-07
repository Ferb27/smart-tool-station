// Phần dùng chung của các trang: gọi API backend, kiểm tra đăng nhập, nhận trạng thái qua WebSocket.
// Backend: pi/backend (FastAPI). Cookie phiên do backend đặt, JavaScript không đọc được.

// Chống chèn HTML: mọi chuỗi do người dùng nhập (họ tên...) phải qua hàm này trước khi đưa vào innerHTML
function esc(text) {
  return String(text === null || text === undefined ? "" : text).replace(/[&<>"']/g, function (c) {
    return { "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&#39;" }[c];
  });
}

function pad2(n) {
  return n < 10 ? "0" + n : "" + n;
}

// "2026-12-05T14:30:00" -> "14:30" (hoặc "14:30:05" nếu coGiay)
function gioPhut(iso, coGiay) {
  if (!iso) { return "—"; }
  return coGiay ? iso.substring(11, 19) : iso.substring(11, 16);
}

// Số giây giữa bây giờ và một mốc giờ ISO (giờ địa phương, backend ghi giờ của Pi cùng múi giờ trình duyệt)
function giayDen(iso) {
  return Math.round((new Date(iso).getTime() - Date.now()) / 1000);
}

function dinhDangGiay(tong) {
  var s = Math.abs(tong);
  return pad2(Math.floor(s / 3600)) + ":" + pad2(Math.floor((s % 3600) / 60)) + ":" + pad2(s % 60);
}

// Gọi API. Thành công trả dữ liệu JSON; lỗi thì ném {status, error, message}.
// Gặp 401 (hết phiên) thì quay về trang đăng nhập.
function goiApi(method, url, body) {
  var opt = { method: method, headers: {} };
  if (body !== undefined) {
    opt.headers["Content-Type"] = "application/json";
    opt.body = JSON.stringify(body);
  }
  return fetch(url, opt).then(function (res) {
    return res.json().catch(function () { return {}; }).then(function (data) {
      if (res.ok) { return data; }
      var d = data.detail || {};
      if (res.status === 401 && !location.pathname.endsWith("login.html")) {
        location.href = "login.html";
      }
      throw { status: res.status, error: d.error || "loi", message: d.message || ("Loi " + res.status) };
    });
  });
}

// Trang sinh viên / quản lý gọi hàm này trước: chưa đăng nhập hoặc sai vai trò thì chuyển trang.
function canDangNhap(vaiTro) {
  return goiApi("GET", "/api/me").then(function (me) {
    if (me.role !== vaiTro) {
      location.href = me.role === "manager" ? "manager.html" : "student.html";
      return new Promise(function () {});    // đứng yên đến khi trang chuyển
    }
    return me;
  });
}

function dangXuat() {
  goiApi("POST", "/api/logout").then(function () { location.href = "login.html"; });
}

// WebSocket /ws: backend gửi toàn bộ trạng thái mỗi khi có thay đổi. Mất kết nối thì nối lại sau 3 giây.
function noiTrangThai(khiCoTrangThai, khiDoiKetNoi) {
  var ws = null;
  function mo() {
    var giaoThuc = location.protocol === "https:" ? "wss://" : "ws://";
    ws = new WebSocket(giaoThuc + location.host + "/ws");
    ws.onopen = function () { khiDoiKetNoi(true); };
    ws.onmessage = function (e) { khiCoTrangThai(JSON.parse(e.data)); };
    ws.onclose = function () {
      khiDoiKetNoi(false);
      setTimeout(mo, 3000);
    };
  }
  mo();
}
