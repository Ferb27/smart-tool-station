// Wi-Fi + MQTT (esp-mqtt, QoS 1) theo docs/mqtt_spec.md.
// Gọi esp-mqtt chạy ở tác vụ riêng, nên lệnh nhận được chỉ xếp vào hàng đợi,
// phần xử lý (LCD, servo...) làm trong netLoop() ở vòng loop chính.
#include <WiFi.h>
#include <ESPmDNS.h>
#include <Preferences.h>
#include <mqtt_client.h>
#include "modules.h"
#include "protocol.h"
#include "secrets.h"
#include "version.h"

#ifndef MQTT_MDNS_HOST
#define MQTT_MDNS_HOST ""    // tên Pi trong secrets.h; rỗng thì chỉ dùng MQTT_URI
#endif

#define TOPIC_STATUS   "lab/ctrl/status"
#define TOPIC_KIOSK_CMD "lab/kioskA/cmd"
#define TOPIC_BOX_CMD   "lab/cabB/cmd"
#define TOPIC_OTA       "lab/ctrl/ota"
#define LCD_HOLD_MS 10000     // chữ backend gửi giữ 10 s rồi về màn hình chờ
#define WIFI_RETRY_MS 10000   // mất Wi-Fi quá lâu thì gọi kết nối lại
#define FIND_PI_MS 15000      // chưa nối được broker ngần này thì tìm lại Pi theo tên

static esp_mqtt_client_handle_t client = nullptr;
static EidGenerator *eid = nullptr;
static CidSeen cidSeen;
static CellCounter cells;
static QueueHandle_t cmdQueue;
static bool mqttStarted = false;
static volatile bool mqttUp = false;
static volatile bool justConnected = false;
static unsigned bootCount = 0;
static char lastUnlockCid[32] = "";      // lệnh unlock đang chờ, để báo ok:false nếu hết 30 s
static char brokerUri[64] = MQTT_URI;

struct Incoming {
  char topic[32];
  char payload[384];
};

static void publish(const char *topic, const char *payload, bool retain = false) {
  // mất Pi thì bỏ, không gửi: publish lúc đang nối lại chặn cả vòng loop tới 10 s (nút trễ, còi kêu mãi)
  if (!client || !mqttUp) return;
  esp_mqtt_client_publish(client, topic, payload, 0, 1, retain);   // QoS 1
}

static void mqttEvent(void *args, esp_event_base_t base, int32_t id, void *data) {
  esp_mqtt_event_handle_t e = (esp_mqtt_event_handle_t)data;
  if (id == MQTT_EVENT_CONNECTED) {
    esp_mqtt_client_subscribe(client, TOPIC_KIOSK_CMD, 1);
    esp_mqtt_client_subscribe(client, TOPIC_BOX_CMD, 1);
    esp_mqtt_client_subscribe(client, TOPIC_OTA, 1);
    mqttUp = true;
    justConnected = true;
  } else if (id == MQTT_EVENT_ERROR && e->error_handle->error_type == MQTT_ERROR_TYPE_CONNECTION_REFUSED) {
    Serial.printf("MQTT bi broker tu choi, ma %d (4, 5 = sai user hoac mat khau)\n", e->error_handle->connect_return_code);
  } else if (id == MQTT_EVENT_DISCONNECTED) {
    mqttUp = false;
  } else if (id == MQTT_EVENT_DATA) {
    // lệnh nhỏ, đến nguyên một mảnh; mảnh lớn hơn bộ đệm thì bỏ
    if (e->current_data_offset != 0 || e->data_len != e->total_data_len) return;
    if (e->topic_len >= (int)sizeof(Incoming::topic) || e->data_len >= (int)sizeof(Incoming::payload)) return;
    Incoming in;
    memcpy(in.topic, e->topic, e->topic_len);
    in.topic[e->topic_len] = 0;
    memcpy(in.payload, e->data, e->data_len);
    in.payload[e->data_len] = 0;
    xQueueSend(cmdQueue, &in, 0);
  }
}

void netInit() {
  Preferences prefs;
  prefs.begin("net", false);
  bootCount = prefs.getUInt("boot", 0) + 1;     // eid không trùng sau khi khởi động lại
  prefs.putUInt("boot", bootCount);
  prefs.end();
  eid = new EidGenerator(bootCount);
  cmdQueue = xQueueCreate(8, sizeof(Incoming));

  WiFi.mode(WIFI_STA);
  WiFi.setHostname("tram-esp32");
  WiFi.setAutoReconnect(true);
  WiFi.setSleep(true);           // modem sleep: sóng nghỉ giữa các nhịp beacon (mặc định của Arduino, ghi rõ)
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);          // không chờ: servo đã khóa từ đầu, cân và thẻ chạy tiếp
  Serial.printf("Wi-Fi: dang ket noi %s, boot #%u\n", WIFI_SSID, bootCount);
}

