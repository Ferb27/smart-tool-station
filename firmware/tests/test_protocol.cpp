// Thử protocol.h trên máy tính. Chạy cùng pi/backend/tests/test_firmware_payloads.py
// Chạy: g++ -std=c++17 -Wall -I../common -I<đường dẫn ArduinoJson/src> test_protocol.cpp -o test_protocol
// Không có đối số: kiểm tra bằng assert. Với đối số "dump": in "topic<TAB>payload" cho backend thử.
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "protocol.h"

static void testBuilders() {
  char b[200];
  EidGenerator eid(12);
  assert(strcmp(eid.next(), "E12-1") == 0);
  assert(strcmp(eid.next(), "E12-2") == 0);
  buildCard(b, sizeof b, "E12-1", "04A1B2C3");
  assert(strcmp(b, "{\"eid\":\"E12-1\",\"uid\":\"04A1B2C3\"}") == 0);
  buildTray(b, sizeof b, "E12-2", 352.44f, true);
  assert(strcmp(b, "{\"eid\":\"E12-2\",\"m\":352.4,\"stable\":true}") == 0);
  buildBox(b, sizeof b, "E12-3", 388.0f, true, false, 0);
  assert(strstr(b, "\"lock\":\"locked\"") && strstr(b, "\"n\":0"));
  buildAck(b, sizeof b, "C-9-1", false);
  assert(strcmp(b, "{\"cid\":\"C-9-1\",\"ok\":false}") == 0);
}

static void testParse() {
  Command c;
  const char *j = "{\"cid\":\"C-1-5\",\"lcd\":[\"Nguyen Minh Khoa\",\"Chon mon qua web\"],\"lamp\":1,\"beep\":2}";
  assert(parseCommand(j, strlen(j), c));
  assert(strcmp(c.cid, "C-1-5") == 0 && c.hasLcd && c.lamp == 1 && c.beep == 2);
  assert(strcmp(c.lcd1, "Nguyen Minh Khoa") == 0 && strcmp(c.lcd2, "Chon mon qua web") == 0);

  Command d;                                           // chỉ có action, không có lcd
  const char *k = "{\"cid\":\"C-1-6\",\"action\":\"unlock\"}";
  assert(parseCommand(k, strlen(k), d));
  assert(!d.hasLcd && d.lamp == -1 && d.beep == 0 && strcmp(d.action, "unlock") == 0);

  Command e;                                           // lcd dài và có ký tự ngoài ASCII bị cắt/thay
  const char *l = "{\"cid\":\"C-1-7\",\"lcd\":[\"0123456789ABCDEFGHIJ\",\"Ch\xC3\xA0o\"]}";
  assert(parseCommand(l, strlen(l), e));
  assert(strlen(e.lcd1) == 16 && strchr(e.lcd2, '?') != nullptr);

  Command f;
  assert(!parseCommand("khong phai json", 15, f));
  assert(!parseCommand("{\"lamp\":1}", 10, f));         // thiếu cid
  assert(!parseCommand("{\"cid\":\"\"}", 10, f));
}

