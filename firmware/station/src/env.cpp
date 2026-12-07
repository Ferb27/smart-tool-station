// DHT11: đọc mỗi 2 s (DHT11 cần cách nhau ít nhất 1 s).
#include <DHT.h>
#include "modules.h"
#include "pins.h"

#define READ_EVERY_MS 2000

static DHT dht(DHT_PIN, DHT11);
static float temp = 0, hum = 0;
static bool valid = false;
static bool fresh = false;
static unsigned long lastRead = 0;

void envInit() {
  dht.begin();
  lastRead = millis();   // lần đọc đầu sau 2 s
}

void envLoop() {
  if (millis() - lastRead < READ_EVERY_MS) return;
  lastRead = millis();
  float t = dht.readTemperature();
  float h = dht.readHumidity();
  if (isnan(t) || isnan(h)) {
    valid = false;       // đọc lỗi thì giữ cờ lỗi, không dùng số cũ
    return;
  }
  temp = t;
  hum = h;
  valid = true;
  fresh = true;
}

bool envValid() { return valid; }
float envTemp() { return temp; }
float envHum() { return hum; }
bool envNew() {
  bool f = fresh;
  fresh = false;
  return f;
}
