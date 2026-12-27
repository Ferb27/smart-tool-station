// Nút báo hỏng (GPIO4, nối xuống GND): chỉ tính khi chân đứng ở mức thấp đủ 50 ms,
// nên dội lúc nhấn/nhả và xung nhiễu ngắn không bị tính.
#include "modules.h"
#include "pins.h"

#define DEBOUNCE_MS 50

void buttonInit() {
  pinMode(BUTTON_PIN, INPUT_PULLUP);
}

bool buttonPressed() {
  static bool raw = HIGH, state = HIGH;
  static unsigned long since = 0;
  bool level = digitalRead(BUTTON_PIN);
  if (level != raw) { raw = level; since = millis(); }
  if (raw == state || millis() - since < DEBOUNCE_MS) return false;
  state = raw;
  return state == LOW;
}
