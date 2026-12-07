// Dò địa chỉ I2C. Dùng để biết LCD là 0x27 hay 0x3F.
#include <Arduino.h>
#include <Wire.h>
#include "pins.h"

void setup() {
  Serial.begin(115200);
  Wire.begin(I2C_SDA, I2C_SCL);
  Serial.println("=== I2C scan (SDA 21, SCL 22) ===");
}

void loop() {
  int found = 0;
  for (byte addr = 1; addr < 127; addr++) {
    Wire.beginTransmission(addr);
    if (Wire.endTransmission() == 0) {   // 0 nghĩa là có thiết bị trả lời
      Serial.printf("Thay thiet bi o dia chi 0x%02X\n", addr);
      found++;
    }
  }
  if (found == 0) Serial.println("Khong thay gi. Kiem tra day SDA/SCL, nguon 5V cho LCD, mach BSS138.");
  Serial.println("---");
  delay(3000);
}
