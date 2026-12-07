// Thử servo SG90. Gõ vào Serial Monitor (kèm Enter):
//   l = khóa, o = mở, hoặc một số 0..180 để quay tới góc đó (để tìm góc khóa thật)
// Servo chỉ nối tín hiệu vào GPIO13, nguồn 5V riêng, GND chung với ESP32.
#include <Arduino.h>
#include <ESP32Servo.h>
#include "pins.h"

#define LOCK_ANGLE 0     // góc khóa, sửa sau khi thử trên hộp thật
#define OPEN_ANGLE 90    // góc mở

Servo servo;

void quayToi(int angle) {
  angle = constrain(angle, 0, 180);
  servo.attach(SERVO_PIN, 500, 2400);
  servo.write(angle);
  Serial.printf("Quay toi %d do\n", angle);
  delay(700);        // chờ quay xong
  servo.detach();    // tắt PWM sau khi quay, đỡ nóng và đỡ rung
}

void setup() {
  Serial.begin(115200);
  Serial.println("Go l (khoa), o (mo) hoac so 0..180 roi Enter");
}

void loop() {
  if (!Serial.available()) return;
  String s = Serial.readStringUntil('\n');
  s.trim();
  if (s == "l") quayToi(LOCK_ANGLE);
  else if (s == "o") quayToi(OPEN_ANGLE);
  else if (s.length() > 0) quayToi(s.toInt());
}
