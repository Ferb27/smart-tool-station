// Xử lý số cân HX711: lọc, phát hiện ổn định, hiệu chuẩn, quyết định khi nào báo.
// Chỉ dùng C++ thuần (không Arduino) để thử trên máy tính: xem firmware/tests/.
#pragma once
#include <math.h>

#define MEDIAN_N 5           // trung vị 5 mẫu thô
#define AVG_N 4              // trung bình trượt 4 giá trị đã qua trung vị
#define STABLE_N 10          // 10 mẫu đã lọc = 1 s ở 10 mẫu/s
#define STABLE_RANGE_G 1.0f  // ổn định: dao động dưới 1 g trong 1 s
#define AUTOZERO_G 2.0f      // đang gần 0 g (khay/hộp trống) thì mới được bù trôi
#define AUTOZERO_N 100       // gần 0 g và ổn định liên tục 10 s thì đặt lại điểm 0
#define BOOT_ZERO_G 50.0f    // lúc mới bật, khay lệch dưới mức này thì coi là trôi và đặt lại điểm 0
#define NEG_ZERO_N 50        // khay đọc âm (vô lý) đứng yên 5 s thì đặt 0
#define IDLE_ZERO_N 1200     // khay đọc dương đứng yên 2 phút (trôi, lắp thêm, vật bỏ quên) thì đặt 0
#define TRAY_ACTIVE_G 5.0f   // trên 5 g coi là có vật trên khay
#define DEADBAND_G 1.0f      // thay đổi dưới 1 g không báo
#define TRAY_MIN_GAP_MS 500  // khay báo tối đa 2 bản tin mỗi giây

class Scale {
 public:
  long zeroRaw = 0;        // số thô khi cân trống
  float rawPerGram = 0;    // số thô cho mỗi gam; 0 = chưa hiệu chuẩn
  long calZeroRaw = 0;     // điểm 0 lúc hiệu chuẩn, không bị bù trôi đổi; `cal span` tính từ đây
  bool autoHeal = false;   // chỉ bật cho khay: hộp chứa đồ lâu dài là bình thường

  float bootZeroG = 0;     // > 0: lần ổn định đầu tiên sau khi bật mà |g| dưới mức này thì đặt 0, chỉ xét một lần

  bool calibrated() const { return rawPerGram != 0; }

  // hiệu chuẩn hai điểm: zeroRaw đo lúc trống, rawAtKnown đo với vật nặng knownGrams
  bool calibrate(long zero, long rawAtKnown, float knownGrams) {
    if (knownGrams <= 0 || labs(rawAtKnown - zero) < 100) return false;   // tín hiệu quá nhỏ
    zeroRaw = calZeroRaw = zero;
    rawPerGram = (float)(rawAtKnown - zero) / knownGrams;
    bootZeroG = 0;                                   // vừa hiệu chuẩn: không được xóa vật mẫu nhẹ
    reset();
    return true;
  }

  void reset() { rawCount = medCount = gCount = azCount = healCount = 0; }

  // gọi mỗi khi HX711 có mẫu mới
  void addSample(long raw) {
    rawBuf[rawIdx] = raw;
    rawIdx = (rawIdx + 1) % MEDIAN_N;
    if (rawCount < MEDIAN_N) rawCount++;
    if (rawCount < MEDIAN_N) return;

    medBuf[medIdx] = median5();
    medIdx = (medIdx + 1) % AVG_N;
    if (medCount < AVG_N) medCount++;
    double sum = 0;
    for (int i = 0; i < medCount; i++) sum += medBuf[i];
    filtRaw = sum / medCount;

    if (!calibrated()) return;
    gBuf[gIdx] = grams();
    gIdx = (gIdx + 1) % STABLE_N;
    if (gCount < STABLE_N) gCount++;
    autoZero();
    heal();
    if (bootZeroG > 0 && stable()) {
      if (fabsf(grams()) < bootZeroG) rezero();
      bootZeroG = 0;
    }
  }

  bool ready() const { return calibrated() && gCount > 0; }
  float grams() const { return calibrated() ? (float)((filtRaw - zeroRaw) / rawPerGram) : 0; }
  long filteredRaw() const { return (long)filtRaw; }

