// LCD 1602 + PCF8574 qua I2C. Tự tìm địa chỉ 0x27 hoặc 0x3F.
#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include "modules.h"
#include "pins.h"

static LiquidCrystal_I2C *lcd = nullptr;
static unsigned long revertAt = 0;   // 0 = không có màn hình tạm

static bool hasDevice(byte addr) {
  Wire.beginTransmission(addr);
  return Wire.endTransmission() == 0;
}

// LCD chỉ hiện ASCII, mỗi dòng đúng 16 ký tự (thêm khoảng trắng để xóa chữ cũ)
static String fit(const String &s) {
  String out = "";
  for (unsigned int i = 0; i < s.length() && out.length() < 16; i++) {
    char c = s[i];
    out += (c >= 32 && c < 127) ? c : '?';
  }
  while (out.length() < 16) out += ' ';
  return out;
}

static void show(const String &l1, const String &l2) {
  if (!lcd) return;
  lcd->setCursor(0, 0);
  lcd->print(fit(l1));
  lcd->setCursor(0, 1);
  lcd->print(fit(l2));
}

bool displayInit() {
  byte addr = hasDevice(0x27) ? 0x27 : (hasDevice(0x3F) ? 0x3F : 0);
  if (addr == 0) {
    Serial.println("CANH BAO: khong thay LCD (0x27, 0x3F). Van chay tiep khong co LCD.");
    return false;
  }
  lcd = new LiquidCrystal_I2C(addr, 16, 2);
  lcd->init();
  lcd->backlight();
  Serial.printf("LCD o dia chi 0x%02X\n", addr);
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
