// Firmware bản 3 (T29): bản 2 (cân) + Wi-Fi + MQTT. Vẫn điều khiển thử được bằng lệnh Serial.
// Gõ "help" trong Serial Monitor để xem lệnh.
#include <Wire.h>
#include "modules.h"
#include "pins.h"

#define ENV_PRINT_MS 10000
#define CPU_SAVE_MHZ 80     // thấp nhất mà Wi-Fi còn chạy; 240 MHz là thừa cho việc đọc cảm biến

// Tiết kiệm điện, đỡ nóng khi chạy lâu: hạ xung và cho CPU nghỉ giữa các vòng lặp.
// "eco off" trả về như cũ để đo so sánh.
static bool eco = true;
String powerCommand(const String &args) {
  if (args == "eco on" || args == "eco off") {
    eco = args == "eco on";
    setCpuFrequencyMhz(eco ? CPU_SAVE_MHZ : 240);
  }
  return String("chip=") + String(temperatureRead(), 1) + " C, cpu " + getCpuFrequencyMhz() + " MHz, eco " +
         (eco ? "on" : "off") + ", chay " + millis() / 60000 + " phut";
}

unsigned long lastEnvPrint = 0;

void printHelp() {
  Serial.println("Lenh: help | status | net | unlock | lock | lamp on|off | beep [n] | lcd dong1|dong2");
  Serial.println("Can:  weights | watch on|off | cal show | cal zero tray|box | cal span tray|box <gam> | cal clear tray|box");
}

void printStatus() {
  Serial.printf("Hop: %s, den khay: %s\n", boxIsUnlocked() ? "MO" : "KHOA", lampIsOn() ? "SANG" : "TAT");
  if (envValid()) Serial.printf("DHT11: %.1f C, %.0f %%\n", envTemp(), envHum());
  else Serial.println("DHT11: chua co so doc hop le");
}

void handleCommand(String line) {
  line.trim();
  if (line.length() == 0) return;

  if (line == "help") printHelp();
  else if (line == "status") printStatus();
  else if (line == "net") Serial.println(netStatus());
  else if (line == "temp" || line.startsWith("eco ")) Serial.println(powerCommand(line));
  else if (line == "unlock") { unlockBox(); displayShow("Hop dang MO", "Tu khoa sau 30s", 3000); Serial.println("OK mo hop"); }
  else if (line == "lock") { lockBox(); Serial.println("OK khoa hop"); }
  else if (line == "lamp on") { lampSet(true); Serial.println("OK den sang"); }
  else if (line == "lamp off") { lampSet(false); Serial.println("OK den tat"); }
  else if (line == "beep") beep(1);
  else if (line.startsWith("beep ")) beep(line.substring(5).toInt());
  else if (line == "weights" || line.startsWith("watch ") || line.startsWith("cal ")) Serial.println(scalesCommand(line));
  else if (line.startsWith("lcd ")) {
    String text = line.substring(4);
    int bar = text.indexOf('|');
    String l1 = bar < 0 ? text : text.substring(0, bar);
    String l2 = bar < 0 ? "" : text.substring(bar + 1);
    displayShow(l1, l2, 5000);
    Serial.println("OK lcd");
  }
  else Serial.println("Lenh khong hop le, go help");
}

void onTrayEvent(float m, bool stable) {
  Serial.printf("TRAY m=%.1f stable=%d\n", m, stable);
  netPublishTray(m, stable);
}

void onBoxEvent(float g) {
  Serial.printf("BOX g=%.1f stable=1 lock=%s\n", g, boxIsUnlocked() ? "open" : "locked");
  netPublishBox(g);
}

void setup() {
  outputsInitSafe();             // việc đầu tiên: servo về vị trí khóa, LED đỏ sáng
  setCpuFrequencyMhz(CPU_SAVE_MHZ);
  Serial.begin(115200);
  otaInit();
  Serial.setTimeout(50);
  Serial.println("\n=== Tram dung cu: firmware ban 1 ===");

  Wire.begin(I2C_SDA, I2C_SCL);
  displayInit();
  scalesInit();
  netInit();                     // Wi-Fi bắt đầu nối ở nền, không chặn
  rfidInit();
  buttonInit();
  envInit();
  beep(1);
  printHelp();
}

void loop() {
  outputsLoop();
  displayLoop();
  envLoop();
  scalesLoop();
  netLoop();
  otaLoop();

  if (envNew()) netPublishEnv(envTemp(), envHum());

  String uid;
  if (rfidRead(uid)) {
    Serial.println("CARD " + uid);
    netPublishCard(uid.c_str());
    displayShow("The: " + uid, "", 3000);
    beep(1);
  }

  if (buttonPressed()) {
    Serial.println("BUTTON fault");
    netPublishButton();
    displayShow("Da ghi bao hong", "", 3000);
    beep(2);
  }

  if (millis() - lastEnvPrint >= ENV_PRINT_MS) {
    lastEnvPrint = millis();
    if (envValid()) Serial.printf("ENV t=%.1f rh=%.0f\n", envTemp(), envHum());
    else Serial.println("ENV loi doc DHT11");
  }

  if (Serial.available()) handleCommand(Serial.readStringUntil('\n'));
  if (eco) delay(1);             // nhường CPU cho tác vụ rỗi (lệnh chờ ngắt); HX711 chỉ 10 mẫu/s nên không mất mẫu
}
