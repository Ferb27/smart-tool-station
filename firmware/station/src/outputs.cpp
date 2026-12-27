// Đầu ra: servo SG90 khóa hộp, LED đỏ/xanh, còi, đèn khay.
#include <ESP32Servo.h>
#include "modules.h"
#include "pins.h"

#define LOCK_ANGLE 0              // TẠM: chỉnh theo hộp thật (xem sketch servo trong test_modules)
#define OPEN_ANGLE 90
#define UNLOCK_TIMEOUT_MS 30000   // mở quá 30 s thì tự khóa lại
#define SERVO_MOVE_MS 700         // chờ servo quay xong rồi tắt PWM

static Servo servo;
static bool servoAttached = false;
static unsigned long servoDetachAt = 0;

static bool unlocked = false;
static unsigned long unlockedAt = 0;

static bool lamp = false;

static int beepLeft = 0;          // số tiếng bíp còn lại
static bool beepOn = false;
static unsigned long beepChangeAt = 0;

static void moveServo(int angle) {
  if (!servoAttached) {
    servo.attach(SERVO_PIN, 500, 2400);
    servoAttached = true;
  }
  servo.write(angle);
  servoDetachAt = millis() + SERVO_MOVE_MS;
}

void outputsInitSafe() {
  // LED trước, để ngay lập tức báo "đang khóa"
  pinMode(LED_RED, OUTPUT);
  pinMode(LED_GREEN, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(LAMP_PIN, OUTPUT);
  digitalWrite(BUZZER_PIN, LOW);
  digitalWrite(LAMP_PIN, LOW);
  lockBox();
  delay(SERVO_MOVE_MS);           // lúc khởi động cho servo quay xong rồi mới đi tiếp
  outputsLoop();                  // tắt PWM servo
}

void lockBox() {
  unlocked = false;
  moveServo(LOCK_ANGLE);
  digitalWrite(LED_RED, HIGH);
  digitalWrite(LED_GREEN, LOW);
  scalesBoxResend();             // báo lại số cân hộp sau khi khóa
}

void unlockBox() {
  unlocked = true;
  unlockedAt = millis();
  moveServo(OPEN_ANGLE);
  digitalWrite(LED_RED, LOW);
  digitalWrite(LED_GREEN, HIGH);
  scalesBoxResend();
}

bool boxIsUnlocked() { return unlocked; }

// chỉ để tìm góc LOCK_ANGLE/OPEN_ANGLE lúc lắp hộp, không đổi trạng thái khóa
void servoTest(int angle) { moveServo(constrain(angle, 0, 180)); }

void lampSet(bool on) {
  lamp = on;
  digitalWrite(LAMP_PIN, on ? HIGH : LOW);
}

bool lampIsOn() { return lamp; }

void beep(int times) {
  beepLeft = constrain(times, 0, 5);
  beepOn = false;
  beepChangeAt = millis();
}

void outputsLoop() {
  unsigned long now = millis();

  if (unlocked && now - unlockedAt >= UNLOCK_TIMEOUT_MS) {
    Serial.println("Mo qua 30 s, tu khoa lai");
    lockBox();
    onUnlockTimeout();             // báo backend lệnh unlock không hoàn tất
  }

  // Tắt PWM servo sau khi quay xong (đỡ nóng, đỡ rung, đỡ giật nguồn)
  if (servoAttached && now >= servoDetachAt) {
    servo.detach();
    servoAttached = false;
  }

  // Còi: mỗi tiếng kêu 100 ms, nghỉ 100 ms
  if (now >= beepChangeAt) {
    if (beepOn) {
      digitalWrite(BUZZER_PIN, LOW);
      beepOn = false;
      beepChangeAt = now + 100;
    } else if (beepLeft > 0) {
      digitalWrite(BUZZER_PIN, HIGH);
      beepOn = true;
      beepLeft--;
      beepChangeAt = now + 100;
    }
  }
}
