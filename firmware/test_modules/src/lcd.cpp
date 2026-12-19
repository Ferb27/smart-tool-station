// Thử OLED 1.3 inch SH1106 qua I2C (env vẫn tên "lcd"). Tự thử địa chỉ 0x3C rồi 0x3D.
#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_SH110X.h>
#include "pins.h"

Adafruit_SH1106G oled(128, 64, &Wire, -1, 100000, 100000);   // 100 kHz cho dây dài

// Trả về true nếu có thiết bị ở địa chỉ addr
bool coThietBi(byte addr) {
  Wire.beginTransmission(addr);
  return Wire.endTransmission() == 0;
}

void setup() {
  Serial.begin(115200);
  Wire.begin(I2C_SDA, I2C_SCL);

  byte addr = 0;
  if (coThietBi(0x3C)) addr = 0x3C;
  else if (coThietBi(0x3D)) addr = 0x3D;

  if (addr == 0 || !oled.begin(addr, true)) {
    Serial.println("Khong thay OLED o 0x3C hay 0x3D. Chay env i2c_scan de kiem tra.");
    while (true) delay(1000);
  }
  Serial.printf("OLED o dia chi 0x%02X\n", addr);
  oled.setTextSize(1, 2);
  oled.setTextColor(SH110X_WHITE);
}

void loop() {
  // Dòng 2 hiện số giây, để biết màn hình đang cập nhật
  oled.clearDisplay();
  oled.setCursor(16, 8);
  oled.print("Tram dung cu");
  oled.setCursor(16, 40);
  oled.printf("Chay: %lu s", millis() / 1000);
  oled.display();
  delay(500);
}
