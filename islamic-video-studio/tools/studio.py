#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""استودیو — خط تولید ویدیوی آموزشی اسلامی.

زیرفرمان‌ها:
  doctor                 بررسی سلامت ابزارها و فونت‌ها
  slide  <deck.json>     رندر یک اسلاید به PNG
  tts    --text ...      ساخت صدای گویندگی فارسی
  build  <deck.json>     رندر کامل: PNG + صدا + MP4 + SRT
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import arabic_reshaper
from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFont, features

ROOT = Path(__file__).resolve().parent.parent
FONT_DIR = ROOT / "assets" / "fonts"
VOICES = Path(os.environ.get("STUDIO_VOICES", ROOT.parent / ".venv" / "voices"))
THEME = json.loads((ROOT / "tools" / "theme.json").read_text(encoding="utf-8"))

HAS_RAQM = features.check("raqm")
_reshaper = arabic_reshaper.ArabicReshaper(
    configuration={"delete_harakat": False, "support_ligatures": True}
)


# ---------------------------------------------------------------- utilities
def shaped(text: str) -> str:
    """آماده‌سازی متن فارسی برای رسم. اگر Raqm هست، خود Pillow شکل‌دهی می‌کند."""
    if HAS_RAQM:
        return text
    return get_display(_reshaper.reshape(text))


def hx(code: str):
    code = code.lstrip("#")
    return tuple(int(code[i : i + 2], 16) for i in (0, 2, 4))


C = {k: hx(v) for k, v in THEME["colors"].items()}
CANVAS = tuple(THEME["canvas"])
MARGIN = THEME["safe_margin"]


def load_font(role: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / THEME["fonts"][role]), size)


def binaries():
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not (ffmpeg and ffprobe):
        try:
            from static_ffmpeg import run as _run

            a, b = _run.get_or_fetch_platform_executables_else_raise()
            ffmpeg, ffprobe = ffmpeg or a, ffprobe or b
        except Exception:
            pass
    if not ffmpeg:
        try:
            import imageio_ffmpeg

            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            pass
    if not ffmpeg or not ffprobe:
        sys.exit("ffmpeg/ffprobe پیدا نشد. SETUP.md را ببینید.")
    return ffmpeg, ffprobe


def run(cmd, quiet=True, stdin=None):
    proc = subprocess.run(
        [str(c) for c in cmd],
        input=stdin,
        stdout=subprocess.PIPE if quiet else None,
        stderr=subprocess.STDOUT if quiet else None,
        text=True,
    )
    if proc.returncode != 0:
        sys.exit(f"دستور شکست خورد:\n{' '.join(map(str, cmd))}\n{(proc.stdout or '')[-1500:]}")
    return proc.stdout or ""


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def background():
    w, h = CANVAS
    strip = Image.new("RGB", (1, h))
    px = strip.load()
    for y in range(h):
        px[0, y] = mix(C["bg"], C["bg2"], y / max(1, h - 1))
    img = strip.resize((w, h))
    d = ImageDraw.Draw(img)
    # نوار عمودی طلایی سمت راست + خط نازک پایین
    d.rectangle([w - 14, 0, w - 1, h], fill=C["accent"])
    d.rectangle([0, h - 6, w - 14, h - 1], fill=C["line"])
    return img


def wrap(text: str, fnt, max_w: int, draw) -> list:
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if draw.textlength(shaped(trial), font=fnt) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def draw_block(draw, text, fnt, max_w, right_x, top_y, fill, gap=1.55):
    """متن راست‌چین با شکست خط. ارتفاع مصرف‌شده را برمی‌گرداند."""
    lines = wrap(text, fnt, max_w, draw)
    step = int(fnt.size * gap)
    for i, line in enumerate(lines):
        draw.text((right_x, top_y + i * step), shaped(line), font=fnt, fill=fill, anchor="ra")
    return top_y + len(lines) * step


def footer(img, draw, index=None):
    w, h = CANVAS
    fnt = load_font("body", 28)
    label = THEME["watermark"]
    draw.text((MARGIN, h - 74), shaped(label), font=fnt, fill=C["muted"], anchor="la")
    if index is not None:
        draw.text((w - MARGIN - 24, h - 74), shaped(f"{index:02d}"), font=fnt, fill=C["accent"], anchor="ra")


# ------------------------------------------------------------------ scenes
def scene_title(img, draw, sc):
    w, h = CANVAS
    x = w - MARGIN - 24
    y = 300
    kicker = sc.get("kicker", "")
    if kicker:
        f = load_font("body", 38)
        draw.text((x, y - 90), shaped(kicker), font=f, fill=C["accent"], anchor="ra")
    f_title = load_font("display", 112)
    y = draw_block(draw, sc["title"], f_title, int(w * 0.72), x, y, C["ink"], gap=1.5) + 12
    draw.rectangle([x - 210, y + 18, x, y + 26], fill=C["accent"])
    if sc.get("subtitle"):
        draw_block(draw, sc["subtitle"], load_font("body", 52), int(w * 0.66), x, y + 70, C["muted"])


