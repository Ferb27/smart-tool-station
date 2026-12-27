// Khai báo các module của firmware. Mỗi module nằm trong một file .cpp cùng tên.
#pragma once
#include <Arduino.h>

// outputs.cpp: servo khóa hộp, LED đỏ/xanh, còi, đèn khay
void outputsInitSafe();        // gọi đầu tiên: servo về vị trí khóa, LED đỏ sáng
void outputsLoop();            // gọi mỗi vòng loop: tự khóa lại sau 30 s, còi, tắt PWM servo
void unlockBox();
void servoTest(int angle);      // quay thử servo để tìm góc khóa/mở
void lockBox();
bool boxIsUnlocked();
void lampSet(bool on);
bool lampIsOn();
void beep(int times);          // số tiếng bíp ngắn, không chặn chương trình

// display.cpp: OLED SH1106 qua I2C
bool displayInit();
void displayShow(const String &line1, const String &line2, unsigned long holdMs = 0);  // holdMs > 0: sau đó về màn hình chờ
void displayLoop();

// rfid.cpp: RC522
void rfidInit();
bool rfidRead(String &uid);    // true khi có thẻ mới (cùng UID trong 2 s thì bỏ)

// button.cpp: nút báo hỏng
void buttonInit();
bool buttonPressed();          // true một lần cho mỗi lần nhấn (đã chống dội 50 ms)

// env.cpp: DHT11
void envInit();
void envLoop();                // đọc mỗi 2 s
bool envValid();
float envTemp();
float envHum();
bool envNew();                 // true một lần sau mỗi lần đọc DHT11 thành công

// scales.cpp: hai cân HX711 (khay và hộp), hiệu chuẩn lưu trong NVS
void scalesInit();
void scalesLoop();                     // đọc mẫu, lọc, gọi onTrayEvent/onBoxEvent khi có gì cần báo
String scalesCommand(const String &args);   // lệnh "cal ...", "watch ...", "weights"
bool scalesBoxCalibrated();                 // cân hộp đã hiệu chuẩn chưa
void scalesBoxResend();                // báo lại số cân hộp ở lần ổn định kế tiếp (sau khi khóa/mở)

// do main.cpp định nghĩa: in ra Serial và publish MQTT
void onTrayEvent(float m, bool stable);   // khay: vật đặt lên, đổi khối lượng, hoặc nhấc đi (m = 0)
void onBoxEvent(float g);                 // hộp: số cân ổn định mới

// network.cpp: Wi-Fi + MQTT (T29)
void netInit();
void netLoop();                                // gọi mỗi vòng loop
void netPublishCard(const char *uid);
void netPublishTray(float m, bool stable);
void netPublishButton();
void netPublishBox(float g);                   // tự thêm lock, n, retained
void netPublishEnv(float t, float rh);
String netStatus();
String powerCommand(const String &args);   // "temp" | "eco on|off" (main.cpp)
void onUnlockTimeout();                        // outputs gọi khi hộp tự khóa sau 30 s

// ota.cpp: cập nhật firmware qua Wi-Fi + rollback (T34)
void otaInit();                                // gọi đầu setup: biết bản này vừa cập nhật hay chưa
void otaLoop();                                // bản mới không nối được MQTT sau 2 phút thì rollback
void otaMarkGood();                            // đã nối MQTT: giữ bản mới
void otaHandle(const char *payload);           // nhận lệnh lab/ctrl/ota
void netPublishOta(const char *state, const char *err);   // lab/ctrl/ota/status
