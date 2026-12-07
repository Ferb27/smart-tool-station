// Cập nhật firmware qua Wi-Fi (T34), theo docs/mqtt_spec.md (lab/ctrl/ota).
// Tải file .bin từ Pi bằng HTTP, tính SHA-256 trong lúc tải, khớp mới ghi nốt và khởi động lại.
// Rollback dùng bootloader của ESP-IDF: bản mới chỉ được giữ lại khi nối được MQTT trong 2 phút.
#include <HTTPClient.h>
#include <Update.h>
#include <esp_ota_ops.h>
#include <mbedtls/sha256.h>
#include "modules.h"
#include "protocol.h"
#include "version.h"

#define VALIDATE_TIMEOUT_MS 120000
#define MAX_BIN_BYTES 1310720      // phân vùng app 0x140000 của bảng phân vùng mặc định
#define STALL_MS 15000             // 15 s không nhận thêm byte nào thì bỏ

static bool pendingVerify = false;

// Mặc định core tự đánh dấu "bản mới tốt" ngay khi khởi động; trả true để ta tự quyết (otaMarkGood)
extern "C" bool verifyRollbackLater() { return true; }

void otaInit() {
  esp_ota_img_states_t st;
  const esp_partition_t *running = esp_ota_get_running_partition();
  pendingVerify = esp_ota_get_state_partition(running, &st) == ESP_OK && st == ESP_OTA_IMG_PENDING_VERIFY;
  Serial.printf("Firmware %s%s\n", FW_VERSION, pendingVerify ? " (vua cap nhat, cho nối MQTT de xac nhan)" : "");
}

// Gọi khi đã nối MQTT: bản mới chạy được nên giữ lại
void otaMarkGood() {
  if (!pendingVerify) return;
  esp_ota_mark_app_valid_cancel_rollback();
  pendingVerify = false;
  Serial.println("OTA: ban moi hoat dong tot, giu lai");
}

// Bản mới không nối được MQTT sau 2 phút (hoặc treo, tự khởi động lại) thì quay về bản cũ
void otaLoop() {
  if (pendingVerify && millis() > VALIDATE_TIMEOUT_MS) {
    Serial.println("OTA: khong noi duoc MQTT, quay ve ban cu");
    esp_ota_mark_app_invalid_rollback_and_reboot();
  }
}

// Trả nullptr nếu thành công, ngược lại là lý do ngắn (gửi lên backend)
static const char *download(const OtaCommand &o) {
  HTTPClient http;
  http.setTimeout(10000);
  if (!http.begin(o.url)) return "url";
  if (http.GET() != 200) { http.end(); return "http"; }
  int size = http.getSize();
  if (size <= 0 || size > MAX_BIN_BYTES) { http.end(); return "size"; }
  if (!Update.begin(size)) { http.end(); return "space"; }

  mbedtls_sha256_context sha;
  mbedtls_sha256_init(&sha);
  mbedtls_sha256_starts_ret(&sha, 0);
  WiFiClient *stream = http.getStreamPtr();
  static uint8_t buf[1024];
  int left = size;
  unsigned long lastByte = millis();
  const char *err = nullptr;
  while (left > 0 && !err) {
    int avail = stream->available();
    if (avail <= 0) {
      if (!http.connected() || millis() - lastByte > STALL_MS) err = "short";
      delay(1);
      continue;
    }
    int n = stream->readBytes(buf, min(min(avail, left), (int)sizeof buf));
    lastByte = millis();
    mbedtls_sha256_update_ret(&sha, buf, n);
    if (Update.write(buf, n) != (size_t)n) err = "write";
    left -= n;
  }
  unsigned char hash[32];
  mbedtls_sha256_finish_ret(&sha, hash);
  mbedtls_sha256_free(&sha);
  http.end();
  if (!err && !sha256Matches(hash, o.sha256)) err = "sha256";
  if (!err && !Update.end(true)) err = "end";     // end() chỉ đổi phân vùng khởi động khi mọi thứ đã khớp
  if (err) Update.abort();
  return err;
}

void otaHandle(const char *payload) {
  OtaCommand o;
  if (!parseOta(payload, strlen(payload), o)) { netPublishOta("failed", "bad_cmd"); return; }
  if (strcmp(o.version, FW_VERSION) == 0) { netPublishOta("failed", "same_version"); return; }
  if (boxIsUnlocked()) { netPublishOta("failed", "busy"); return; }     // backend cũng đã kiểm tra
  Serial.printf("OTA: tai %s -> %s\n", FW_VERSION, o.version);
  displayShow("Dang cap nhat", "Dung rut dien", 0);
  const char *err = download(o);
  if (err) {
    Serial.printf("OTA loi: %s\n", err);
    netPublishOta("failed", err);
    displayShow("Cap nhat loi", err, 5000);
    return;
  }
  displayShow("Cap nhat xong", "Khoi dong lai", 0);
  delay(500);
  ESP.restart();
}
