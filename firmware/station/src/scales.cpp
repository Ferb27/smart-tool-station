// Hai cân HX711: khay (DOUT 34, SCK 32) và hộp (DOUT 35, SCK 33).
// Logic lọc, ổn định, báo nằm trong common/scale_logic.h (có test trên máy tính).
#include <HX711.h>
#include <Preferences.h>
#include "modules.h"
#include "pins.h"
#include "scale_logic.h"

static HX711 hxTray, hxBox;
static Scale tray, box;
static bool haveZeroTray = false, haveZeroBox = false;   // đã đặt điểm 0 lần nào chưa
static TrayReporter trayRep;
static BoxReporter boxRep;
static Preferences prefs;
static bool watching = false;
static unsigned long lastWatch = 0;

static void loadCal(const char *name, Scale &s, bool &haveZero) {
  String kz = String(name) + "_z", kk = String(name) + "_k";
  prefs.begin("scale", true);
  haveZero = prefs.isKey(kz.c_str());
  s.zeroRaw = s.calZeroRaw = prefs.getLong(kz.c_str(), 0);
  s.rawPerGram = prefs.getFloat(kk.c_str(), 0);
  prefs.end();
}

static void saveCal(const char *name, const Scale &s) {
  prefs.begin("scale", false);
  prefs.putLong((String(name) + "_z").c_str(), s.zeroRaw);
  prefs.putFloat((String(name) + "_k").c_str(), s.rawPerGram);
  prefs.end();
}

static void clearCal(const char *name) {
  prefs.begin("scale", false);
  prefs.remove((String(name) + "_z").c_str());
  prefs.remove((String(name) + "_k").c_str());
  prefs.end();
}

// Trung bình n mẫu thô để lấy điểm hiệu chuẩn. Trả false nếu HX711 không trả lời.
static bool averageRaw(HX711 &hx, int n, long &out) {
  long long sum = 0;
  for (int i = 0; i < n; i++) {
    unsigned long start = millis();
    while (!hx.is_ready()) {
      if (millis() - start > 1000) return false;
      delay(2);
    }
    sum += hx.read();
  }
  out = (long)(sum / n);
  return true;
}

void scalesInit() {
  hxTray.begin(HX_TRAY_DOUT, HX_TRAY_SCK);
  hxBox.begin(HX_BOX_DOUT, HX_BOX_SCK);
  loadCal("tray", tray, haveZeroTray);
  loadCal("box", box, haveZeroBox);
  tray.bootZeroG = BOOT_ZERO_G;   // khay phải trống lúc bật nguồn; hộp chỉ so độ thay đổi nên không cần
  tray.autoHeal = true;
  Serial.printf("Can khay: %s, can hop: %s\n",
                tray.calibrated() ? "da hieu chuan" : "CHUA hieu chuan",
                box.calibrated() ? "da hieu chuan" : "CHUA hieu chuan");
}

bool scalesBoxCalibrated() { return box.calibrated(); }

void scalesBoxResend() { boxRep.sendAgain(); }

void scalesLoop() {
  if (hxTray.is_ready()) tray.addSample(hxTray.read());
  if (hxBox.is_ready()) box.addSample(hxBox.read());

  if (tray.ready() && trayRep.update(tray.grams(), tray.stable(), millis()))
    onTrayEvent(trayRep.m, trayRep.stable);
  if (box.ready() && boxRep.update(box.grams(), box.stable()))
    onBoxEvent(boxRep.g);

  if (watching && millis() - lastWatch >= 500) {
    lastWatch = millis();
    Serial.printf("WATCH khay=%.1f g (%s, raw %ld)  hop=%.1f g (%s, raw %ld)\n",
                  tray.grams(), tray.stable() ? "on dinh" : "dang doi", tray.filteredRaw(),
                  box.grams(), box.stable() ? "on dinh" : "dang doi", box.filteredRaw());
  }
}

String scalesCommand(const String &args) {
  // dạng lệnh: "weights" | "watch on" | "cal show" | "cal zero tray" | "cal span tray 100"
  char w1[8] = "", w2[8] = "", w3[8] = "";
  float grams = 0;
  int n = sscanf(args.c_str(), "%7s %7s %7s %f", w1, w2, w3, &grams);
  String cmd = w1, sub = w2;

  if (cmd == "weights")
    return String("khay=") + tray.grams() + " g raw " + tray.filteredRaw() + (tray.stable() ? " on dinh" : " dang doi") +
           " | hop=" + box.grams() + " g raw " + box.filteredRaw() + (box.stable() ? " on dinh" : " dang doi");
  if (cmd == "watch") {
    watching = sub == "on";
    return watching ? "OK watch bat" : "OK watch tat";
  }
  if (cmd == "cal" && sub == "show") {
    return String("khay: zero=") + tray.zeroRaw + " raw/g=" + tray.rawPerGram +
           " | hop: zero=" + box.zeroRaw + " raw/g=" + box.rawPerGram;
  }
  if (cmd != "cal" || n < 3) return "Dung: cal zero|span|clear tray|box [gam]";

  const char *target = w3;
  bool isTray = String(target) == "tray";
  if (!isTray && String(target) != "box") return "Phai la tray hoac box";
  HX711 &hx = isTray ? hxTray : hxBox;
  Scale &s = isTray ? tray : box;
  bool &haveZero = isTray ? haveZeroTray : haveZeroBox;
  const char *name = isTray ? "tray" : "box";

  if (sub == "clear") {
    clearCal(name);
    s.zeroRaw = 0; s.rawPerGram = 0; s.reset(); haveZero = false;
    return String("OK da xoa hieu chuan ") + name;
  }

  long avg;
  if (!averageRaw(hx, 20, avg)) return "Loi: HX711 khong tra loi";

  if (sub == "zero") {
    s.zeroRaw = s.calZeroRaw = avg; s.reset(); haveZero = true;
    saveCal(name, s);
    return String("OK diem 0 ") + name + " = " + avg;
  }
  if (sub == "span") {
    if (!haveZero) return "Phai chay cal zero truoc (luc can trong)";
    if (n < 4) return "Dung: cal span tray|box <gam cua vat mau>";
    if (!s.calibrate(s.calZeroRaw, avg, grams)) return "Loi: vat mau 0 g hoac tin hieu qua nho, kiem tra day load cell";
    saveCal(name, s);
    return String("OK ") + name + " raw/g = " + s.rawPerGram;
  }
  return "Dung: cal zero|span|clear tray|box [gam]";
}