  bool stable() const {
    if (gCount < STABLE_N) return false;
    float mn = gBuf[0], mx = gBuf[0];
    for (int i = 1; i < STABLE_N; i++) {
      if (gBuf[i] < mn) mn = gBuf[i];
      if (gBuf[i] > mx) mx = gBuf[i];
    }
    return (mx - mn) < STABLE_RANGE_G;
  }

 private:
  long rawBuf[MEDIAN_N];
  long medBuf[AVG_N];
  float gBuf[STABLE_N];
  int rawIdx = 0, medIdx = 0, gIdx = 0;
  int rawCount = 0, medCount = 0, gCount = 0;
  int azCount = 0, healCount = 0;
  float healRef = 0;
  double filtRaw = 0;

  long median5() const {
    long a[MEDIAN_N];
    for (int i = 0; i < MEDIAN_N; i++) a[i] = rawBuf[i];
    for (int i = 1; i < MEDIAN_N; i++)          // sắp xếp chèn, đủ cho 5 phần tử
      for (int j = i; j > 0 && a[j - 1] > a[j]; j--) { long t = a[j]; a[j] = a[j - 1]; a[j - 1] = t; }
    return a[MEDIAN_N / 2];
  }

  // coi số đang đọc là 0
  void rezero() {
    float g = grams();
    zeroRaw += lroundf(g * rawPerGram);
    for (int i = 0; i < STABLE_N; i++) gBuf[i] -= g;   // giữ đúng lịch sử sau khi dời điểm 0
  }

  // Khay lệch quá mức bù trôi: số âm thì sai chắc chắn, số dương đứng yên lâu thì không phải người đang trả đồ.
  // Đặt 0 nhầm (vật bỏ quên) thì lúc lấy vật ra số thành âm và được đặt 0 lại.
  void heal() {
    float g = grams();
    if (!autoHeal || !stable() || fabsf(g) < AUTOZERO_G || fabsf(g - healRef) >= STABLE_RANGE_G) {
      healRef = g;
      healCount = 0;
      return;
    }
    if (++healCount >= (g < 0 ? NEG_ZERO_N : IDLE_ZERO_N)) {
      rezero();
      healCount = 0;
    }
  }

  // Bù trôi điểm 0: đang trống (gần 0 g) và ổn định đủ lâu thì coi số đọc hiện tại là 0
  void autoZero() {
    float g = grams();
    if (stable() && fabsf(g) < AUTOZERO_G) {
      if (++azCount >= AUTOZERO_N) {
        rezero();
        azCount = 0;
      }
    } else {
      azCount = 0;
    }
  }
};

// Quyết định khi nào khay gửi bản tin lab/kioskA/tray.
class TrayReporter {
 public:
  float m = 0;             // giá trị cần gửi khi update() trả true
  bool stable = false;

  bool update(float grams, bool isStable, unsigned long nowMs) {
    if (grams < TRAY_ACTIVE_G) {
      // vật vừa được nhấc đi: gửi đúng một bản tin "khay trống" khi cân đã ổn định
      if (wasActive && isStable) {
        wasActive = false;
        return send(0, true, nowMs);
      }
      return false;
    }
    wasActive = true;
    bool stableChanged = isStable != lastStable;
    bool moved = fabsf(grams - lastM) >= DEADBAND_G;
    if (!stableChanged && !moved) return false;
    if (!stableChanged && nowMs - lastMs < TRAY_MIN_GAP_MS) return false;   // giới hạn tốc độ
    return send(grams, isStable, nowMs);
  }

 private:
  bool wasActive = false, lastStable = true;
  float lastM = 0;
  unsigned long lastMs = 0;

  bool send(float grams, bool isStable, unsigned long nowMs) {
    m = grams; stable = isStable;
    lastM = grams; lastStable = isStable; lastMs = nowMs;
    return true;
  }
};

// Quyết định khi nào hộp gửi lab/cabB/slot/1/state: chỉ gửi số đã ổn định và đổi từ 1 g trở lên.
class BoxReporter {
 public:
  float g = 0;

  bool update(float grams, bool isStable) {
    if (!isStable) return false;
    if (!initialized || fabsf(grams - last) >= DEADBAND_G) {
      initialized = true;
      last = g = grams;
      return true;
    }
    return false;
  }

  void sendAgain() { initialized = false; }   // sau khi khóa/mở hoặc kết nối lại: gửi lại số ổn định kế tiếp

 private:
  bool initialized = false;
  float last = 0;
};
