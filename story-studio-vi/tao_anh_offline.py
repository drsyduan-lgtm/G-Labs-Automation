"""Tạo ảnh cho storyboard ngay trên máy bằng FLUX.2 klein 4B (Apache 2.0), không cần API.

  python tao_anh_offline.py THU_MUC_MODEL du_an/01-... [du_an/02-...] [--canh S001,S005] [--seed 7]

Ảnh đã có thì bỏ qua. Làm lại một cảnh: xóa ảnh cảnh đó, chạy lại với --seed khác,
hoặc ghi mô tả mới vào <tập>/sua_prompt.json dạng {"S004": "mô tả cảnh"}.
"""
import argparse
import gc
import hashlib
import json
import time
from pathlib import Path

import torch
from diffusers import Flux2KleinPipeline

TYPE = torch.bfloat16


def wording(shot, fixes):
    """Mô hình này không có prompt phủ định, nên đưa style lên trước và bỏ danh sách cấm."""
    body, _, rest = shot["prompt"].partition(" Style: ")
    body = fixes.get(shot["id"], body)
    style = rest.partition(". Avoid:")[0]
    return f"A {style}. {body} The painting has no writing, lettering or signature anywhere."


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("model", type=Path)
    ap.add_argument("episodes", nargs="+", type=Path)
    ap.add_argument("--canh", default="")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--size", default="576x1024")
    ap.add_argument("--steps", type=int, default=4)
    a = ap.parse_args()
    width, height = map(int, a.size.split("x"))
    wanted = set(filter(None, a.canh.split(",")))
    cache = a.model.parent / "prompt_cache"
    cache.mkdir(exist_ok=True)
    jobs = []
    for folder in filter(Path.is_dir, a.episodes):
        note = folder / "sua_prompt.json"
        fixes = json.loads(note.read_text("utf-8")) if note.exists() else {}
        (folder / "anh").mkdir(exist_ok=True)
        for shot in json.loads((folder / "STORYBOARD.json").read_text("utf-8"))["shots"]:
            if (not wanted or shot["id"] in wanted) and not list((folder / "anh").glob(shot["id"] + ".*")):
                text = wording(shot, fixes)
                jobs.append((folder / "anh" / (shot["id"] + ".png"), text,
                             cache / (hashlib.sha256(text.encode()).hexdigest()[:20] + ".pt")))
    print(len(jobs), "ảnh cần làm", flush=True)
    todo = [j for j in jobs if not j[2].exists()]
    if todo:
        reader = Flux2KleinPipeline.from_pretrained(a.model, transformer=None, vae=None, torch_dtype=TYPE)
        with torch.inference_mode():
            for _, text, saved in todo:
                torch.save(reader.encode_prompt(prompt=text, device="cpu")[0].clone(), saved)
        del reader
        gc.collect()
        print("Đọc xong prompt", flush=True)
    painter = Flux2KleinPipeline.from_pretrained(a.model, text_encoder=None, tokenizer=None, torch_dtype=TYPE)
    painter.set_progress_bar_config(disable=True)
    for target, _, saved in jobs:
        began = time.time()
        with torch.inference_mode():
            image = painter(prompt_embeds=torch.load(saved), width=width, height=height, guidance_scale=1.0,
                            num_inference_steps=a.steps, generator=torch.Generator().manual_seed(a.seed)).images[0]
        image.save(target)
        print(target.parent.parent.name, target.stem, f"{time.time() - began:.0f}s", flush=True)


if __name__ == "__main__":
    main()
