# Story Studio bản tiếng Việt

Bộ cài và phần bổ sung giọng Việt cho [konlu/story-studio](https://github.com/konlu/story-studio).

**Cài trên Windows:** tải thư mục này về, bấm đúp `cai-dat.bat` (cần có Git). Script tạo `StoryStudio` trong
thư mục người dùng, cài skill vào `.claude\skills\story-studio` và tải các thư viện cần thiết.

**Làm video:** mở Claude Code trong thư mục `StoryStudio` và gõ, ví dụ:

> Dùng story-studio làm video về … Giọng đọc và mốc thời gian lấy bằng giong_viet.py, xuất MP4 9:16.

Bộ nhận dạng giọng nói gốc (SenseVoice) không hỗ trợ tiếng Việt, nên bước này dùng `giong_viet.py`. Lần chạy đầu
tải hai mô hình từ GitHub. Có sẵn file giọng đọc thì thêm `--audio giong.mp3`.

**Làm hàng loạt:**

1. `dung_tap.py` đọc file nguồn (lời, cảnh, nhân vật, bối cảnh, nguồn tham khảo) rồi xuất cho mỗi tập: giọng, SRT,
   storyboard có mốc thời gian, `PROMPT_GLABS.txt` (mỗi dòng một cảnh) và bảng kiểm chứng.
2. Mở G-Labs, bật tab Webhook (cần gói MAX), bấm đúp `lam-video.bat`. Script tạo ảnh, mở bảng để soát, hỏi lại rồi
   mới ghép MP4. Thêm `-Engine flow` để dùng Nano Banana Pro, `-JianYing` để xuất bản nháp JianYing.
3. Không có gói MAX: nhập `PROMPT_GLABS.txt` vào G-Labs, chọn 9:16, lưu ảnh vào `anh` của tập theo tên
   `S001.png`, `S002.png`…, rồi chạy `ghep_video.py`.

File nguồn mỗi tập:

```
### 01-ma-tap | Tên | Kiểu mở đầu | Câu hỏi chính
= bối cảnh chung (tiếng Anh)
@id: ngoại hình nhân vật
Lời đọc của một cảnh.
> việc diễn ra | cỡ cảnh, góc máy | id nhân vật | mô tả cảnh tiếng Anh
~ bối cảnh riêng của cảnh này, nếu khác bối cảnh chung
$ mã nguồn | ghi chú
```

Cạnh file nguồn cần `nguon.json` (mã nguồn → `name`, `url`, `opened`) và `cach_doc.json` (tên nước ngoài → cách đọc).

**Giấy phép:** story-studio theo CC BY-NC-SA 4.0, cấm mục đích thương mại. Mô hình giọng có giấy phép riêng,
xem `MODEL_CARD` trong thư mục mô hình.