def scene_section(img, draw, sc):
    w, h = CANVAS
    x = w - MARGIN - 24
    f = load_font("display", 240)
    draw.text((x, 300), shaped(sc.get("number", "")), font=f, fill=C["accent"], anchor="ra")
    draw_block(draw, sc["title"], load_font("display", 88), int(w * 0.7), x, 620, C["ink"])


def scene_points(img, draw, sc):
    w, h = CANVAS
    x = w - MARGIN - 24
    y = draw_block(draw, sc["title"], load_font("display", 78), int(w * 0.8), x, 150, C["ink"]) + 60
    f_body = load_font("body", 50)
    for item in sc.get("points", []):
        r = 12
        cx, cy = x - 40, y + 40
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=C["accent2"])
        y = draw_block(draw, item, f_body, int(w * 0.8) - 70, x - 90, y, C["ink"], gap=1.6) + 44
        if y > h - 200:
            break


def scene_quote(img, draw, sc):
    w, h = CANVAS
    x = w - MARGIN - 24
    f = load_font("serif", 74)
    y = draw_block(draw, sc["quote"], f, int(w * 0.78), x, 300, C["ink"], gap=1.7)
    if sc.get("attribution"):
        draw.text(
            (x, y + 40),
            shaped(sc["attribution"]),
            font=load_font("body", 42),
            fill=C["accent"],
            anchor="ra",
        )


def scene_sources(img, draw, sc):
    w, h = CANVAS
    x = w - MARGIN - 24
    draw.text((x, 130), shaped(sc.get("title", "منابع")), font=load_font("display", 66), fill=C["accent"], anchor="ra")
    f = load_font("body", 40)
    y = 250
    for line in sc.get("sources", []):
        y = draw_block(draw, line, f, int(w * 0.82), x, y, C["ink"], gap=1.5) + 22


RENDERERS = {
    "title": scene_title,
    "section": scene_section,
    "points": scene_points,
    "quote": scene_quote,
    "sources": scene_sources,
}


def render_scene(sc, index=1):
    """محتوای صحنه روی لایهٔ شفاف رسم و سپس عمودی وسط‌چین می‌شود."""
    base = background().convert("RGBA")
    layer = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
    RENDERERS.get(sc.get("type", "title"), scene_title)(layer, ImageDraw.Draw(layer), sc)

    bbox = layer.getbbox()
    if bbox:
        content = layer.crop(bbox)
        w, h = CANVAS
        room_top, room_bottom = MARGIN + 20, h - MARGIN - 110
        y = room_top + max(0, (room_bottom - room_top - content.height) // 2)
        layer = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
        # افقی دست‌نخورده می‌ماند؛ فقط جابه‌جایی عمودی
        layer.paste(content, (bbox[0], y), content)

    img = Image.alpha_composite(base, layer).convert("RGB")
    footer(img, ImageDraw.Draw(img), index)
    return img


# ------------------------------------------------------------- audio/video
def wav_to_mp3(wav: Path, dest: Path):
    ffmpeg, _ = binaries()
    run([ffmpeg, "-y", "-i", wav, "-c:a", "libmp3lame", "-b:a", "192k", "-ac", "1", dest])
    Path(wav).unlink(missing_ok=True)


_MMS_CACHE = {}


def tts(text, dest: Path, voice: str, rate: str = "+0%", force=False,
        engine: str = "edge", length_scale: float = 1.08):
    """سه موتور: edge (ابر، نورال) | piper (محلی، ONNX) | mms (محلی، VITS)"""
    dest = Path(dest)
    if dest.exists() and dest.stat().st_size > 2000 and not force:
        return dest

    if engine == "piper":
        model = VOICES / f"{voice}-medium.onnx"
        if not model.exists():
            sys.exit(f"مدل پیپر پیدا نشد: {model} (متغیر STUDIO_VOICES را ببینید)")
        exe = shutil.which("piper") or str(Path(sys.executable).parent / "piper")
        wav = dest.with_suffix(".wav")
        run([exe, "-m", model, "-f", wav, "--length-scale", f"{length_scale}",
             "--sentence-silence", "0.45"], stdin=text)
        wav_to_mp3(wav, dest)

    elif engine == "mms":
        try:
            import numpy as np
            import torch
            from transformers import AutoTokenizer, VitsModel
        except Exception:
            sys.exit("برای engine=mms باید torch و transformers نصب باشد.")
        if voice not in _MMS_CACHE:
            _MMS_CACHE[voice] = (
                AutoTokenizer.from_pretrained(voice),
                VitsModel.from_pretrained(voice).eval(),
            )
        tok, model = _MMS_CACHE[voice]
        with torch.no_grad():
            wav = model(**tok(text, return_tensors="pt")).waveform[0].numpy()
        sr = model.config.sampling_rate
        peak = float(np.abs(wav).max()) or 1.0
        wav = (wav / peak * 0.89 * 32767).astype("<i2")
        tmp = dest.with_suffix(".wav")
        import wave as _w
        with _w.open(str(tmp), "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(sr)
            f.writeframes(wav.tobytes())
        wav_to_mp3(tmp, dest)

    else:
        exe = shutil.which("edge-tts")
        base = [exe] if exe else [sys.executable, "-m", "edge_tts"]
        # --rate=-4% با علامت = لازم است، وگرنه argparse مقدار منفی را گزینه می‌بیند
        run(base + ["--voice", voice, f"--rate={rate}", "--text", text, "--write-media", dest])
    return dest


def probe_duration(path) -> float:
    _, ffprobe = binaries()
    out = run([ffprobe, "-v", "error", "-show_entries", "format=duration",
               "-of", "default=nw=1:nk=1", path])
    return float(out.strip())


def srt_time(t: float) -> str:
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h):02d}:{int(m):02d}:{s:06.3f}".replace(".", ",")


