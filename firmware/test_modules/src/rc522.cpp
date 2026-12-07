// Thử RC522: in UID và loại thẻ. Cùng UID quẹt lại trong 2 s thì bỏ qua.
#include <Arduino.h>
#include <SPI.h>
#include <MFRC522.h>
#include "pins.h"

MFRC522 rfid(RC522_SS, RC522_RST);

String lastUid = "";
unsigned long lastTime = 0;

void setup() {
  Serial.begin(115200);
  SPI.begin(RC522_SCK, RC522_MISO, RC522_MOSI, RC522_SS);
  rfid.PCD_Init();
  delay(50);

  // Phiên bản chip: 0x91 hoặc 0x92 là bình thường. 0x00 hoặc 0xFF là sai dây.
  byte v = rfid.PCD_ReadRegister(MFRC522::VersionReg);
  Serial.printf("RC522 version = 0x%02X\n", v);
  if (v == 0x00 || v == 0xFF) Serial.println("Khong noi chuyen duoc voi RC522. Kiem tra day SPI, SS, RST, nguon 3.3V.");
  else Serial.println("Quet the vao dau doc...");
}

void loop() {
  if (!rfid.PICC_IsNewCardPresent() || !rfid.PICC_ReadCardSerial()) return;

  // Ghép UID thành chuỗi hex, ví dụ 04A1B2C3
  String uid = "";
  for (byte i = 0; i < rfid.uid.size; i++) {
    if (rfid.uid.uidByte[i] < 0x10) uid += "0";
    uid += String(rfid.uid.uidByte[i], HEX);
  }
  uid.toUpperCase();

  // Chống lặp: cùng UID trong 2 s thì bỏ
  if (uid != lastUid || millis() - lastTime > 2000) {
    Serial.print("UID: ");
    Serial.print(uid);
    Serial.print("  loai the: ");
    Serial.println(rfid.PICC_GetTypeName(rfid.PICC_GetType(rfid.uid.sak)));
    lastUid = uid;
    lastTime = millis();
  }
  rfid.PICC_HaltA();
}
