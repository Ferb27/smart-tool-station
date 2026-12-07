// Thử đèn khay (6 LED trắng, GPIO26 qua S8050): sáng 2 s, tắt 2 s.
// Đèn ăn khoảng 120 mA từ thanh 5V, đo thử điện áp 5V lúc đèn sáng.
#include <Arduino.h>
#include "pins.h"

void setup() {
  Serial.begin(115200);
  pinMode(LAMP_PIN, OUTPUT);
  digitalWrite(LAMP_PIN, LOW);
}

void loop() {
  Serial.println("Den khay SANG");
  digitalWrite(LAMP_PIN, HIGH);
  delay(2000);
  Serial.println("Den khay TAT");
  digitalWrite(LAMP_PIN, LOW);
  delay(2000);
}
