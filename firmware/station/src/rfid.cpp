// RC522 qua SPI. Cùng một UID quẹt lại trong 2 s thì bỏ qua.
#include <SPI.h>
#include <MFRC522.h>
#include "modules.h"
#include "pins.h"

#define REPEAT_MS 2000

static MFRC522 reader(RC522_SS, RC522_RST);
static String lastUid = "";
static unsigned long lastTime = 0;

void rfidInit() {
  SPI.begin(RC522_SCK, RC522_MISO, RC522_MOSI, RC522_SS);
  reader.PCD_Init();
  byte v = reader.PCD_ReadRegister(MFRC522::VersionReg);
  Serial.printf("RC522 version = 0x%02X\n", v);
  if (v == 0x00 || v == 0xFF) Serial.println("CANH BAO: khong noi chuyen duoc voi RC522");
}

bool rfidRead(String &uid) {
  if (!reader.PICC_IsNewCardPresent() || !reader.PICC_ReadCardSerial()) return false;

  uid = "";
  for (byte i = 0; i < reader.uid.size; i++) {
    if (reader.uid.uidByte[i] < 0x10) uid += "0";
    uid += String(reader.uid.uidByte[i], HEX);
  }
  uid.toUpperCase();
  reader.PICC_HaltA();

  if (uid == lastUid && millis() - lastTime < REPEAT_MS) return false;   // chống lặp
  lastUid = uid;
  lastTime = millis();
  return true;
}
