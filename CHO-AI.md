# Hướng dẫn cho AI chỉnh script này

Người dùng muốn chạy script nhặt đồ trên điện thoại hoặc cách kết nối khác với máy gốc (Galaxy S23 Ultra, bản tiếng Việt, Phone Link, Windows 11). Hãy đọc hết file này trước khi sửa.

## Giữ nguyên các quy tắc an toàn

- Chỉ bấm khi `screen_kind()` trả về `view` hoặc `map`. Gặp `other` thì chờ rồi dừng, không bấm.
- Nhận diện cây bằng ảnh mẫu, không chỉ bằng màu. Bản cũ dùng màu đã từng bấm nhầm vào nhân vật.
- Trên bản đồ lớn, tránh bấm trúng biểu tượng (`free_point`). Bấm trúng sẽ mở bảng dịch chuyển.
- Không thêm thao tác mua, nạp hay bấm vào màn hình cửa hàng.
- Thử bằng `--check` (không bấm gì) trước. Hỏi người dùng trước khi cho script bấm vào game thật.

## Các file

| File | Việc |
|---|---|
| `phone.py` | Tìm cửa sổ, chụp, bấm, nhận ra màn hình. **Phần lớn chỉnh sửa cho máy khác nằm ở đây.** |
| `gather.py` | Định vị camera, chọn điểm, tìm cây, nhặt |
| `verdantglade.json` | Tọa độ cổng dịch chuyển và điểm nhặt, theo tọa độ hiện dưới bản đồ nhỏ trong game |
| `mark_*.png` | Ảnh mẫu để nhận ra màn hình |
| `plant_*.png` | Ảnh mẫu của cây |
| `test_gather.py` | Chơi thử với game giả lập, không cần điện thoại |

## Hệ tọa độ

Mọi tọa độ là pixel trong ảnh 586 x 1278 của **cả cửa sổ Phone Link**. Phần game nằm trong khoảng x 13–573, y 65–1265 (tỉ lệ 1200:560); phía trên là thanh tiêu đề. `shot()` luôn trả về ảnh cỡ này và `tap()` nhận tọa độ theo cỡ này.

- Màn hình đi bộ (`view`): một ô là 80 px. Ô ở giữa camera nằm tại khoảng (297, 661).
- Bản đồ lớn (`map`), mức thu phóng mặc định: một ô là 15 px. Tâm camera ở `(X0, Y0)` = (293.3, 666.2). Trục y của game hướng lên.
- Bấm vào bản đồ lớn chỉ dời camera. Đóng bản đồ rồi bấm vào cây thì nhân vật mới đi.

## Quy trình chỉnh

1. Để game ở màn hình đi bộ, chạy `.venv\Scripts\python.exe gather.py --check`. Xem `check.png` và các điểm số.
2. Để người dùng mở bản đồ lớn, chạy lại `--check`. Cần thấy `map` và một vị trí camera hợp lý. Đối chiếu với tọa độ trong game.
3. Sửa theo bảng dưới đây.
4. Chạy `.venv\Scripts\python.exe test_gather.py`, tất cả phải đạt.
5. Chạy thật ngắn: `gather.py --minutes 1 --debug`, rồi xem `runs\...\spots.png`. Điểm nhặt phải nằm gần giữa mỗi ô ảnh.

| Hiện tượng | Chỗ sửa |
|---|---|
| Không tìm thấy cửa sổ | `WINDOW_PROCESS` trong `phone.py`: tên chương trình (không có `.exe`) sở hữu cửa sổ. Phone Link là `YourPhoneAppProxyHost`, scrcpy là `scrcpy` |
| "Tỉ lệ lạ" | Màn hình có tỉ lệ khác. Trong `shot()`, cắt phần game và đặt vào đúng khung x 13–573, y 65–1265 của ảnh 586 x 1278; trong `tap()`, đổi ngược lại. Bỏ kiểm tra tỉ lệ cũ sau khi làm xong |
| `other` dù đang ở đúng màn hình | Cắt lại `mark_*.png` từ `check.png` và chỉnh ô tìm trong `MARKS` |
| Nút bấm lệch | `MINIMAP`, `BACK` trong `phone.py` |
| Vị trí camera sai hoặc không có | `X0`, `Y0`, `CELL` và ngưỡng màu trong `portal_icons()` |
| Có cây mà điểm thấp | Cắt lại `plant_*.png` (khoảng 40 x 30 px, chỉ lấy phần quả/củ), rồi đặt `SURE` nằm giữa điểm của cây thật và của ảnh không có cây |

Nếu màn hình dài hơn hoặc ngắn hơn, giao diện game có thể xếp lại chứ không chỉ co giãn. Khi đó phải đo lại từng nút.

Với scrcpy hoặc giả lập, `PrintWindow` có thể trả về ảnh đen. Khi đó hãy đổi `shot()` và `tap()` sang ADB (`adb exec-out screencap -p`, `adb shell input tap x y`) và vẫn giữ hệ tọa độ 586 x 1278. Cách này cũng không chiếm chuột.

## Đã thử và chưa thử

- Đã thử thật: 7 lần nhặt có xác nhận trong game; lượt chạy trọn vẹn dài nhất là 7 phút. Các lần này dùng bản gốc trước khi đóng gói. Bản đóng gói này cho kết quả nhận diện giống hệt trên 67 ảnh chụp và đạt bài thử giả lập, nhưng **chưa chạy trên điện thoại thật**.
- Chưa thử thật: bị kéo vào trận đánh, phím F8, chạy quá 7 phút, điện thoại khác, ngôn ngữ khác.
- Một lần bấm vào cây bị trượt thì script chờ 25 giây rồi bỏ qua điểm đó khoảng 4 phút.

## Thêm nguyên liệu hoặc vùng khác

`https://www.purrwikimania.com/assets/gathermap.json` có dữ liệu các vùng khác. Tọa độ trong game = tọa độ trong file + (`ox`, `oy`) của vùng đó. Mỗi loại cây mới cần: tọa độ trong file json, ảnh `plant_<tên>.png`, và mục tương ứng trong `NAMES`, `SURE`, `DAILY`. Vùng mới cần thêm danh sách cổng dịch chuyển (mục `l`, loại `p`).
