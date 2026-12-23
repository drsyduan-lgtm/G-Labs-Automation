# Nguồn và thay đổi

Chép từ https://github.com/artemnovitckii/claude-animation-skills, commit e225238a715e5533c0c8f1579eb159a2b849760a (giấy phép MIT, xem LICENSE).

Các skill được nối vào `.claude/skills/` của repo này bằng symlink tương đối.

Khác bản gốc, để chạy được trên Claude Code cloud:

- `kit/setup.sh`: dùng Chromium có sẵn ở `/opt/pw-browsers/chromium`; lấy GSAP từ npm khi cdnjs bị chặn.
- `skills/stick-figure/engine/tools/render.js` và `skills/zach-d-films/engine/render.mjs`: cũng dùng Chromium đó nếu có.

- `cai-len-may-windows.bat`: file cài một lần bấm cho Windows (không có trong bản gốc).

Phần tải về (node_modules, GSAP, giọng đọc) không nằm trong git. Cài lại trên máy mới hoặc phiên mới:

    bash claude-animation-skills/kit/setup.sh          # phần lõi
    bash claude-animation-skills/kit/setup.sh --voice  # thêm giọng đọc, khoảng 1,3 GB
