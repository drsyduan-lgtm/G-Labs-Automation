"""Ghép ảnh vào storyboard đã có mốc thời gian: ra MP4, hoặc bản nháp JianYing với --jianying.

  python ghep_video.py du_an/01-ten-tap            (cần du_an/01-ten-tap/anh/S001.png ... )
  python ghep_video.py du_an/01-ten-tap --bang     (chỉ xuất bảng ảnh + lời để soát, không dựng)

Thiếu ảnh nào sẽ báo đúng cảnh đó và dừng. Ảnh tải từ G-Labs phải đổi tên theo số cảnh.
"""
import argparse
import html
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

SKILL = Path.home() / ".claude/skills/story-studio"


def picture(folder, shot_id):
    found = [p for p in folder.glob(shot_id + ".*") if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}]
    if len(found) > 1:
        raise SystemExit(f"{shot_id} có nhiều ảnh: {[p.name for p in found]}")
    return found[0].resolve() if found else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("episode", type=Path)
    ap.add_argument("--anh", type=Path, help="thư mục ảnh, mặc định <tập>/anh")
    ap.add_argument("--jianying", action="store_true")
    ap.add_argument("--bang", action="store_true")
    ap.add_argument("--size", default="1080x1920")
    a = ap.parse_args()
    board = json.loads((a.episode / "STORYBOARD.json").read_text("utf-8"))
    folder = a.anh or a.episode / "anh"
    images = {s["id"]: picture(folder, s["id"]) for s in board["shots"]}
    missing = [k for k, v in images.items() if not v]
    if missing:
        raise SystemExit(f"Thiếu ảnh trong {folder}: {', '.join(missing)}")
    out = a.episode / "edit" / datetime.now().strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    rows = "".join(f"<figure><img src='{images[s['id']].as_uri()}'><figcaption><b>{s['id']}</b> "
                   f"{html.escape(s['narration'])}<br><i>{html.escape(s['description'])}</i></figcaption></figure>"
                   for s in board["shots"])
    (out / "soat_anh.html").write_text(
        "<!doctype html><meta charset=utf-8><title>Soát ảnh</title><style>body{font:15px sans-serif;display:grid;"
        "grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:16px}figure{margin:0}img{width:100%}</style>"
        + rows, "utf-8")
    print("Bảng soát ảnh:", out / "soat_anh.html")
    if a.bang:
        return
    width, height = map(int, a.size.split("x"))
    # MP3 dài hơn mốc cuối vài chục mili giây; cảnh cuối phải phủ hết tiếng.
    heard = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                  str(a.episode / "voice.mp3")], capture_output=True, text=True, check=True).stdout)
    board["shots"][-1]["end"] = max(board["shots"][-1]["end"], round(heard + .034, 3))
    shots = []
    for i, s in enumerate(board["shots"]):
        seconds = s["end"] - s["start"]
        far = round(1 + min(.0065 * seconds, .16), 4)
        shots.append(dict(id=s["id"], image=str(images[s["id"]]), start=s["start"], end=s["end"],
                          zoom=[1, far] if i % 2 == 0 else [far, 1], cut_punch=seconds >= 5))
    plan = out / "plan.json"
    plan.write_text(json.dumps(dict(width=width, height=height, fps=30, audio=str((a.episode / "voice.mp3").resolve()),
                                    shots=shots), ensure_ascii=False, indent=1), "utf-8")
    tools = SKILL / "modules/render-history-video/scripts"
    subprocess.run([sys.executable, str(tools / "check_pacing.py"), str(plan)])
    command = ([str(tools / "export_jianying.py"), str(plan), "--name", a.episode.resolve().name] if a.jianying
               else [str(tools / "render.py"), str(plan), "--workers", "4"])
    raise SystemExit(subprocess.run([sys.executable, *command]).returncode)


if __name__ == "__main__":
    main()
