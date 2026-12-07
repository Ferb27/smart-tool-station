// Đọc giá trị thô của HX711. Chọn cân bằng env: hx711_tray (khay) hoặc hx711_box (hộp).
#include <Arduino.h>
#include <HX711.h>
#include "pins.h"

#if defined(HX_TRAY)
  #define DOUT_PIN HX_TRAY_DOUT
  #define SCK_PIN  HX_TRAY_SCK
  #define TEN_CAN  "KHAY"
#else
  #define DOUT_PIN HX_BOX_DOUT
  #define SCK_PIN  HX_BOX_SCK
  #define TEN_CAN  "HOP"
#endif

HX711 scale;

long first = 0;          // giá trị lúc bật, dùng làm mốc so sánh
bool haveFirst = false;
long last10[10];         // 10 giá trị gần nhất để tính nhiễu
int idx = 0, count = 0;
unsigned long windowStart = 0;
int samplesInWindow = 0;

void setup() {
  Serial.begin(115200);
  scale.begin(DOUT_PIN, SCK_PIN);
  Serial.printf("=== HX711 %s (DOUT %d, SCK %d) ===\n", TEN_CAN, DOUT_PIN, SCK_PIN);
  Serial.println("Cot: raw | lech so voi luc bat | nhieu (max-min cua 10 mau gan nhat)");
  windowStart = millis();
}

void loop() {
  if (!scale.is_ready()) {
    if (millis() - windowStart > 3000) {
      Serial.println("Khong thay HX711 (DOUT khong xuong 0). Kiem tra day, nguon 3.3V.");
      windowStart = millis();
    }
    return;
  }

  long raw = scale.read();
  if (!haveFirst) { first = raw; haveFirst = true; }

  last10[idx] = raw;
  idx = (idx + 1) % 10;
  if (count < 10) count++;
  long mn = last10[0], mx = last10[0];
  for (int i = 1; i < count; i++) {
    if (last10[i] < mn) mn = last10[i];
    if (last10[i] > mx) mx = last10[i];
  }

  Serial.printf("raw=%ld  lech=%ld  nhieu=%ld\n", raw, raw - first, mx - mn);

  // In tốc độ lấy mẫu mỗi 5 s (cần khoảng 10 mẫu/s, nếu ~80 thì chân RATE đang nối lên 3.3V)
  samplesInWindow++;
  if (millis() - windowStart >= 5000) {
    Serial.printf(">> Toc do: %.1f mau/giay\n", samplesInWindow * 1000.0 / (millis() - windowStart));
    samplesInWindow = 0;
    windowStart = millis();
  }
}
