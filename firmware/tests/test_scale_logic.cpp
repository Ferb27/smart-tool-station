// Thử logic cân trên máy tính (không cần ESP32).
// Chạy: g++ -std=c++17 -I../common test_scale_logic.cpp -o test_scale_logic && ./test_scale_logic
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include "scale_logic.h"

const float K = 420.0f;       // số thô trên mỗi gam, giá trị giả
const long ZERO = 85000;

// nhiễu giả ±noise số thô, cố định hạt giống để lặp lại được
static long noisy(float grams, float noiseRaw) {
  float n = ((rand() % 2001) - 1000) / 1000.0f * noiseRaw;
  return ZERO + (long)(grams * K + n);
}

static Scale makeScale() {
  Scale s;
  assert(s.calibrate(ZERO, ZERO + (long)(100 * K), 100));
  return s;
}

static void feed(Scale &s, float grams, int n, float noiseRaw = 150) {
  for (int i = 0; i < n; i++) s.addSample(noisy(grams, noiseRaw));
}

void test_calibration() {
  Scale s;
  assert(!s.calibrated() && !s.ready());
  assert(!s.calibrate(1000, 1050, 100));           // tín hiệu quá nhỏ
  assert(!s.calibrate(1000, 50000, 0));            // vật mẫu 0 g
  assert(s.calibrate(1000, 1000 + 42000, 100));
  assert(fabsf(s.rawPerGram - 420.0f) < 0.01f);
  s = makeScale();
  feed(s, 250.0f, 30, 0);
  assert(fabsf(s.grams() - 250.0f) < 0.1f);
}

void test_median_rejects_spike() {
  Scale s = makeScale();
  feed(s, 100.0f, 20, 0);
  s.addSample(ZERO + (long)(900 * K));              // một mẫu hỏng rất lớn
  feed(s, 100.0f, 2, 0);
  assert(fabsf(s.grams() - 100.0f) < 0.5f);
}

void test_stable_after_step() {
  srand(1);
  Scale s = makeScale();
  feed(s, 0.0f, 40);
  assert(s.stable() && fabsf(s.grams()) < 1.0f);
  int steps = 0;
  bool wasUnstable = false;
  for (; steps < 60 && !(wasUnstable && s.stable()); steps++) {
    s.addSample(noisy(352.0f, 150));
    if (!s.stable()) wasUnstable = true;
  }
  assert(wasUnstable);                              // lúc đặt vật phải thấy "chưa ổn định"
  assert(steps <= 25);                              // khoảng 2,5 s ở 10 mẫu/s
  assert(fabsf(s.grams() - 352.0f) < 1.0f);
  printf("  on dinh sau %d mau (%.1f s)\n", steps, steps / 10.0f);
}

void test_noise_gives_resolution_under_1g() {
  srand(2);
  Scale s = makeScale();
  feed(s, 200.0f, 200);
  float lo = 1e9, hi = -1e9;
  for (int i = 0; i < 100; i++) {
    s.addSample(noisy(200.0f, 150));
    lo = fminf(lo, s.grams()); hi = fmaxf(hi, s.grams());
  }
  assert(hi - lo < 1.0f);
}

void test_autozero_only_when_near_empty() {
  srand(3);
  Scale s = makeScale();
  feed(s, 0.0f, 20, 0);
  // điểm 0 trôi dần lên 1,5 g: phải được bù về 0
  for (int i = 0; i < 300; i++) s.addSample(ZERO + (long)(1.5f * K));
  assert(fabsf(s.grams()) < 0.2f);
  // vật 18,5 g (nhíp) không bao giờ được coi là trôi
  Scale t = makeScale();
  feed(t, 18.5f, 400, 0);
  assert(fabsf(t.grams() - 18.5f) < 0.2f);
  // 3 g (ngoài ngưỡng bù trôi) cũng giữ nguyên
  Scale u = makeScale();
  feed(u, 3.0f, 400, 0);
  assert(fabsf(u.grams() - 3.0f) < 0.2f);
}

