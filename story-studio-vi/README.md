# Story Studio bản tiếng Việt

Bộ cài và phần bổ sung giọng Việt cho [konlu/story-studio](https://github.com/konlu/story-studio).

**Cài trên Windows:** tải thư mục này về, bấm đúp `cai-dat.bat` (cần có Git). Script tạo `StoryStudio` trong
thư mục người dùng, cài skill vào `.claude\skills\story-studio` và tải các thư viện cần thiết.

**Làm video:** mở Claude Code trong thư mục `StoryStudio` và gõ, ví dụ:

> Dùng story-studio làm video về … Giọng đọc và mốc thời gian lấy bằng giong_viet.py, xuất MP4 9:16.

Bộ nhận dạng giọng nói gốc (SenseVoice) không hỗ trợ tiếng Việt, nên bước này dùng `giong_viet.py`. Lần chạy đầu
tải hai mô hình từ GitHub. Có sẵn file giọng đọc thì thêm `--audio giong.mp3`.

**Ảnh:** story-studio không tự tạo ảnh. Đưa prompt từ bảng phân cảnh vào G-Labs Automation để tạo.

**Giấy phép:** story-studio theo CC BY-NC-SA 4.0, cấm mục đích thương mại. Mô hình giọng có giấy phép riêng,
xem `MODEL_CARD` trong thư mục mô hình.
