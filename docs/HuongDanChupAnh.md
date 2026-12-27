# Hướng dẫn chụp ảnh huấn luyện AI

Dành cho TV4 (chụp, việc T21) và TV5 (duyệt, việc T22). Mục tiêu: bộ ảnh để TV1 huấn luyện mô hình phân loại 6 lớp. **Không cần vẽ khung hay dùng phần mềm gán nhãn**: ảnh nằm trong thư mục nào thì ảnh có nhãn đó.

## 1. Nguyên tắc

Mô hình nhìn cả khung ảnh, kể cả nền và ánh sáng, nên ảnh huấn luyện phải giống ảnh lúc demo. Giữ cố định điều kiện demo, chỉ thay đổi nhẹ vị trí vật và ánh sáng phòng.

Nếu không dựng được nền và giá như trạm thật (chụp ở nhà), làm theo mục 5b thay cho bảng dưới.

| Giữ cố định (không đổi trong cả đợt chụp) | Thay đổi giữa các phiên |
|---|---|
| Đúng điện thoại sẽ dùng khi demo | Vị trí vật trên khay (giữa, lệch trái, phải, trước, sau) |
| Tripod giữ điện thoại: độ cao và góc nhìn xuống khay (đánh dấu vị trí giá bằng băng keo) | Hướng đặt vật (xoay nhiều góc) |
| Khay và nền khay, một màu | Ánh sáng phòng (bật hoặc tắt đèn trần, gần cửa sổ hay không) |
| Đèn khay bật khi chụp | Cách xếp pin (1 - 4 cell) |
| Độ phân giải ảnh, chế độ chụp (không dùng HDR, filter) | |

Tắt khóa màn hình, giữ ứng dụng camera ở nền trước. Nếu ứng dụng IP camera có lấy nét tự động thì để nguyên chế độ đó như khi demo.

## 2. Số lượng

Mỗi lớp **ít nhất 150 ảnh**, chia thành **ít nhất 5 phiên**, mỗi phiên khoảng 30 ảnh. Chụp 20 ảnh liên tiếp gần giống nhau chỉ đáng bằng 2 - 3 ảnh khác nhau, nên đừng chụp liền một mạch. Chụp dư khoảng 20 % vì sau khi lọc sẽ bỏ bớt.

Một phiên là một lần dựng lại khay: đổi ánh sáng phòng, đặt lại vật, đổi cách bày. Trong một phiên, đổi vị trí và hướng vật sau mỗi vài ảnh.

## 3. Sáu lớp cần chụp

| Thư mục | Chụp gì | Lưu ý |
|---|---|---|
| `kim_cat` | Kìm cắt, một cái trên khay | Xoay nhiều hướng, cả mặt trên lẫn nghiêng, kìm mở và kìm khép |
| `bo_tua_vit` | Bộ tua vít (cả bộ) | Nếu bộ gồm nhiều món rời, đặt đủ bộ như lúc trả thật |
| `mo_let` | Mỏ lết 6 inch (150 mm), một cái trên khay | Xoay nhiều hướng, cả mặt ngửa lẫn úp; chụp cả lúc hàm khép và lúc vặn hàm mở rộng; hình dáng dài dễ nhầm với kìm nên đừng chỉ chụp cán |
| `nhip` | Nhíp | Vật nhỏ, đặt đủ gần giữa khay và cả mép khay |
| `pin_aa` | 1, 2, 3, 4 cell | Mỗi số lượng khoảng 1/4 số ảnh; xếp song song, chồng, cách nhau, lệch hướng |
| `khay_trong_vat_la` | Khay trống, điện thoại, ví, chìa khóa, bút, ví dụ vật cá nhân khác | Khay trống chiếm khoảng 1/3 số ảnh; vật lạ không được là dụng cụ trong 5 lớp kia |

Mỗi ảnh chỉ có **một loại** vật phẩm (trừ lớp pin có nhiều cell, và lớp vật lạ có thể có vài vật).

## 3b. Chụp từng lớp thế nào (kế hoạch một phiên 30 ảnh)

Mỗi lớp chụp 6 phiên, mỗi phiên 30 ảnh (dư khoảng 20 % so với mức tối thiểu 150). Trước mỗi phiên: đổi ánh sáng phòng, xê dịch nhẹ khay, đặt lại vật. Dùng lại cùng một giá điện thoại cho mọi lớp.

