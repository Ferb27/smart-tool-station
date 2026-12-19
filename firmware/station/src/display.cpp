// OLED 1.3 inch 128x64 (SH1106) qua I2C, hiện 2 dòng x 16 ký tự. Tự tìm địa chỉ 0x3C hoặc 0x3D.
#include <Wire.h>
#include <Adafruit_SH110X.h>
#include "modules.h"
#include "pins.h"

// 100 kHz thay vì 400 kHz mặc định: dây Dupont 20-30 cm và điện trở kéo lên yếu của module dễ lỗi ở tốc độ cao
static Adafruit_SH1106G oled(128, 64, &Wire, -1, 100000, 100000);
static bool ready = false;
static unsigned long revertAt = 0;   // 0 = không có màn hình tạm

static bool hasDevice(byte addr) {
  Wire.beginTransmission(addr);
  return Wire.endTransmission() == 0;
}

// Giữ chỉ ASCII, tối đa 16 ký tự như giao thức "lcd" của backend
static String fit(const String &s) {
  String out = "";
  for (unsigned int i = 0; i < s.length() && out.length() < 16; i++) {
    char c = s[i];
    out += (c >= 32 && c < 127) ? c : '?';
  }
  return out;
}

static void show(const String &l1, const String &l2) {
  if (!ready) return;
  oled.clearDisplay();
  oled.setCursor(16, 8);      // 16 ký tự x 6 px = 96 px, canh giữa 128 px
  oled.print(fit(l1));
  oled.setCursor(16, 40);
  oled.print(fit(l2));
  oled.display();
}

bool displayInit() {
  byte addr = hasDevice(0x3C) ? 0x3C : (hasDevice(0x3D) ? 0x3D : 0);
  if (addr == 0 || !oled.begin(addr, true)) {
    Serial.println("CANH BAO: khong thay OLED (0x3C, 0x3D). Van chay tiep khong co man hinh.");
    return false;
  }
  ready = true;
  oled.setTextSize(1, 2);     // chữ 6x16 px: đủ 16 ký tự mà vẫn dễ đọc
  oled.setTextColor(SH110X_WHITE);
  Serial.printf("OLED o dia chi 0x%02X\n", addr);
  show("San sang", "Quet the...");
  return true;
}

void displayShow(const String &line1, const String &line2, unsigned long holdMs) {
  show(line1, line2);
  revertAt = holdMs > 0 ? millis() + holdMs : 0;
}

void displayLoop() {
  if (revertAt != 0 && millis() >= revertAt) {
    revertAt = 0;
    show("San sang", "Quet the...");
  }
}
