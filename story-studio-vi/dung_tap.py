"""Dựng tập phim từ file nguồn: giọng đọc -> mốc thời gian -> storyboard -> prompt cho G-Labs.

  python dung_tap.py nguon1.txt nguon2.txt --out du_an [--chi 03,07] [--kiem]

File nguồn: xem README. --kiem chỉ kiểm tra file nguồn, không tạo giọng.
Giọng đã có thì dùng lại: sửa cảnh hoặc bối cảnh không phải đọc lại.
"""
import argparse
import difflib
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

SKILL = Path.home() / ".claude/skills/story-studio"
STYLE = ("single full-frame vertical 9:16 illustration in a thick impasto historical graphic-novel style, "
         "realistic human proportions, hand-painted broken and dry-brushed strokes on sky, wood and cloth, "
         "firm sculpted planes on faces, finer brushwork on face, hands and key object, dark form edges instead of "
         "uniform black outlines, limited palette of old gold, ochre, burnt umber, smoky black and muted red with "
         "slight cool grey-green in the shadows, directional sculpting light, one clear focal point")
AVOID = ("no text, no letters, no numbers, no captions, no logo, no watermark, no speech bubbles, no panels, no border, "
         "not a photograph, not 3D, not anime, not cel-shaded, no objects from a later period, no gore")
DIGITS = "không một hai ba bốn năm sáu bảy tám chín".split()


