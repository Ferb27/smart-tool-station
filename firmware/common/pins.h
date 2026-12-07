// Bảng chân ESP32 (README gốc, mục 3.2). Sửa ở đây nếu đổi chân.
#pragma once

// Quầy trả
#define RC522_SCK   18
#define RC522_MISO  19
#define RC522_MOSI  23
#define RC522_SS    5
#define RC522_RST   27
#define I2C_SDA     21
#define I2C_SCL     22
#define HX_TRAY_DOUT 34
#define HX_TRAY_SCK  32
#define BUZZER_PIN  25   // qua S8050, HIGH = kêu
#define LAMP_PIN    26   // qua S8050, HIGH = sáng
#define BUTTON_PIN  4    // nút báo hỏng, nối xuống GND

// Hộp chứa đồ
#define HX_BOX_DOUT 35
#define HX_BOX_SCK  33
#define SERVO_PIN   13
#define LED_RED     16
#define LED_GREEN   17
#define DHT_PIN     14