static void testOta() {
  const char *hex = "0123456789ABCDEF0123456789abcdef0123456789abcdef0123456789abcdef";
  char j[400];
  OtaCommand o;
  snprintf(j, sizeof j, "{\"version\":\"0.3.1\",\"url\":\"http://192.168.4.1:8000/ota/esp32.bin?t=abc\",\"sha256\":\"%s\"}", hex);
  assert(parseOta(j, strlen(j), o));
  assert(strcmp(o.version, "0.3.1") == 0 && strncmp(o.sha256, "0123456789abcdef", 16) == 0);   // chữ hoa đổi thành thường
  OtaCommand bad;
  snprintf(j, sizeof j, "{\"version\":\"0.3.1\",\"url\":\"https://x/y\",\"sha256\":\"%s\"}", hex);
  assert(!parseOta(j, strlen(j), bad));                // chỉ nhận http://
  snprintf(j, sizeof j, "{\"version\":\"0.3.1\",\"url\":\"http://x/y\",\"sha256\":\"abc\"}");
  assert(!parseOta(j, strlen(j), bad));                // sha256 ngắn
  snprintf(j, sizeof j, "{\"url\":\"http://x/y\",\"sha256\":\"%s\"}", hex);
  assert(!parseOta(j, strlen(j), bad));                // thiếu version
  assert(!parseOta("khong phai json", 15, bad));

  unsigned char h[32];
  for (int i = 0; i < 32; i++) h[i] = (unsigned char)(i * 8 + 1);
  char want[65];
  for (int i = 0; i < 32; i++) snprintf(want + 2 * i, 3, "%02x", h[i]);
  assert(sha256Matches(h, want));
  h[31] ^= 1;
  assert(!sha256Matches(h, want));

  char b[160];
  buildOtaStatus(b, sizeof b, "failed", "0.3.0", 12, "sha256");
  assert(strcmp(b, "{\"state\":\"failed\",\"version\":\"0.3.0\",\"boot\":12,\"err\":\"sha256\"}") == 0);
}

static void testCidSeen() {
  CidSeen s;
  assert(!s.seen("C-1"));
  s.add("C-1");
  assert(s.seen("C-1") && !s.seen("C-2"));
  for (int i = 0; i < 8; i++) { char x[8]; snprintf(x, sizeof x, "X-%d", i); s.add(x); }
  assert(!s.seen("C-1"));                              // cid cũ bị đẩy ra sau 8 lệnh
}

static void testCellCounter() {
  CellCounter n;
  assert(n.update(500.0f, false) == 0);                // lần đầu: lấy mốc
  assert(n.update(486.3f, true) == 1);                 // mở: đã lấy 1 viên (13,7 g)
  assert(n.update(472.6f, true) == 2);                 // lấy thêm 1 cell
  assert(n.update(472.6f, false) == 2);                // khóa lại: n = số cell đổi so với lần khóa trước
  assert(n.update(472.6f, false) == 0);                // mốc mới là 472,6
}

static void dump() {
  char b[200];
  EidGenerator eid(7);
  buildBox(b, sizeof b, eid.next(), 500.0f, true, false, 0);
  printf("lab/cabB/slot/1/state\t%s\n", b);
  buildCard(b, sizeof b, eid.next(), "04A1B2C3");
  printf("lab/kioskA/card\t%s\n", b);
  buildTray(b, sizeof b, eid.next(), 112.3f, true);
  printf("lab/kioskA/tray\t%s\n", b);
  buildButton(b, sizeof b, eid.next());
  printf("lab/kioskA/button\t%s\n", b);
  buildEnv(b, sizeof b, 29.4f, 72.5f);
  printf("lab/cabB/env\t%s\n", b);
  buildAck(b, sizeof b, "C-1-1", true);
  printf("lab/cabB/ack\t%s\n", b);
  printf("lab/kioskA/ack\t%s\n", b);
}

// Đọc mỗi dòng stdin là một lệnh JSON của backend, in kết quả đã đọc
static void parseLines() {
  char line[512];
  while (fgets(line, sizeof line, stdin)) {
    Command c;
    if (!parseCommand(line, strlen(line), c)) { puts("LOI"); continue; }
    printf("%s|%d|%s|%s|%d|%d|%s\n", c.cid, c.hasLcd, c.lcd1, c.lcd2, c.lamp, c.beep, c.action);
  }
}

int main(int argc, char **argv) {
  if (argc > 1 && strcmp(argv[1], "dump") == 0) { dump(); return 0; }
  if (argc > 1 && strcmp(argv[1], "parse") == 0) { parseLines(); return 0; }
  testBuilders();
  testParse();
  testCidSeen();
  testOta();
  testCellCounter();
  puts("Tat ca test cua protocol dat");
  return 0;
}