// Đổi mạng (ví dụ hotspot điện thoại) thì Pi đổi địa chỉ: hỏi <tên>.local. Trả true nếu địa chỉ vừa đổi.
// Chờ tối đa 2 s, chỉ gọi lúc chưa nối được broker.
static bool findBroker() {
  if (!MQTT_MDNS_HOST[0]) return false;
  IPAddress ip = MDNS.queryHost(MQTT_MDNS_HOST, 2000);
  if ((uint32_t)ip == 0) return false;           // không thấy: giữ địa chỉ đang có
  char uri[sizeof brokerUri];
  snprintf(uri, sizeof uri, "mqtt://%s:1883", ip.toString().c_str());
  if (strcmp(uri, brokerUri) == 0) return false;
  strcpy(brokerUri, uri);
  Serial.printf("Tim thay Pi: %s\n", brokerUri);
  return true;
}

static void startMqtt() {
  esp_mqtt_client_config_t cfg = {};
  cfg.uri = brokerUri;
  cfg.client_id = "esp32-tram";
  cfg.username = MQTT_USER;
  cfg.password = MQTT_PASSWORD;
  cfg.keepalive = 30;
  cfg.reconnect_timeout_ms = 3000;
  cfg.lwt_topic = TOPIC_STATUS;                  // Last Will: broker tự phát "offline" khi ESP32 mất kết nối
  cfg.lwt_msg = "offline";
  cfg.lwt_qos = 1;
  cfg.lwt_retain = 1;
  client = esp_mqtt_client_init(&cfg);
  esp_mqtt_client_register_event(client, MQTT_EVENT_ANY, mqttEvent, nullptr);
  esp_mqtt_client_start(client);
  mqttStarted = true;
}

static void sendAck(const char *topic, const char *cid, bool ok) {
  char b[80];
  buildAck(b, sizeof b, cid, ok);
  publish(topic, b);
}

static void doKioskCommand(const Command &c) {
  if (c.hasLcd) displayShow(c.lcd1, c.lcd2, LCD_HOLD_MS);
  if (c.lamp >= 0) lampSet(c.lamp == 1);
  if (c.beep > 0) beep(c.beep);
}

// trả true nếu thực hiện được
static bool doBoxCommand(const Command &c) {
  if (strcmp(c.action, "unlock") == 0) {
    unlockBox();
    strncpy(lastUnlockCid, c.cid, sizeof lastUnlockCid - 1);
    return true;
  }
  if (strcmp(c.action, "lock") == 0) {
    lockBox();
    lastUnlockCid[0] = 0;
    return true;
  }
  return false;
}

static void handleIncoming(const Incoming &in) {
  if (strcmp(in.topic, TOPIC_OTA) == 0) { otaHandle(in.payload); return; }
  bool isBox = strcmp(in.topic, TOPIC_BOX_CMD) == 0;
  const char *ackTopic = isBox ? "lab/cabB/ack" : "lab/kioskA/ack";
  // lệnh dạng chữ (cân như trên Serial, "servo <góc>"), để thử khi không cắm USB; chỉ user backend publish được topic này
  String line = in.payload;
  if (!isBox && (line == "weights" || line == "temp" || line.startsWith("eco ") || line.startsWith("cal ") || line.startsWith("servo "))) {
    String reply;
    if (line.startsWith("servo ")) {
      int angle = constrain(line.substring(6).toInt(), 0, 180);
      servoTest(angle);
      reply = String("servo ") + angle;
    } else if (line == "temp" || line.startsWith("eco ")) {
      reply = powerCommand(line);
    } else {
      reply = scalesCommand(line);
    }
    Serial.println(reply);
    char b[200];
    snprintf(b, sizeof b, "{\"cid\":\"can\",\"ok\":true,\"msg\":\"%s\"}", reply.c_str());
    publish(ackTopic, b);
    return;
  }
  Command c;
  if (!parseCommand(in.payload, strlen(in.payload), c)) {
    Serial.printf("Bo qua lenh hong o %s\n", in.topic);
    return;
  }
  if (cidSeen.seen(c.cid)) {                     // QoS 1 giao lại: chỉ ack lại, không làm lại
    sendAck(ackTopic, c.cid, true);
    return;
  }
  cidSeen.add(c.cid);
  bool ok = true;
  if (isBox) ok = doBoxCommand(c);
  else doKioskCommand(c);
  Serial.printf("LENH %s cid=%s ok=%d\n", in.topic, c.cid, ok);
  sendAck(ackTopic, c.cid, ok);
}

