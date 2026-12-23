"""Tạo ảnh cho storyboard qua Webhook của G-Labs (gói MAX, tab Webhook đang bật).

  python tao_anh.py du_an/01-ten-tap [du_an/02-...] [--engine openai|flow] [--tham-chieu thu_muc_anh_style]

API key lấy từ biến môi trường GLABS_API_KEY. Ảnh đã có thì bỏ qua, nên chạy lại chỉ làm phần thiếu.
Muốn làm lại một cảnh: xóa ảnh của cảnh đó rồi chạy lại.
"""
import argparse
import base64
import json
import os
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


class GLabs:
    def __init__(self, address, key, engine, wait):
        self.address, self.key, self.engine, self.wait = address.rstrip("/"), key, engine, wait

    def call(self, path, body=None):
        request = urllib.request.Request(self.address + path, headers={"X-API-Key": self.key,
                                                                       "Content-Type": "application/json"},
                                         data=None if body is None else json.dumps(body).encode())
        try:
            with urllib.request.urlopen(request, timeout=120) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"G-Labs trả {e.code}: {e.read()[:300].decode(errors='replace')}") from None

    def image(self, prompt, references):
        body = dict(prompt=prompt, aspect_ratio="9:16", reference_images=[
            "data:image/{};base64,{}".format({"jpg": "jpeg"}.get(p.suffix[1:].lower(), p.suffix[1:].lower()),
                                             base64.b64encode(p.read_bytes()).decode()) for p in references])
        if self.engine == "openai":
            path = "/api/openai/generate"
            body.update(quality="high", prompt_mode="direct")
        else:
            path = "/api/image/generate"
            body.update(model="nano_banana_pro")
        task, deadline = self.call(path, body)["task_id"], time.time() + self.wait
        while time.time() < deadline:
            state = self.call("/api/status/" + task)
            if state["status"] == "completed":
                with urllib.request.urlopen(state["results"][0], timeout=120) as r:
                    return r.read()
            if state["status"] == "failed":
                raise RuntimeError(state.get("error") or "không rõ lỗi")
            time.sleep(4)
        raise RuntimeError(f"quá {self.wait} giây chưa xong")


def suffix(data):
    return ".png" if data[:4] == b"\x89PNG" else ".webp" if data[8:12] == b"WEBP" else ".jpg"


def episode(folder, api, styles, workers):
    board = json.loads((folder / "STORYBOARD.json").read_text("utf-8"))
    out = folder / "anh"
    out.mkdir(exist_ok=True)
    have = lambda sid: next((p for p in out.glob(sid + ".*") if p.suffix != ".tam"), None)
    first = {}  # cảnh đầu tiên có nhân vật ở vai chính dùng làm chuẩn gương mặt cho các cảnh sau
    for s in board["shots"]:
        if s["character_ids"]:
            first.setdefault(s["character_ids"][0], s["id"])

    def make(shot):
        if have(shot["id"]):
            return None
        faces = [(c, have(first[c])) for c in shot["character_ids"] if c in first and first[c] != shot["id"]]
        faces = [(c, p) for c, p in faces if p]
        looks = {c["id"]: c["appearance"] for c in board["characters"]}
        prompt = shot["prompt"]
        if faces or styles:
            notes = [f"reference image {i} shows this person: {looks[c]}; keep the same face, age and clothes"
                     for i, (c, _) in enumerate(faces, 1)]
            if styles:
                notes.append("the remaining reference images show painting style only, never copy their people or objects")
            prompt += " References: " + "; ".join(notes) + ". Draw a new composition."
        try:
            data = api.image(prompt, ([p for _, p in faces] + styles)[:5])
        except Exception as e:
            return f"{folder.name} {shot['id']}: {e}"
        temporary = out / (shot["id"] + ".tam")
        temporary.write_bytes(data)
        temporary.rename(out / (shot["id"] + suffix(data)))
        print(folder.name, shot["id"], "xong", flush=True)
        return None

    errors = []
    lead = [s for s in board["shots"] if s["id"] in first.values()]
    rest = [s for s in board["shots"] if s not in lead]
    with ThreadPoolExecutor(workers) as pool:
        for group in (lead, rest):
            errors += [e for e in pool.map(make, group) if e]
    return errors


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("episodes", nargs="+", type=Path)
    ap.add_argument("--engine", choices=["openai", "flow"], default="openai")
    ap.add_argument("--dia-chi", default="http://127.0.0.1:8765")
    ap.add_argument("--tham-chieu", type=Path)
    ap.add_argument("--song-song", type=int, default=3)
    ap.add_argument("--cho", type=int, default=900, help="giây chờ tối đa mỗi ảnh")
    a = ap.parse_args()
    key = os.environ.get("GLABS_API_KEY")
    if not key:
        raise SystemExit("Chưa đặt GLABS_API_KEY (xem tab Webhook trong G-Labs).")
    api = GLabs(a.dia_chi, key, a.engine, a.cho)
    try:
        api.call("/api/tasks")
    except (RuntimeError, OSError) as e:
        raise SystemExit(f"Không gọi được G-Labs ở {a.dia_chi}: {e}")
    styles = sorted(p for p in a.tham_chieu.iterdir() if p.suffix.lower() in {".png", ".jpg"})[:2] if a.tham_chieu else []
    errors = []
    for folder in a.episodes:
        errors += episode(folder, api, styles, a.song_song)
    if errors:
        raise SystemExit("Còn thiếu, chạy lại để làm tiếp:\n" + "\n".join(errors))


if __name__ == "__main__":
    main()
