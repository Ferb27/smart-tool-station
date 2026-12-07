// Bản tin MQTT theo docs/mqtt_spec.md: tạo payload, đọc lệnh, tạo eid, loại cid trùng.
// C++ thuần (chỉ cần ArduinoJson) nên thử được trên máy tính: xem firmware/tests/.
#pragma once
#include <math.h>
#include <stdio.h>
#include <string.h>
#include <ArduinoJson.h>

#define M_UNIT_G 46.0f   // khối lượng một cell pin 18650, cùng giá trị với backend

// eid = E<lần khởi động>-<số thứ tự>, ví dụ E12-345
class EidGenerator {
 public:
  explicit EidGenerator(unsigned bootCount) : boot(bootCount) {}
  const char *next() {
    snprintf(buf, sizeof(buf), "E%u-%u", boot, ++seq);
    return buf;
  }
 private:
  unsigned boot, seq = 0;
  char buf[24];
};

// ---- tạo payload (trả số ký tự ghi vào out) ----
inline int buildCard(char *out, size_t n, const char *eid, const char *uid) {
  return snprintf(out, n, "{\"eid\":\"%s\",\"uid\":\"%s\"}", eid, uid);
}
inline int buildTray(char *out, size_t n, const char *eid, float m, bool stable) {
  return snprintf(out, n, "{\"eid\":\"%s\",\"m\":%.1f,\"stable\":%s}", eid, m, stable ? "true" : "false");
}
inline int buildButton(char *out, size_t n, const char *eid) {
  return snprintf(out, n, "{\"eid\":\"%s\",\"btn\":\"fault\"}", eid);
}
inline int buildBox(char *out, size_t n, const char *eid, float g, bool stable, bool unlocked, int cells) {
  return snprintf(out, n, "{\"eid\":\"%s\",\"g\":%.1f,\"stable\":%s,\"lock\":\"%s\",\"n\":%d}",
                  eid, g, stable ? "true" : "false", unlocked ? "open" : "locked", cells);
}
inline int buildEnv(char *out, size_t n, float t, float rh) {
  return snprintf(out, n, "{\"t\":%.1f,\"rh\":%.0f}", t, rh);
}
inline int buildAck(char *out, size_t n, const char *cid, bool ok) {
  return snprintf(out, n, "{\"cid\":\"%s\",\"ok\":%s}", cid, ok ? "true" : "false");
}

// ---- đọc lệnh từ backend ----
struct Command {
  char cid[32] = "";
  bool hasLcd = false;
  char lcd1[17] = "", lcd2[17] = "";   // tối đa 16 ký tự
  int lamp = -1;                        // -1 = không đổi, 0 tắt, 1 bật
  int beep = 0;
  char action[8] = "";                  // "unlock" hoặc "lock" (lệnh của hộp)
};

inline void copyText(char *dst, size_t size, const char *src) {
  if (!src) { dst[0] = 0; return; }
  size_t i = 0;
  for (; src[i] && i < size - 1; i++) dst[i] = (src[i] >= 32 && src[i] < 127) ? src[i] : '?';   // LCD chỉ hiện ASCII
  dst[i] = 0;
}

// Trả false nếu JSON hỏng hoặc thiếu cid (không có cid thì không ack được)
inline bool parseCommand(const char *json, size_t len, Command &c) {
  JsonDocument doc;
  if (deserializeJson(doc, json, len)) return false;
  const char *cid = doc["cid"] | (const char *)nullptr;
  if (!cid || !cid[0]) return false;
  copyText(c.cid, sizeof(c.cid), cid);
  JsonArray lcd = doc["lcd"].as<JsonArray>();
  if (!lcd.isNull() && lcd.size() > 0) {
    c.hasLcd = true;
    copyText(c.lcd1, sizeof(c.lcd1), lcd[0] | "");
    copyText(c.lcd2, sizeof(c.lcd2), lcd.size() > 1 ? (lcd[1] | "") : "");
  }
  if (doc["lamp"].is<int>()) c.lamp = doc["lamp"].as<int>() ? 1 : 0;
  if (doc["beep"].is<int>()) c.beep = doc["beep"].as<int>();
  copyText(c.action, sizeof(c.action), doc["action"] | "");
  return true;
}

// ---- OTA (lab/ctrl/ota, lab/ctrl/ota/status) ----
struct OtaCommand {
  char version[16] = "";
  char url[160] = "";
  char sha256[65] = "";        // 64 ký tự hex, chữ thường
};

// Trả false nếu thiếu trường, url không phải http:// hoặc sha256 không đủ 64 ký tự hex
inline bool parseOta(const char *json, size_t len, OtaCommand &o) {
  JsonDocument doc;
  if (deserializeJson(doc, json, len)) return false;
  const char *v = doc["version"] | "", *u = doc["url"] | "", *h = doc["sha256"] | "";
  if (!v[0] || strlen(v) >= sizeof(o.version) || strlen(u) >= sizeof(o.url) || strncmp(u, "http://", 7) != 0) return false;
  if (strlen(h) != 64) return false;
  for (int i = 0; i < 64; i++) {
    char c = h[i];
    if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f') || (c >= 'A' && c <= 'F'))) return false;
    o.sha256[i] = (c >= 'A' && c <= 'F') ? c + 32 : c;
  }
  o.sha256[64] = 0;
  strcpy(o.version, v);
  strcpy(o.url, u);
  return true;
}

// So SHA-256 vừa tính (32 byte) với chuỗi hex mong đợi
inline bool sha256Matches(const unsigned char *hash, const char *hex) {
  char s[65];
  for (int i = 0; i < 32; i++) snprintf(s + 2 * i, 3, "%02x", hash[i]);
  return strcmp(s, hex) == 0;
}

// state: "boot" (đã chạy và nối được MQTT, kèm số lần khởi động) hoặc "failed" (kèm lý do, vẫn chạy bản cũ)
inline int buildOtaStatus(char *out, size_t n, const char *state, const char *version, unsigned boot, const char *err) {
  return snprintf(out, n, "{\"state\":\"%s\",\"version\":\"%s\",\"boot\":%u,\"err\":\"%s\"}", state, version, boot, err);
}

// Nhớ vài cid gần nhất: lệnh QoS 1 có thể đến hai lần, lần hai chỉ ack lại, không làm lại
class CidSeen {
 public:
  bool seen(const char *cid) const {
    for (int i = 0; i < N; i++) if (strcmp(ring[i], cid) == 0) return true;
    return false;
  }
  void add(const char *cid) {
    copyText(ring[pos], sizeof(ring[pos]), cid);
    pos = (pos + 1) % N;
  }
 private:
  static const int N = 8;
  char ring[N][32] = {};
  int pos = 0;
};

// Ước lượng số cell đã đổi: so với số cân ổn định ở lần khóa trước (gRef)
class CellCounter {
 public:
  int update(float g, bool unlocked) {
    if (!haveRef) { gRef = g; haveRef = true; }
    float delta = unlocked ? gRef - g : fabsf(g - gRef);   // đang mở: số cell đã lấy ra
    int n = delta > 0 ? (int)lroundf(delta / M_UNIT_G) : 0;
    if (!unlocked) gRef = g;                               // khóa xong thì lấy số này làm mốc mới
    return n;
  }
 private:
  float gRef = 0;
  bool haveRef = false;
};