void netLoop() {
  // arduino-esp32 không tự thử lại sau một số lỗi kết nối (đã gặp trên board thật), nên tự gọi lại
  static unsigned long wifiOkAt = 0;
  if (WiFi.status() == WL_CONNECTED) wifiOkAt = millis();
  else if (millis() - wifiOkAt >= WIFI_RETRY_MS) {
    wifiOkAt = millis();
    Serial.println("Wi-Fi: thu ket noi lai");
    WiFi.disconnect();
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  }

  static unsigned long brokerOkAt = 0;
  if (!mqttStarted && WiFi.status() == WL_CONNECTED) {
    Serial.printf("Wi-Fi da noi, IP %s\n", WiFi.localIP().toString().c_str());
    MDNS.begin("tram-esp32");
    findBroker();
    startMqtt();
    brokerOkAt = millis();
  }
  if (mqttUp) brokerOkAt = millis();
  else if (mqttStarted && WiFi.status() == WL_CONNECTED && millis() - brokerOkAt >= FIND_PI_MS) {
    if (findBroker()) {
      esp_mqtt_client_stop(client);
      esp_mqtt_client_set_uri(client, brokerUri);
      esp_mqtt_client_start(client);
    }
    brokerOkAt = millis();
  }
  if (justConnected) {                           // vừa nối broker (kể cả nối lại)
    justConnected = false;
    publish(TOPIC_STATUS, "online", true);
    netPublishOta("boot", "");                   // phiên bản đang chạy, để backend biết cập nhật xong hay đã rollback
    otaMarkGood();                               // nối được MQTT = bản vừa cập nhật dùng được
    scalesBoxResend();                           // gửi lại số cân hộp để ghi đè bản retained cũ
    // chưa hiệu chuẩn thì không có số để ghi đè: xóa bản cũ, không để backend tin số cân đã lỗi thời
    if (!scalesBoxCalibrated()) publish("lab/cabB/slot/1/state", "", true);
    Serial.println("MQTT da ket noi");
  }
  Incoming in;
  while (cmdQueue && xQueueReceive(cmdQueue, &in, 0) == pdTRUE) handleIncoming(in);
}

// lệnh unlock không hoàn tất trong 30 s: outputs tự khóa lại và gọi hàm này
void onUnlockTimeout() {
  if (lastUnlockCid[0]) sendAck("lab/cabB/ack", lastUnlockCid, false);
  lastUnlockCid[0] = 0;
}

void netPublishCard(const char *uid) {
  char b[100];
  buildCard(b, sizeof b, eid->next(), uid);
  publish("lab/kioskA/card", b);
}

void netPublishTray(float m, bool stable) {
  char b[100];
  buildTray(b, sizeof b, eid->next(), m, stable);
  publish("lab/kioskA/tray", b);
}

void netPublishButton() {
  char b[80];
  buildButton(b, sizeof b, eid->next());
  publish("lab/kioskA/button", b);
}

void netPublishBox(float g) {
  char b[140];
  bool open = boxIsUnlocked();
  buildBox(b, sizeof b, eid->next(), g, true, open, cells.update(g, open));
  publish("lab/cabB/slot/1/state", b, true);     // retained
}

void netPublishEnv(float t, float rh) {
  char b[60];
  buildEnv(b, sizeof b, t, rh);
  publish("lab/cabB/env", b);
}

void netPublishOta(const char *state, const char *err) {
  char b[160];
  buildOtaStatus(b, sizeof b, state, FW_VERSION, bootCount, err);
  publish("lab/ctrl/ota/status", b, strcmp(state, "boot") == 0);   // chỉ "boot" là retained
}

String netStatus() {
  return String("Wi-Fi: ") + (WiFi.status() == WL_CONNECTED ? WiFi.localIP().toString() : String("chua noi")) +
         ", MQTT: " + (mqttUp ? "da ket noi" : "chua ket noi") + ", boot #" + bootCount + ", fw " + FW_VERSION;
}
