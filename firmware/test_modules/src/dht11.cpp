// Thử DHT11 (module 3 chân). Hai lần đọc cách nhau 2 s.
#include <Arduino.h>
#include <DHT.h>
#include "pins.h"

DHT dht(DHT_PIN, DHT11);

void setup() {
  Serial.begin(115200);
  dht.begin();
  Serial.println("=== DHT11 (GPIO 14) ===");
}

void loop() {
  delay(2000);
  float t = dht.readTemperature();
  float h = dht.readHumidity();
  if (isnan(t) || isnan(h)) {
    Serial.println("Doc loi. Kiem tra day DATA (GPIO14), nguon 3.3V, GND.");
    return;
  }
  Serial.printf("Nhiet do = %.1f C, Do am = %.0f %%\n", t, h);
}
