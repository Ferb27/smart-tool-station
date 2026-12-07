// Trang đăng nhập: sinh viên (MSSV + PIN) hoặc quản lý (mật khẩu).
var tabs = document.querySelectorAll(".login-mode-btn");
var formSv = document.getElementById("login-form-student");
var formQl = document.getElementById("login-form-manager");

function chonVaiTro(vaiTro) {
  for (var i = 0; i < tabs.length; i++) {
    tabs[i].classList.toggle("active", tabs[i].getAttribute("data-role") === vaiTro);
  }
  formSv.hidden = vaiTro !== "student";
  formQl.hidden = vaiTro !== "manager";
}

for (var i = 0; i < tabs.length; i++) {
  tabs[i].addEventListener("click", function () {
    chonVaiTro(this.getAttribute("data-role"));
  });
}
chonVaiTro(location.search.indexOf("role=manager") !== -1 ? "manager" : "student");

function guiDangNhap(url, body, nhanId, trangDich) {
  var nhan = document.getElementById(nhanId);
  nhan.className = "report-feedback mono";
  nhan.textContent = "Đang đăng nhập...";
  goiApi("POST", url, body).then(function () {
    location.href = trangDich;
  }).catch(function (loi) {
    nhan.className = "report-feedback mono is-warn";
    nhan.textContent = "▲ " + (loi.status === 429 ? "Sai nhiều lần, thử lại sau 1 phút." :
      loi.status === 401 ? "Sai tài khoản hoặc mật khẩu." :
      loi.status === 503 ? "Chưa cài mật khẩu quản lý trên Pi." : "Không kết nối được trạm.");
  });
}

formSv.addEventListener("submit", function (e) {
  e.preventDefault();
  guiDangNhap("/api/login/student", {
    mssv: document.getElementById("login-mssv").value.trim(),
    pin: document.getElementById("login-pin").value
  }, "login-student-feedback", "student.html");
});

formQl.addEventListener("submit", function (e) {
  e.preventDefault();
  guiDangNhap("/api/login/manager", {
    password: document.getElementById("login-manager-pass").value
  }, "login-manager-feedback", "manager.html");
});