def sentences(text: str) -> list:
    parts = [p.strip() for p in re.split(r"(?<=[.!؟?؛:])\s+", text) if p.strip()]
    return parts or [text]


def write_srt(cues, dest: Path):
    out = []
    for i, (start, end, text) in enumerate(cues, 1):
        out.append(f"{i}\n{srt_time(start)} --> {srt_time(end)}\n{text}\n")
    dest.write_text("\n".join(out), encoding="utf-8")


def build(deck_path: Path, outdir: Path = None, force=False, engine: str = None, voice: str = None):
    ffmpeg, _ = binaries()
    deck_path = Path(deck_path)
    deck = json.loads(deck_path.read_text(encoding="utf-8"))
    out = Path(outdir) if outdir else deck_path.parent / "out"
    parts_dir = out / "parts"
    parts_dir.mkdir(parents=True, exist_ok=True)

    engine = engine or deck.get("engine", "edge")
    default_voice = {"piper": "ganji", "mms": "facebook/mms-tts-fas"}.get(engine, "fa-IR-FaridNeural")
    deck_voice = deck.get("voice")
    if deck_voice and engine == "edge" and not deck_voice.startswith("fa-IR"):
        deck_voice = None  # نام گویندهٔ موتور محلی، برای edge معتبر نیست
    elif deck_voice and engine != "edge" and deck_voice.startswith("fa-IR"):
        deck_voice = None  # نام گویندهٔ edge، برای موتور محلی معتبر نیست
    voice = voice or deck_voice or default_voice
    rate = deck.get("rate", "+0%")
    length_scale = float(deck.get("length_scale", 1.08))
    print(f"موتور صدا: {engine} | گوینده: {voice}")
    width, height = CANVAS
    clips, cues, clock = [], [], 0.0

    for i, sc in enumerate(deck["scenes"], 1):
        print(f"[{i:02d}/{len(deck['scenes']):02d}] {sc.get('type','title')} — {sc.get('title','')[:40]}")
        png = parts_dir / f"{i:02d}.png"
        render_scene(sc, i).save(png)

        speech = sc.get("narration") or sc.get("title", "")
        audio = tts(speech, parts_dir / f"{i:02d}.mp3", voice, rate, force=force,
                    engine=engine, length_scale=length_scale)
        dur = probe_duration(audio)
        fade = min(0.45, max(0.2, dur / 8))
        clip = parts_dir / f"{i:02d}.mp4"
        vf = (
            f"scale={width}:{height},format=yuv420p,"
            f"fade=t=in:st=0:d={fade:.2f},fade=t=out:st={max(0.0, dur - fade):.2f}:d={fade:.2f}"
        )
        run([
            ffmpeg, "-y", "-loop", "1", "-i", png, "-i", audio, "-t", f"{dur:.3f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-r", "30", "-vf", vf,
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-shortest", clip,
        ])
        clips.append(clip)

        # تقسیم زیرنویس بر اساس تعداد جمله و نسبت طول متن
        chunks = sentences(speech)
        weights = [max(len(c), 1) for c in chunks]
        total_w = sum(weights)
        cursor = clock
        for chunk, wt in zip(chunks, weights):
            span = dur * wt / total_w
            cues.append((cursor, cursor + span - 0.06, chunk))
            cursor += span
        clock += dur

    listing = parts_dir / "concat.txt"
    listing.write_text("".join(f"file '{c.name}'\n" for c in clips), encoding="utf-8")
    joined = out / "joined.mp4"
    run([ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", listing, "-c", "copy", joined])

    final = out / "video.mp4"
    run([ffmpeg, "-y", "-i", joined, "-c:v", "copy",
         "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k",
         "-ar", "48000", "-ac", "2", final])

    write_srt(cues, out / "subtitle.srt")
    total = probe_duration(final)
    print("\n✓ ویدیو:", final)
    print("✓ زیرنویس:", out / "subtitle.srt")
    print(f"✓ مدت: {total:.1f} ثانیه | صحنه‌ها: {len(clips)}")
    if total < 120:
        print("⚠ قطعه کوتاه‌تر از ۲ دقیقه است؛ استاندارد ۲ تا ۵ دقیقه رعایت نشده.")
    elif total > 300:
        print("⚠ قطعه بلندتر از ۵ دقیقه است؛ موضوع را به دو قطعه بشکنید.")
    return final


# -------------------------------------------------------------------- CLI
def doctor():
    ok = True
    print("— بررسی محیط —")
    for mod in ("PIL", "arabic_reshaper", "bidi", "edge_tts"):
        try:
            __import__(mod)
            print(f"  ✓ {mod}")
        except Exception:
            print(f"  ✗ {mod} نصب نیست")
            ok = False
    try:
        ffmpeg, ffprobe = binaries()
        ver = run([ffmpeg, "-version"]).splitlines()[0]
        print(f"  ✓ ffmpeg: {ver}")
        print(f"  ✓ ffprobe: {'دارد' if ffprobe else 'ندارد'}")
    except SystemExit:
        print("  ✗ ffmpeg/ffprobe")
        ok = False
    print(f"  · Raqm (شکل‌دهی بومی فارسی): {'فعال' if HAS_RAQM else 'غیرفعال — از reshaper استفاده می‌شود'}")
    piper = shutil.which("piper") or str(Path(sys.executable).parent / "piper")
    voices = sorted(p.name.replace("-medium.onnx", "") for p in VOICES.glob("*-medium.onnx")) if VOICES.is_dir() else []
    print(f"  · موتور محلی piper: {'موجود' if Path(piper).exists() else 'نصب نیست'}")
    print(f"  · گویندگان محلی ({VOICES}): {', '.join(voices) if voices else 'هیچ'}")
    try:
        import torch  # noqa: F401

        print("  · موتور محلی mms: موجود (torch نصب است)")
    except Exception:
        print("  · موتور محلی mms: نصب نیست")
    for role, name in THEME["fonts"].items():
        p = FONT_DIR / name
        print(f"  {'✓' if p.exists() else '✗'} فونت {role}: {name}")
        ok = ok and p.exists()
    print("\nنتیجه:", "آماده" if ok else "ناقص — SETUP.md را ببینید")


def main():
    ap = argparse.ArgumentParser(description="استودیو تولید ویدیوی آموزشی")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("doctor", help="بررسی سلامت ابزارها")

    s = sub.add_parser("slide", help="رندر یک اسلاید PNG")
    s.add_argument("deck")
    s.add_argument("--index", type=int, default=1)
    s.add_argument("--out", default=None)

    t = sub.add_parser("tts", help="ساخت صدای گویندگی")
    t.add_argument("--text", required=True)
    t.add_argument("--out", required=True)
    t.add_argument("--voice", default="fa-IR-FaridNeural")
    t.add_argument("--rate", default="+0%")

    b = sub.add_parser("build", help="ساخت کامل ویدیو از deck.json")
    b.add_argument("deck")
    b.add_argument("-o", "--outdir", default=None)
    b.add_argument("--force", action="store_true", help="تولید مجدد صداها")
    b.add_argument("--engine", choices=["edge", "piper", "mms"], default=None)
    b.add_argument("--voice", default=None)

    args = ap.parse_args()
    if args.cmd == "doctor":
        doctor()
    elif args.cmd == "slide":
        deck = json.loads(Path(args.deck).read_text(encoding="utf-8"))
        sc = deck["scenes"][args.index - 1]
        dest = Path(args.out) if args.out else Path(args.deck).parent / f"slide-{args.index:02d}.png"
        render_scene(sc, args.index).save(dest)
        print("✓", dest)
    elif args.cmd == "tts":
        tts(args.text, Path(args.out), args.voice, args.rate, force=True)
        print("✓", args.out)
    elif args.cmd == "build":
        build(Path(args.deck), Path(args.outdir) if args.outdir else None, args.force,
              engine=args.engine, voice=args.voice)


if __name__ == "__main__":
    main()