| Lớp | Cách bày trong 30 ảnh của một phiên | Lưu ý riêng |
|---|---|---|
| `kim_cat` | 6 vị trí (giữa, bốn góc, sát mép) × 5 hướng (0°, 45°, 90°, 135°, 180°); nửa số ảnh kìm khép, nửa kìm mở; vài ảnh nằm nghiêng trên cạnh | Chụp cả hai mặt (úp, ngửa). Giữ phần cán và phần lưỡi cùng nằm trong khung |
| `bo_tua_vit` | Cả bộ trong hộp (đóng và mở); cả bộ bày rời cạnh nhau; cán nằm sấp; vài ảnh có 1 - 2 cây lệch ra ngoài | Bày đúng như lúc trả thật. Nếu lúc trả luôn để trong hộp thì phần lớn ảnh là hộp |
| `mo_let` | 6 vị trí × 5 hướng; nửa số ảnh hàm khép, nửa hàm mở rộng (vặn núm); cả mặt ngửa (thấy chữ 6"-150mm) lẫn mặt úp; vài ảnh nằm nghiêng trên cạnh | Phần hàm và núm vặn là chỗ để phân biệt với kìm, nên giữ cả đầu mỏ lết trong khung. Màu kim loại xám sẫm dễ chìm vào nền tối: dùng nền sáng |
| `nhip` | 6 vị trí × 5 hướng, cả vị trí sát mép; nhíp khép và nhíp hơi hé | Vật nhỏ và mảnh: giá phải đủ thấp để nhíp chiếm đủ lớn trong ảnh, nên kiểm tra ảnh mẫu trước khi chụp cả đợt |
| `pin_aa` | 1, 2, 3, 4 cell, mỗi số khoảng 7 - 8 ảnh: song song sát nhau, cách nhau, chồng lên, chéo nhau; đầu cực lúc hướng lên, lúc úp | Một cell dễ bị nhầm với "vật lạ": chụp nhiều ảnh 1 cell ở nhiều hướng. Trộn đủ hãng và màu pin AA sẽ dùng thật; một viên AA nặng gần bằng nhíp nên chỉ camera phân biệt được |
| `khay_trong_vat_la` | 10 ảnh khay trống (đổi sáng, có bóng đổ nhẹ, có bụi hoặc một ít vụn giấy); 20 ảnh vật lạ: điện thoại, ví, chìa khóa, bút, kẹp giấy, chai nhỏ, thẻ nhựa (bọc kín, không để lộ thông tin) | Vật lạ **không được** là kìm, tua vít, nhíp hay pin. Một ảnh có thể có hai ba vật lạ |

Thứ tự chụp gợi ý: kim_cat, bo_tua_vit, mo_let, nhip, pin_aa, rồi khay_trong_vat_la. Mỗi lần chỉ đổi một lớp, để dụng cụ các lớp khác ra khỏi khung.

### Chụp bằng script thay vì chụp tay

`tools/chup_anh.py` kéo ảnh từ IP Webcam qua đúng đường mà backend dùng lúc demo (`/shot.jpg`), tự đặt tên theo quy ước và nối tiếp số thứ tự nếu chạy lại. Chạy trên máy tính cùng Wi-Fi với điện thoại:

```
python tools/chup_anh.py --url http://192.168.1.131:8080 --lop kim_cat --phien 1 --out D:/Project/smart-tool-data/dataset_raw
```

Enter chụp một ảnh, `x` xóa ảnh vừa chụp, `q` thoát. Ảnh nhỏ bất thường (dưới 30 KB) bị cảnh báo vì thường là ảnh đen. Thư mục `--out` phải nằm ngoài repo.

Muốn bấm nút trên trang web thay vì gõ lệnh: `python tools/chup_anh_web.py --url http://192.168.1.131:8080 --out D:/Project/smart-tool-data/dataset_raw`, rồi mở `http://localhost:8765`. Trang có xem trước camera, chọn lớp và phiên, nút CHỤP (hoặc phím cách), nút xóa ảnh vừa chụp và bảng đếm ảnh theo lớp.

### Khi nền không che kín được khung: chọn vùng khay

Nếu trong khung vẫn lộ mép bàn hoặc đồ xung quanh, kéo chuột trên hình xem trước của trang chụp (`tools/chup_anh_web.py`) để chọn vùng khay cần giữ, rồi bấm **Lưu vùng cắt**. Vùng được lưu thành `roi.json` trong thư mục `--out`. Ảnh chụp vẫn lưu nguyên khung; `tools/chia_tap.py` tự đọc `roi.json` và cắt ảnh khi chia tập (hoặc dùng `--crop trái,trên,phải,dưới`). Lúc chạy thật, đặt cùng giá trị cho backend trên Pi: dòng `CAMERA_CROP=...` hiện dưới hình xem trước, dán vào `/etc/tram/env` rồi khởi động lại `tram-backend`. **Vùng cắt khi huấn luyện và khi chạy phải giống nhau**, và không được đổi giữa chừng sau khi đã chụp xong.

## 4. Đặt tên và lưu

Chụp lớp nào thì lưu thẳng vào thư mục lớp đó, ngay từ đầu, để không phải gán lại:

```
dataset_raw/
  kim_cat/        kimcat_s01_001.jpg  kimcat_s01_002.jpg ... kimcat_s05_030.jpg
  bo_tua_vit/     tuavit_s01_001.jpg ...
  mo_let/         molet_s01_001.jpg ...
  nhip/           nhip_s01_001.jpg ...
  pin_aa/      pin_s01_001.jpg ...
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
- ảnh nằm sai thư mục (kìm cắt nằm trong thư mục mỏ lết): chuyển về đúng thư mục.

Nhờ TV2 và TV3 kiểm chéo, mỗi người hai lớp, vì người chụp dễ bỏ sót lỗi của chính mình. Sau khi duyệt vẫn phải còn **≥ 150 ảnh mỗi lớp**; thiếu thì quay lại chụp thêm một phiên.

### Lọc tự động ảnh hỏng trước khi chia tập

`python tools/loc_anh.py --raw D:/Project/smart-tool-data/dataset_raw --chi-bao` in danh sách ảnh nên loại; bỏ `--chi-bao` thì ảnh được **chuyển** (không xóa) sang `D:/Project/smart-tool-data/dataset_raw/_loai/<lý do>/`, muốn giữ lại thì chép về thư mục lớp. Các lý do: `mo` (nhòe, so với các ảnh cùng lớp), `qua_toi`, `chay_sang`, `trung` (gần giống một ảnh trước trong cùng phiên), `khong_thay_vat` và `cham_mep` (vật hoặc tay chạm sát mép khung). Hai lý do cuối chỉ chạy khi cùng phiên có ít nhất một ảnh `khay_trong_vat_la` làm nền, nên mỗi phiên hãy chụp vài ảnh khay trống. Script chạy trong vùng cắt đã lưu (`roi.json`). Phần kiểm tra bằng mắt ở mục 5 vẫn cần: script không nhận ra ảnh nằm nhầm thư mục lớp, hay ảnh có tay nếu tay không chạm mép.

## 5b. Chụp ở nhà, không dựng được nền của trạm: ghép nền

`tools/ghep_nen.py` tách dụng cụ và vật lạ khỏi ảnh rồi dán lên nhiều nền, góc và cỡ khác nhau, để mô hình không dựa vào nền mà đoán. Cách này giảm rủi ro chứ không bảo đảm: điểm test trên ảnh chụp ở nhà sẽ cao hơn thực tế.

Cài một lần (môi trường riêng để không đụng gói khác):

```
python -m venv D:/Project/smart-tool-data/model_tach_nen/venv
D:/Project/smart-tool-data/model_tach_nen/venv/Scripts/python -m pip install onnxruntime-directml numpy pillow
```

Tải `BiRefNet-general-epoch_244.onnx` (khoảng 930 MB) từ https://github.com/danielgatis/rembg/releases/tag/v0.0.0 vào `D:/Project/smart-tool-data/model_tach_nen/birefnet/`. Đã thử trên RTX 3060: khoảng 1 giây một ảnh.

1. Chụp dụng cụ trên nền nào cũng được, càng trơn và khác màu dụng cụ càng tách sạch. Chép vào `D:/Project/smart-tool-data/anh_dt/<lớp>`, rồi `python tools/nhap_anh.py --src D:/Project/smart-tool-data/anh_dt/kim_cat --lop kim_cat --chia 3 --out D:/Project/smart-tool-data/dataset_raw` cho từng lớp dụng cụ.
2. Chạy `python tools/loc_anh.py --raw D:/Project/smart-tool-data/dataset_raw` **trước khi** nhập lớp khay trống (nền mỗi nơi một khác nên không dùng làm nền so sánh được). Sau đó mở thư mục từng lớp, bỏ ảnh chụp lỡ (không có dụng cụ): script không nhận ra hết.
3. Nền của trạm là tấm formex trắng (đặt trên module cân). Tạo nền giả formex gần sạch kèm nền đủ kiểu: `python tools/tao_nen_formex.py` (ra `D:/Project/smart-tool-data/anh_dt/nen`; cần bản quét bụi, xước CC0 của ambientCG.com trong `D:/Project/smart-tool-data/anh_dt/_nguon_nen`). Có ảnh khay trống chụp từ camera trạm thì chép thêm vào `nen`. Chụp khoảng 100 ảnh vật lạ (8 - 10 món: điện thoại, ví, chìa khóa, bút, kẹp giấy, chai nhỏ, thẻ nhựa đã che thông tin) trên nền trơn vào `D:/Project/smart-tool-data/anh_dt/khay_trong_vat_la` rồi nhập bằng `nhap_anh.py ... --lop khay_trong_vat_la --chia 3`.
4. `D:/Project/smart-tool-data/model_tach_nen/venv/Scripts/python tools/ghep_nen.py --raw D:/Project/smart-tool-data/dataset_raw --nen D:/Project/smart-tool-data/anh_dt/nen --out D:/Project/smart-tool-data/dataset_ghep`. Chỉ phiên train được ghép thêm (mặc định 2 ảnh ghép cho mỗi ảnh thật); phiên val và test giữ ảnh thật. Lớp `khay_trong_vat_la` được cân bằng theo lớp dụng cụ đông nhất: khoảng 2/3 là vật lạ tách ra rồi ghép lên nền trong `nen`, còn lại là nền trống. Muốn chạy lại thì xóa `D:/Project/smart-tool-data/dataset_ghep` trước.
5. `python tools/chia_tap.py --raw D:/Project/smart-tool-data/dataset_ghep --out D:/Project/smart-tool-data/dataset_ai`, rồi tải `dataset.zip` lên Colab.

**Nền khay nhựa và bộ đo (người dùng chốt 27/12: đồ trả đặt trong khay nhựa trong, lót trắng bên dưới).** Vật chụp trên giấy trắng như trước, `ghep_nen.py` tách ra rồi dán lên nền; món trắng thì lót giấy màu cho tách sạch. Riêng pin AA chụp ngay trong khay vì lăn: một phần chụp gần chỉ thấy đáy khay (để tách được), phần còn lại chụp cao như demo. `ghep_nen.py` tự tìm vùng khay của ảnh nền tên `khay*` và chỉ đặt vật trong lòng khay. Chỉ cần thêm ảnh pin AA và vật lạ (bước 3); 4 dụng cụ cũ dùng lại ảnh đã chụp. Chụp khay trống trên giấy trắng, xoay nhiều hướng, vài kiểu sáng (đã có 53 ảnh) và khoảng 10 ảnh khay trống đúng như demo, chép vào `D:/Project/smart-tool-data/anh_dt/nen_formex` (chép vào `nen` trước khi ghép). Chụp bằng IP Webcam đúng như demo khoảng 20 ảnh mỗi lớp vào `D:/Project/smart-tool-data/anh_tram/test/<lớp>`: không train, chỉ để đo. Khi demo, zoom IP Webcam cho khay gần kín khung và để trống `CAMERA_CROP`.

## 6. Chia tập

Chia theo **phiên**, không chia theo ảnh, vì ảnh cùng phiên giống nhau và nếu rơi vào hai tập thì kết quả đo sẽ cao giả.

Ví dụ mỗi lớp có 7 phiên: phiên 01 - 05 vào `train` (khoảng 70 %), phiên 06 vào `val` (khoảng 15 %), phiên 07 vào `test` (khoảng 15 %). Tất cả các lớp dùng cùng số phiên cho từng tập.

```
dataset/
  train/<lớp>/...
  val/<lớp>/...
  test/<lớp>/...
```

Có thể chia tự động: `python tools/chia_tap.py --raw D:/Project/smart-tool-data/dataset_raw --out D:/Project/smart-tool-data/dataset_ai`. Phiên có số lớn nhất vào `test`, lớn thứ hai vào `val`, còn lại vào `train`; script in bảng số ảnh theo tập và tạo `D:/Project/smart-tool-data/dataset_ai/dataset.zip` để tải lên Colab. Chỉ sao chép, không xóa ảnh gốc. TV5 chép ảnh vào ba thư mục này rồi giao cho TV1. Tập test chỉ được dùng một lần ở cuối để báo kết quả, không dùng để chọn model.

Sau khi hệ thống lắp xong, chụp thêm một tập kiểm thử riêng (khoảng 30 ảnh mỗi lớp, điều kiện hơi khác: người khác đặt đồ, ánh sáng khác một chút) để đo độ chính xác thực tế (việc kiểm thử AI ở tuần 5).

## 7. Danh sách kiểm trước khi giao

- [ ] Cùng điện thoại, giá đỡ không xê dịch trong cả đợt chụp
- [ ] Mỗi lớp ≥ 150 ảnh sau khi lọc, ≥ 5 phiên
- [ ] Tên file đúng quy ước, có số phiên
- [ ] Đã duyệt chéo hai người
- [ ] Đã chia `train` / `val` / `test` theo phiên
- [ ] Bảng đếm ảnh theo lớp và theo phiên
- [ ] Không có ảnh nào chứa người hoặc thông tin cá nhân (thẻ sinh viên, giấy tờ trong lớp vật lạ)
