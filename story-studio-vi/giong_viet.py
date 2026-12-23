"""Giọng đọc tiếng Việt offline + mốc thời gian thật cho story-studio.

  python giong_viet.py --text kichban.txt --out du_an/voice            (tự đọc)
  python giong_viet.py --text kichban.txt --audio giong.mp3 --out ...  (giọng có sẵn)

Xuất voice.mp3 và asr.json (dùng với transcribe_with_coli.py --asr-json).
"""
import argparse
import difflib
import json
import re
import shutil
import subprocess
import tarfile
import unicodedata
import urllib.request
from pathlib import Path

import numpy as np
import sherpa_onnx as so

BASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download/"
TTS = "vits-piper-vi_VN-vais1000-medium"
ASR = "sherpa-onnx-zipformer-vi-int8-2025-04-20"
MODELS = Path(__file__).resolve().parent / "models"
SR = 16000


def model(kind, name):
    folder = MODELS / name
    if not folder.is_dir():
        MODELS.mkdir(exist_ok=True)
        archive = MODELS / (name + ".tar.bz2")
        print("Tải mô hình", name, flush=True)
        with urllib.request.urlopen(f"{BASE}{kind}/{name}.tar.bz2") as r, archive.open("wb") as f:
            shutil.copyfileobj(r, f)
        staging = MODELS / (name + ".part")
        with tarfile.open(archive) as t:
            t.extractall(staging, filter="data")
        (staging / name).rename(folder)
        staging.rmdir()
        archive.unlink()
    return folder


def speak(text, dest, speed):
    d = model("tts-models", TTS)
    vits = so.OfflineTtsVitsModelConfig(model=str(next(d.glob("*.onnx"))),
                                        tokens=str(d / "tokens.txt"), data_dir=str(d / "espeak-ng-data"))
    tts = so.OfflineTts(so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(vits=vits, num_threads=4)))
    parts, rate = [], tts.sample_rate
    for para in filter(None, (p.strip() for p in text.splitlines())):
        for sentence in re.split(r"(?<=[.!?…])\s+", para):
            audio = tts.generate(sentence, sid=0, speed=speed)
            if not len(audio.samples):
                raise SystemExit("Không đọc được câu: " + sentence)
            parts += [np.asarray(audio.samples, np.float32), np.zeros(int(rate * .3), np.float32)]
        parts.append(np.zeros(int(rate * .35), np.float32))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(rate), "-ac", "1", "-i", "pipe:0",
                    "-af", "loudnorm=I=-16:TP=-1.5", "-ar", "44100", "-b:a", "192k", str(dest)],
                   input=np.concatenate(parts).tobytes(), check=True)


def chunks(x):
    """Cắt ở chỗ lặng nhất trong khoảng 12-22 giây để không chém ngang từ."""
    pos, hop = 0, SR // 50
    while len(x) - pos > 22 * SR:
        window = x[pos + 12 * SR: pos + 22 * SR]
        energy = np.abs(window[:len(window) // hop * hop]).reshape(-1, hop).mean(1)
        energy = np.convolve(energy, np.ones(9) / 9, "same")
        cut = pos + 12 * SR + int(energy.argmin()) * hop
        yield pos, x[pos:cut]
        pos = cut
    yield pos, x[pos:]


def recognise(audio):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(audio), "-ar", str(SR), "-ac", "1", "-f", "f32le", "-"],
                         check=True, stdout=subprocess.PIPE).stdout
    x = np.frombuffer(raw, np.float32)
    d = model("asr-models", ASR)
    part = lambda n: str(next(d.glob(n + "*.onnx")))
    rec = so.OfflineRecognizer.from_transducer(encoder=part("encoder"), decoder=part("decoder"),
                                               joiner=part("joiner"), tokens=str(d / "tokens.txt"), num_threads=4)
    words = []
    for offset, piece in chunks(x):
        stream = rec.create_stream()
        stream.accept_waveform(SR, piece)
        rec.decode_stream(stream)
        first = True
        for token, t in zip(stream.result.tokens, stream.result.timestamps):
            if token.startswith((" ", "▁")) or first:
                words.append([token.strip(" ▁"), offset / SR + t])
            else:
                words[-1][0] += token
            first = False
    return words, len(x) / SR


def norm(word):
    return re.sub(r"[^\w]", "", unicodedata.normalize("NFC", word)).lower()


def align(text, heard):
    """Gắn mốc đo được vào chữ kịch bản; từ không khớp nhập vào từ trước, không nội suy."""
    script = text.split()
    match = difflib.SequenceMatcher(None, [norm(w) for w in script], [norm(w) for w, _ in heard], autojunk=False)
    times = {b.a + k: heard[b.b + k][1] for b in match.get_matching_blocks() for k in range(b.size)}
    if not times:
        raise SystemExit("Âm thanh không khớp kịch bản.")
    tokens, stamps, missed = [], [], []
    for i, word in enumerate(script):
        if i in times:
            tokens.append(word + " ")
            stamps.append(round(times[i], 3))
        else:
            missed.append(word)
            if tokens:
                tokens[-1] += word + " "
            else:
                tokens, stamps = [word + " "], [round(heard[0][1], 3)]
    return tokens, stamps, missed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--text", required=True, type=Path)
    ap.add_argument("--audio", type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--speed", type=float, default=0.92)
    a = ap.parse_args()
    text = a.text.read_text(encoding="utf-8-sig")
    a.out.mkdir(parents=True, exist_ok=True)
    audio = a.audio or a.out / "voice.mp3"
    if not a.audio:
        if audio.exists():
            raise SystemExit(f"Đã có {audio}; hãy dùng thư mục mới.")
        speak(text, audio, a.speed)
    heard, duration = recognise(audio)
    tokens, stamps, missed = align(text, heard)
    (a.out / "asr.json").write_text(json.dumps(
        {"text": "".join(tokens), "tokens": tokens, "timestamps": stamps, "duration": duration},
        ensure_ascii=False, indent=1), encoding="utf-8")
    total = len(text.split())
    print(f"{audio}: {duration:.1f} giây, khớp {total - len(missed)}/{total} từ")
    if missed:
        print("Cần nghe lại:", ", ".join(missed[:40]))


if __name__ == "__main__":
    main()