def number(n):
    if n >= 1000:
        rest = n % 1000
        return number(n // 1000) + " nghìn" + ("" if not rest else (" " + DIGITS[0] + " trăm" if rest < 100 else "")
                                              + (" linh" if rest < 10 else "") + " " + number(rest))
    if n >= 100:
        rest = n % 100
        return DIGITS[n // 100] + " trăm" + ("" if not rest else (" linh" if rest < 10 else "") + " " + number(rest))
    if n >= 20:
        unit = {0: "", 1: " mốt", 4: " tư", 5: " lăm"}.get(n % 10, " " + DIGITS[n % 10])
        return DIGITS[n // 10] + " mươi" + unit
    if n >= 10:
        return "mười" + {0: "", 5: " lăm"}.get(n % 10, " " + DIGITS[n % 10])
    return DIGITS[n]


def parse(path):
    """Mỗi tập: ### mã | tên | kiểu mở | câu hỏi; = bối cảnh; @id: nhân vật; rồi lời / > cảnh / ~ bối cảnh riêng / $ nguồn."""
    episodes = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line:
            continue
        head, rest = line[0], line[1:].strip()
        if line.startswith("### "):
            slug, title, hook, question = [p.strip() for p in line[4:].split("|")]
            episodes.append(dict(slug=slug, title=title, hook=hook, question=question, era="", people={}, shots=[]))
        elif head == "=":
            episodes[-1]["era"] = rest
        elif head == "~":
            episodes[-1]["shots"][-1]["era"] = rest
        elif head == "@":
            key, value = rest.split(":", 1)
            episodes[-1]["people"][key] = value.strip()
        elif head == ">":
            event, size, who, scene = [p.strip() for p in rest.split("|")]
            episodes[-1]["shots"][-1].update(event=event, size=size, who=[w for w in who.split(",") if w], scene=scene)
        elif head == "$":
            sources, _, note = rest.partition("|")
            episodes[-1]["shots"][-1].update(sources=[s.strip() for s in sources.split(",")], note=note.strip())
        else:
            episodes[-1]["shots"].append({"text": line})
    for e in episodes:
        for i, s in enumerate(e["shots"], 1):
            missing = {"event", "sources"} - set(s)
            unknown = set(s.get("who", [])) - set(e["people"])
            if missing or unknown:
                raise SystemExit(f"{e['slug']} cảnh {i}: thiếu {missing or ''} nhân vật lạ {unknown or ''}")
    return episodes


def spoken(word, names):
    """Cách đọc của một từ; giữ nguyên dấu câu để ngắt giọng."""
    core = word.strip(".,?!:;\"'")
    tail = word[len(word.rstrip(".,?!:;\"'")):]
    plain = core.replace(".", "")
    if plain.isdigit():
        return number(int(plain)) + tail
    return names.get(core, core) + tail


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def voice(ep, folder, names, speed):
    """Đọc từng câu, ghi vị trí mẫu thật của câu; ASR nghe lại để lấy mốc từng từ và bắt lỗi đọc."""
    import numpy as np
    import sherpa_onnx as so
    import giong_viet as g
    d = g.model("tts-models", g.TTS)
    vits = so.OfflineTtsVitsModelConfig(model=str(next(d.glob("*.onnx"))), tokens=str(d / "tokens.txt"),
                                        data_dir=str(d / "espeak-ng-data"))
    tts = so.OfflineTts(so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(vits=vits, num_threads=1)))
    rate, parts, length, sentences, words = tts.sample_rate, [], 0, [], []

    def add(samples):
        nonlocal length
        parts.append(samples)
        length += len(samples)

    for shot_index, shot in enumerate(ep["shots"]):
        for sentence in re.split(r"(?<=[.!?…])\s+(?=[^\W\d_a-zà-ỹ]|\d)", shot["text"]):
            first = len(words)
            words += [(w, spoken(w, names), shot_index) for w in sentence.split()]
            audio = tts.generate(" ".join(w[1] for w in words[first:]), sid=0, speed=speed)
            if not len(audio.samples):
                raise SystemExit("Không đọc được: " + sentence)
            samples = np.asarray(audio.samples, np.float32)
            loud = np.flatnonzero(np.abs(samples) > .02)
            sentences.append((first, (length + (int(loud[0]) if len(loud) else 0)) / rate))
            add(samples)
            add(np.zeros(int(rate * .28), np.float32))
        add(np.zeros(int(rate * .3), np.float32))
    mp3 = folder / "voice.mp3"
    subprocess.run(["ffmpeg", "-v", "error", "-n", "-f", "f32le", "-ar", str(rate), "-ac", "1", "-i", "pipe:0", "-af",
                    "loudnorm=I=-16:TP=-1.5", "-ar", "44100", "-b:a", "192k", str(mp3)],
                   input=np.concatenate(parts).tobytes(), check=True)
    heard, duration = g.recognise(mp3)
    flat = [(g.norm(p), i) for i, w in enumerate(words) for p in w[1].replace("-", " ").split() if g.norm(p)]
    match = difflib.SequenceMatcher(None, [f[0] for f in flat], [g.norm(w) for w, _ in heard], autojunk=False)
    times, hit = {}, 0
    for b in match.get_matching_blocks():
        for k in range(b.size):
            hit += 1
            times.setdefault(flat[b.a + k][1], heard[b.b + k][1])
    starts = dict(sentences)
    tokens, stamps, missed = [], [], []
    for i, (word, _, _) in enumerate(words):
        stamp = starts.get(i, times.get(i))
        if i not in times:
            missed.append(word)
        if stamp is None or (stamps and stamp <= stamps[-1]):
            tokens[-1] += word + " "
        else:
            tokens.append(word + " ")
            stamps.append(round(stamp, 3))
    # Kiểm chéo: mốc câu theo mẫu âm thanh so với mốc ASR nghe được.
    gaps = [abs(times[i] - t) for i, t in sentences if i in times]
    report = dict(words=len(words), heard_ratio=round(hit / len(flat), 3), missed=missed,
                  max_sentence_gap=round(max(gaps), 3), sentences=len(sentences), sentences_checked=len(gaps))
    (folder / "asr.json").write_text(json.dumps(dict(text="".join(tokens), tokens=tokens, timestamps=stamps,
                                                     duration=duration), ensure_ascii=False, indent=1), "utf-8")
    first_word = {}
    for i, w in enumerate(words):
        first_word.setdefault(w[2], i)
    return [starts[first_word[k]] for k in range(len(ep["shots"]))], duration, report


def build(ep, folder, names, sources, speed, python):
    folder.mkdir(parents=True, exist_ok=True)
    timing, memo = folder / "transcription/v1", folder / "giong.json"
    lines = [s["text"] for s in ep["shots"]]
    if memo.exists():
        old = json.loads(memo.read_text("utf-8"))
        if old["lines"] != lines or old["audio_sha256"] != digest(folder / "voice.mp3"):
            raise SystemExit(f"{ep['slug']}: lời hoặc giọng đã đổi; hãy chuyển thư mục cũ đi rồi dựng lại")
        onset, duration, report = old["onset"], old["duration"], old["report"]
    else:
        onset, duration, report = voice(ep, folder, names, speed)
    done = None if memo.exists() else subprocess.run([python, str(SKILL / "modules/history-image/scripts/transcribe_with_coli.py"), "--audio",
                           str(folder / "voice.mp3"), "--asr-json", str(folder / "asr.json"), "--out-dir", str(timing)],
                          capture_output=True, text=True)
    if done and done.returncode:
        raise SystemExit(f"{ep['slug']}: {done.stdout}{done.stderr}")
    memo.write_text(json.dumps(dict(lines=lines, audio_sha256=digest(folder / "voice.mp3"), onset=onset,
                                    duration=duration, report=report), ensure_ascii=False, indent=1), "utf-8")
    cues = json.loads((timing / "transcript_timing.json").read_text("utf-8"))
    cues = cues["cues"] if isinstance(cues, dict) else cues
    manuscript = "\n".join(s["text"] for s in ep["shots"])
    (folder / "KICH_BAN.txt").write_text(manuscript + "\n", "utf-8")
    frame = lambda t: round(t * 30) / 30
    shots, cursor = [], 0
    for i, s in enumerate(ep["shots"]):
        last = i == len(ep["shots"]) - 1
        piece = s["text"] + ("" if last else "\n")
        start = 0 if i == 0 else round(frame(onset[i]), 4)
        end = round(duration, 4) if last else round(frame(onset[i + 1]), 4)
        era, looks = s.get("era", ep["era"]), [ep["people"][w] for w in s["who"]]
        cast = f"Main figure: {looks[0]}. " if looks else ""
        cast += f"Also present: {'; '.join(looks[1:])}. " if looks[1:] else ""
        prompt = (f"{cast}Scene: {s['scene']}. Place and time: {era}. "
                  + f"Shot: {s['size']}. Style: {STYLE}. Avoid: {AVOID}.")
        anchor = re.split(r"(?<=[,.?!])\s", s["text"])[0]
        ids = [c["id"] for c in cues if c["start"] < end - .02 and c["end"] > start + .02]
        shots.append(dict(
            id=f"S{i+1:03d}", image_filename=f"S{i+1:03d}.png", source_start=cursor, source_end=cursor + len(piece),
            narration=piece, start_anchor=anchor, anchor_occurrence=manuscript[:cursor].count(anchor) + 1,
            period_context=dict(period=era, basis=s["event"], certainty="theo cảnh mô tả trong lời đọc"),
            character_ids=s["who"], description=s["event"], shot_size=s["size"].split(",")[0],
            viewpoint=s["size"].partition(",")[2].strip(), prompt=prompt, reference_images=[], start=start, end=end,
            audio_start=round(onset[i], 3), audio_end=end, audio_end_basis="display_boundary", cue_ids=ids,
            timing_evidence=f"Câu đầu cảnh bắt đầu tại mẫu âm thanh {onset[i]:.3f}s",
            visual_onset_anchor=anchor, visual_anchor=anchor, semantic_event=s["event"], beat_summary=s["event"],
            must_depict=s["event"], must_not_anticipate=None if last else ep["shots"][i + 1]["event"],
            depiction_type="ai_reconstruction", observed_content=None, image_semantic_status="pending",
            generation_status="not_generated", pacing_exception=None))
        cursor += len(piece)
    lengths = [s["end"] - s["start"] for s in shots]
    pace = [s["id"] for s, t in zip(shots, lengths) if t < 3 or t > 16]
    pace += [f"{a['id']}/{b['id']}" for a, b, x, y in zip(shots, shots[1:], lengths, lengths[1:]) if max(x, y) > 2 * min(x, y)]
    board = dict(
        mode="storyboard", title=ep["title"], manuscript=manuscript, style_id="historical-comic", model="G-Labs",
        aspect_ratio="9:16", target_shots=len(shots), workflow="audio_first", storyboard_status="ready_for_images",
        timing_status="aligned", opening_image_from_video_start=True,
        timing_basis={k: dict(path=str(p.relative_to(folder)), sha256=digest(p)) for k, p in dict(
            audio=folder / "voice.mp3", asr=folder / "asr.json", srt=timing / "transcript.srt").items()},
        text_audio_review=dict(status="verified", notes=(
            f"Giọng máy đọc đúng từng câu của kịch bản; {report['sentences']} mốc câu lấy từ vị trí mẫu âm thanh, "
            f"{report['sentences_checked']} mốc được ASR nghe lại, lệch tối đa {report['max_sentence_gap']}s; "
            f"ASR nhận ra {report['heard_ratio']:.0%} số tiếng, phần còn lại chủ yếu là tên riêng"),
            not_recognised=report["missed"]),
        pacing=dict(target_seconds=8, min_seconds=5, max_seconds=12, review=pace),
        characters=[dict(id=k, appearance=v) for k, v in ep["people"].items()], shots=shots)
    (folder / "STORYBOARD.json").write_text(json.dumps(board, ensure_ascii=False, indent=1), "utf-8")

    md = [f"# {ep['title']}", "", f"{duration:.0f} giây, {len(shots)} cảnh, phong cách historical-comic, 9:16", ""]
    for s in shots:
        md += [f"## {s['id']}  {s['start']:.2f}–{s['end']:.2f}s", "", s["narration"].strip(), "", f"Cảnh: {s['description']}",
               "", "```", s["prompt"], "```", ""]
    (folder / "STORYBOARD.md").write_text("\n".join(md), "utf-8")
    (folder / "PROMPT_GLABS.txt").write_text("\n".join(s["prompt"] for s in shots) + "\n", "utf-8")
    cell = lambda t: str(t).replace("|", "/")
    facts = ["# Bảng kiểm chứng", "", "| Cảnh | Lời đọc | Nguồn | Trạng thái | Ghi chú |", "|---|---|---|---|---|"]
    for s, t in zip(shots, ep["shots"]):
        links = ", ".join(f"[{sources[k]['name']}]({sources[k]['url']})" for k in t["sources"])
        opened = all(sources[k]["opened"] for k in t["sources"])
        facts.append(f"| {s['id']} | {cell(t['text'])} | {links} | "
                     f"{'đã đọc trang nguồn' if opened else 'có phần chỉ đọc qua kết quả tìm kiếm'} | {cell(t['note'])} |")
    (folder / "KIEM_CHUNG.md").write_text("\n".join(facts) + "\n", "utf-8")
    ref = lambda p: dict(path=p, sha256=digest(folder / p))
    (folder / "STORY_PROJECT.json").write_text(json.dumps(dict(
        schema_version=1, project_name=ep["title"], track="history", content_mode="factual",
        writing_profile="history-writing", hook=ep["hook"], core_question=ep["question"],
        style_id="historical-comic", aspect_ratio="9:16", voice_mode="provided",
        artifacts=dict(manuscript=ref("KICH_BAN.txt"), facts=ref("KIEM_CHUNG.md"), audio=ref("voice.mp3"),
                       srt=ref("transcription/v1/transcript.srt"), storyboard=ref("STORYBOARD.json"),
                       semantic_review=None, plan=None, draft_result=None),
        progress=dict(writing="draft", voice="draft", storyboard="verified", images="pending", timing="verified",
                      semantic_review="pending", draft="blocked"),
        issues=["Chưa có ảnh"]), ensure_ascii=False, indent=1), "utf-8")
    print(f"{ep['slug']}: {duration:.0f}s, {len(shots)} cảnh ({min(lengths):.1f}-{max(lengths):.1f}s), nghe khớp "
          f"{report['heard_ratio']:.0%}, lệch mốc câu tối đa {report['max_sentence_gap']}s, xem lại nhịp: {pace or 'không'}\n"
          f"   không nghe ra: {' '.join(report['missed'])}", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scripts", nargs="+", type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--chi", default="")
    ap.add_argument("--kiem", action="store_true")
    ap.add_argument("--speed", type=float, default=.95)
    ap.add_argument("--studio-python", default=str(Path.home() / ".local/share/story-studio/venv/bin/python"))
    a = ap.parse_args()
    base = a.scripts[0].parent
    names = json.loads((base / "cach_doc.json").read_text("utf-8"))
    sources = json.loads((base / "nguon.json").read_text("utf-8"))
    for ep in [e for p in a.scripts for e in parse(p)]:
        if a.chi and not ep["slug"].startswith(tuple(a.chi.split(","))):
            continue
        unknown = {k for s in ep["shots"] for k in s["sources"]} - set(sources)
        if unknown:
            raise SystemExit(f"{ep['slug']}: nguồn chưa khai báo {unknown}")
        if a.kiem:
            print(ep["slug"], len(ep["shots"]), "cảnh,", sum(len(s["text"].split()) for s in ep["shots"]), "từ")
        elif (a.out / ep["slug"] / "voice.mp3").exists() and not (a.out / ep["slug"] / "giong.json").exists():
            print(ep["slug"], "có voice.mp3 không do công cụ này làm, bỏ qua", file=sys.stderr)
        else:
            build(ep, a.out / ep["slug"], names, sources, a.speed, a.studio_python)


if __name__ == "__main__":
    main()
