# Hướng dẫn chụp ảnh huấn luyện AI

Dành cho TV4 (chụp, việc T21) và TV5 (duyệt, việc T22). Mục tiêu: bộ ảnh để TV1 huấn luyện mô hình phân loại 6 lớp. **Không cần vẽ khung hay dùng phần mềm gán nhãn**: ảnh nằm trong thư mục nào thì ảnh có nhãn đó.

## 1. Nguyên tắc

Mô hình nhìn cả khung ảnh, kể cả nền và ánh sáng, nên ảnh huấn luyện phải giống ảnh lúc demo. Giữ cố định điều kiện demo, chỉ thay đổi nhẹ vị trí vật và ánh sáng phòng.

| Giữ cố định (không đổi trong cả đợt chụp) | Thay đổi giữa các phiên |
|---|---|
| Đúng điện thoại sẽ dùng khi demo | Vị trí vật trên khay (giữa, lệch trái, phải, trước, sau) |
| Giá đỡ điện thoại: độ cao và góc nhìn xuống khay (đánh dấu vị trí giá bằng băng keo) | Hướng đặt vật (xoay nhiều góc) |
| Khay và nền khay, một màu | Ánh sáng phòng (bật hoặc tắt đèn trần, gần cửa sổ hay không) |
| Đèn khay bật khi chụp | Cách xếp pin (1 - 4 cell) |
| Độ phân giải ảnh, chế độ chụp (không dùng HDR, filter, zoom) | |

Tắt khóa màn hình, giữ ứng dụng camera ở nền trước. Nếu ứng dụng IP camera có lấy nét tự động thì để nguyên chế độ đó như khi demo.

## 2. Số lượng

Mỗi lớp **ít nhất 150 ảnh**, chia thành **ít nhất 5 phiên**, mỗi phiên khoảng 30 ảnh. Chụp 20 ảnh liên tiếp gần giống nhau chỉ đáng bằng 2 - 3 ảnh khác nhau, nên đừng chụp liền một mạch. Chụp dư khoảng 20 % vì sau khi lọc sẽ bỏ bớt.

Một phiên là một lần dựng lại khay: đổi ánh sáng phòng, đặt lại vật, đổi cách bày. Trong một phiên, đổi vị trí và hướng vật sau mỗi vài ảnh.

## 3. Sáu lớp cần chụp

| Thư mục | Chụp gì | Lưu ý |
|---|---|---|
| `kim_cat` | Kìm cắt, một cái trên khay | Xoay nhiều hướng, cả mặt trên lẫn nghiêng, kìm mở và kìm khép |
| `kim_tuot_day` | Kìm tuốt dây | Như kìm cắt; hai loại này dễ nhầm nhau, chụp kỹ |
| `bo_tua_vit` | Bộ tua vít (cả bộ) | Nếu bộ gồm nhiều món rời, đặt đủ bộ như lúc trả thật |
| `nhip` | Nhíp | Vật nhỏ, đặt đủ gần giữa khay và cả mép khay |
| `pin_18650` | 1, 2, 3, 4 cell | Mỗi số lượng khoảng 1/4 số ảnh; xếp song song, chồng, cách nhau, lệch hướng |
| `khay_trong_vat_la` | Khay trống, điện thoại, ví, chìa khóa, bút, ví dụ vật cá nhân khác | Khay trống chiếm khoảng 1/3 số ảnh; vật lạ không được là dụng cụ trong 5 lớp kia |

Mỗi ảnh chỉ có **một loại** vật phẩm (trừ lớp pin có nhiều cell, và lớp vật lạ có thể có vài vật).

## 4. Đặt tên và lưu

Chụp lớp nào thì lưu thẳng vào thư mục lớp đó, ngay từ đầu, để không phải gán lại:

```
dataset_raw/
  kim_cat/        kimcat_s01_001.jpg  kimcat_s01_002.jpg ... kimcat_s05_030.jpg
  kim_tuot_day/   kimtuot_s01_001.jpg ...
  bo_tua_vit/     tuavit_s01_001.jpg ...
  nhip/           nhip_s01_001.jpg ...
  pin_18650/      pin_s01_001.jpg ...
  khay_trong_vat_la/  lachay_s01_001.jpg ...
```

Quy ước tên file: `<tiền tố lớp>_s<số phiên 2 chữ số>_<số ảnh 3 chữ số>.jpg`. Số phiên là thứ quan trọng nhất, vì dùng để chia train / val / test. Tên lớp dùng chữ không dấu.

Thư mục này nằm **ngoài repo** (Drive của nhóm). Không đưa ảnh lên Git.

## 5. Duyệt ảnh (TV5, T22)

Mở từng thư mục bằng File Explorer, chế độ xem ảnh lớn. Xóa:

- ảnh mờ, rung, bị cháy sáng hoặc quá tối;
- ảnh vật bị cắt mất một phần ở mép khung;
- ảnh trùng gần giống nhau (chụp liền hai ba tấm cùng một vị trí, giữ một);
- ảnh có dụng cụ của lớp khác lẫn vào (trừ lớp vật lạ);
- ảnh nằm sai thư mục (kìm cắt nằm trong thư mục kìm tuốt dây): chuyển về đúng thư mục.

Nhờ TV2 và TV3 kiểm chéo, mỗi người hai lớp, vì người chụp dễ bỏ sót lỗi của chính mình. Sau khi duyệt vẫn phải còn **≥ 150 ảnh mỗi lớp**; thiếu thì quay lại chụp thêm một phiên.

## 6. Chia tập

Chia theo **phiên**, không chia theo ảnh, vì ảnh cùng phiên giống nhau và nếu rơi vào hai tập thì kết quả đo sẽ cao giả.

Ví dụ mỗi lớp có 7 phiên: phiên 01 - 05 vào `train` (khoảng 70 %), phiên 06 vào `val` (khoảng 15 %), phiên 07 vào `test` (khoảng 15 %). Tất cả các lớp dùng cùng số phiên cho từng tập.

```
dataset/
  train/<lớp>/...
  val/<lớp>/...
  test/<lớp>/...
```

TV5 chép ảnh vào ba thư mục này rồi giao cho TV1. Tập test chỉ được dùng một lần ở cuối để báo kết quả, không dùng để chọn model.

Sau khi hệ thống lắp xong, chụp thêm một tập kiểm thử riêng (khoảng 30 ảnh mỗi lớp, điều kiện hơi khác: người khác đặt đồ, ánh sáng khác một chút) để đo độ chính xác thực tế (việc kiểm thử AI ở tuần 5).

## 7. Danh sách kiểm trước khi giao

- [ ] Cùng điện thoại, giá đỡ không xê dịch trong cả đợt chụp
- [ ] Mỗi lớp ≥ 150 ảnh sau khi lọc, ≥ 5 phiên
- [ ] Tên file đúng quy ước, có số phiên
- [ ] Đã duyệt chéo hai người
- [ ] Đã chia `train` / `val` / `test` theo phiên
- [ ] Bảng đếm ảnh theo lớp và theo phiên
- [ ] Không có ảnh nào chứa người hoặc thông tin cá nhân (thẻ sinh viên, giấy tờ trong lớp vật lạ)
