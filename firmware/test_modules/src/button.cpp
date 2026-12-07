// Thử nút báo hỏng (GPIO4, nối xuống GND): ngắt + chống dội 50 ms.
#include <Arduino.h>
#include "pins.h"

volatile bool pressed = false;
volatile unsigned long lastPress = 0;
int count = 0;

// Hàm ngắt chạy khi chân xuống mức thấp (nhấn nút)
void IRAM_ATTR onPress() {
  unsigned long now = millis();
  if (now - lastPress > 50) {   // bỏ qua xung dội trong 50 ms
    pressed = true;
    lastPress = now;
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(BUTTON_PIN, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(BUTTON_PIN), onPress, FALLING);
  Serial.println("Nhan nut bao hong...");
}

void loop() {
  if (pressed) {
    pressed = false;
    count++;
    Serial.printf("Nut duoc nhan, lan thu %d\n", count);
  }
}
