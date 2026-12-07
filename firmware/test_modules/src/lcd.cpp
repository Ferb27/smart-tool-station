// Thử LCD 1602 + PCF8574 qua I2C. Tự thử địa chỉ 0x27 rồi 0x3F.
#include <Arduino.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include "pins.h"

LiquidCrystal_I2C *lcd;

// Trả về true nếu có thiết bị ở địa chỉ addr
bool coThietBi(byte addr) {
  Wire.beginTransmission(addr);
  return Wire.endTransmission() == 0;
}

void setup() {
  Serial.begin(115200);
  Wire.begin(I2C_SDA, I2C_SCL);

  byte addr = 0;
  if (coThietBi(0x27)) addr = 0x27;
  else if (coThietBi(0x3F)) addr = 0x3F;

  if (addr == 0) {
    Serial.println("Khong thay LCD o 0x27 hay 0x3F. Chay env i2c_scan de kiem tra.");
    while (true) delay(1000);
  }
  Serial.printf("LCD o dia chi 0x%02X\n", addr);

  lcd = new LiquidCrystal_I2C(addr, 16, 2);
  lcd->init();
  lcd->backlight();
  lcd->setCursor(0, 0);
  lcd->print("Tram dung cu");
}

void loop() {
  // Dòng 2 hiện số giây, để biết LCD đang cập nhật
  lcd->setCursor(0, 1);
  lcd->print("Chay: ");
  lcd->print(millis() / 1000);
  lcd->print(" s   ");
  delay(500);
}