void test_boot_zero() {
  Scale s = makeScale(); s.bootZeroG = BOOT_ZERO_G;
  feed(s, 8.0f, 30, 0);
  assert(fabsf(s.grams()) < 0.2f);                  // lệch 8 g lúc bật: đặt về 0
  feed(s, 20.0f, 30, 0);
  assert(fabsf(s.grams() - 12.0f) < 0.2f);          // chỉ một lần: vật đặt sau giữ nguyên (20 - 8)
  Scale t = makeScale(); t.bootZeroG = BOOT_ZERO_G;
  feed(t, 184.0f, 30, 0);
  assert(fabsf(t.grams() - 184.0f) < 0.2f);         // vật nặng để sẵn: không xóa
  feed(t, 10.0f, 30, 0);
  assert(fabsf(t.grams() - 10.0f) < 0.2f);          // đã xét rồi, không đặt 0 nữa
}

void test_tray_heals_itself() {
  Scale s = makeScale(); s.autoHeal = true;
  feed(s, 22.0f, 600, 0);
  assert(fabsf(s.grams() - 22.0f) < 0.2f);          // mới 1 phút: vẫn coi là vật trên khay
  feed(s, 22.0f, 700, 0);
  assert(fabsf(s.grams()) < 0.2f);                  // đứng yên quá 2 phút: đặt 0
  feed(s, 0.0f, 80, 0);                             // lấy vật ra: số âm, 5 s sau đặt 0 lại
  assert(fabsf(s.grams()) < 0.2f);
  assert(s.calZeroRaw == ZERO);                     // điểm 0 hiệu chuẩn giữ nguyên
  Scale box = makeScale();                          // hộp: đồ nằm lâu vẫn giữ nguyên
  feed(box, 240.0f, 2000, 0);
  assert(fabsf(box.grams() - 240.0f) < 0.2f);
}

void test_tray_reporter() {
  TrayReporter r;
  unsigned long t = 1000;
  assert(!r.update(0.0f, true, t));                 // khay trống: không gửi
  assert(!r.update(3.0f, true, t += 100));          // dưới 5 g: không gửi
  assert(r.update(150.0f, false, t += 100));        // vật đặt xuống, chưa ổn định
  assert(!r.update(200.0f, false, t += 100));       // quá nhanh (dưới 0,5 s)
  assert(r.update(300.0f, false, t += 500));
  assert(r.update(352.4f, true, t += 100));         // đổi sang ổn định: gửi ngay
  assert(r.stable && fabsf(r.m - 352.4f) < 0.01f);
  assert(!r.update(352.9f, true, t += 600));        // đổi dưới 1 g: bỏ
  assert(r.update(354.0f, true, t += 600));
  // nhấc vật đi: chưa ổn định thì chưa báo, ổn định ở 0 thì báo đúng một lần
  assert(!r.update(0.5f, false, t += 1000));
  assert(r.update(0.2f, true, t += 100) && r.m == 0.0f && r.stable);
  assert(!r.update(0.1f, true, t += 100));
}

void test_box_reporter() {
  BoxReporter b;
  assert(!b.update(500.0f, false));                 // chưa ổn định: không gửi
  assert(b.update(500.0f, true) && b.g == 500.0f);  // lần đầu: gửi trạng thái ban đầu
  assert(!b.update(500.4f, true));                  // dưới 1 g (deadband)
  assert(!b.update(499.5f, true));
  assert(b.update(388.0f, true) && b.g == 388.0f);  // lấy kìm 112 g
  assert(!b.update(300.0f, false));                 // đang rung: không gửi
  b.sendAgain();
  assert(b.update(388.0f, true));                   // sau khóa lại: gửi lại số hiện tại
}

int main() {
  test_calibration();
  test_median_rejects_spike();
  test_stable_after_step();
  test_noise_gives_resolution_under_1g();
  test_autozero_only_when_near_empty();
  test_boot_zero();
  test_tray_heals_itself();
  test_tray_reporter();
  test_box_reporter();
  puts("Tat ca test cua scale_logic dat");
  return 0;
}
