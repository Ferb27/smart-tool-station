// Nút báo hỏng (GPIO4, nối xuống GND): ngắt + chống dội 50 ms.
#include "modules.h"
#include "pins.h"

#define DEBOUNCE_MS 50

static volatile bool pressed = false;
static volatile unsigned long lastPress = 0;

static void IRAM_ATTR onPress() {
  unsigned long now = millis();
  if (now - lastPress > DEBOUNCE_MS) {
    pressed = true;
    lastPress = now;
  }
}

void buttonInit() {
  pinMode(BUTTON_PIN, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(BUTTON_PIN), onPress, FALLING);
}

bool buttonPressed() {
  if (!pressed) return false;
  pressed = false;
  return true;
}
