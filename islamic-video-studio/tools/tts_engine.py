# -*- coding: utf-8 -*-
"""موتور گفتار: نرمال‌سازی متن فارسی، شکستن جمله‌ها، چند موتور، ترکیب با مکث طبیعی.

چرا این لایه لازم است: مدل‌های گفتار، متنِ بدون اعراب را «حدس» می‌زنند.
جملهٔ بلند را یک‌نفس می‌خوانند، عدد را غلط می‌خوانند و سرِ کلمهٔ لاتین می‌مانند.
این ماژول پیش از سنتز: عدد را به واژه، کلمهٔ لاتین را به آوا، و جمله را به
عبارت‌های کوتاه تبدیل می‌کند تا مکث‌ها طبیعی و خوانش درست شود.
"""

import json
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
VOICES = Path(__import__("os").environ.get("STUDIO_VOICES", ROOT.parent / ".venv" / "voices"))
SR = 24000
GAP = 0.22          # مکث بین عبارت‌ها (ثانیه)
MAX_WORDS = 11      # سقف واژه در هر عبارت

_dictionary_cache = None


def dictionary():
    """واژه‌نامهٔ تلفظ: هر کلمه‌ای که غلط خوانده می‌شود، اینجا تصحیح می‌شود."""
    global _dictionary_cache
    if _dictionary_cache is None:
        path = TOOLS / "pronounce.json"
        _dictionary_cache = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return _dictionary_cache


ONES = ["صفر", "یک", "دو", "سه", "چهار", "پنج", "شش", "هفت", "هشت", "نه"]
TEENS = ["ده", "یازده", "دوازده", "سیزده", "چهارده", "پانزده", "شانزده", "هفده", "هجده", "نوزده"]
TENS = ["", "", "بیست", "سی", "چهل", "پنجاه", "شصت", "هفتاد", "هشتاد", "نود"]
HUNDREDS = ["", "صد", "دویست", "سیصد", "چهارصد", "پانصد", "ششصد", "هفتصد", "هشتصد", "نهصد"]


def number_to_words(n: int) -> str:
    if n < 10:
        return ONES[n]
    if n < 20:
        return TEENS[n - 10]
    if n < 100:
        return TENS[n // 10] + ((" و " + ONES[n % 10]) if n % 10 else "")
    if n < 1000:
        return HUNDREDS[n // 100] + ((" و " + number_to_words(n % 100)) if n % 100 else "")
    if n < 1_000_000:
        head = number_to_words(n // 1000) + " هزار"
        return head + ((" و " + number_to_words(n % 1000)) if n % 1000 else "")
    return str(n)


CONJ = {"و", "که", "اما", "ولی", "تا", "چون", "اگر", "پس", "یا", "زیرا", "بنابراین", "همچنین"}


def normalize_text(text: str) -> str:
    """آماده‌سازی متن برای گفتار: آوا، عدد، نشانه‌گذاری."""
    for word, say in dictionary().items():
        text = re.sub(rf"(?<!\w){re.escape(word)}(?!\w)", say, text, flags=re.IGNORECASE)
    text = text.translate(str.maketrans({"ي": "ی", "ك": "ک", "ة": "ه", "ۀ": "ه"}))
    text = re.sub(r"[0-9\u0660-\u0669\u06F0-\u06F9]+",
                  lambda m: number_to_words(int("".join(
                      str(ord(ch) - (0x06F0 if ord(ch) >= 0x06F0 else 0x0660)) if ch not in "0123456789" else ch
                      for ch in m.group()))), text)
    text = text.replace("؛", "،").replace(":", "،").replace("«", "").replace("»", "")
    text = re.sub(r"([؟!])\1+", r"\1", text)
    text = re.sub(r"\s*([،.])\s*", r"\1 ", text)
    return re.sub(r"[ \t]+", " ", text).strip()


def split_phrases(text: str, max_words: int = MAX_WORDS) -> list:
    """جمله را به عبارت‌های کوتاه می‌شکند تا مکث‌ها طبیعی شوند."""
    chunks = []
    for piece in re.split(r"(?<=[.؟!،])\s+", text):
        piece = piece.strip()
        if not piece:
            continue
        words = piece.split()
        if len(words) <= max_words:
            chunks.append(piece)
            continue
        buffer = []
        for word in words:
            buffer.append(word)
            bare = word.strip("،.:؛؟!")
            if len(buffer) >= max_words - 3 and bare in CONJ:
                chunks.append(" ".join(buffer))
                buffer = []
        if buffer:
            chunks.append(" ".join(buffer))
    # عبارت‌های خیلی کوتاه (مثل «تورم،») را به همسایه بچسبان تا خوانش تکه‌تکه نشود
    merged = []
    for chunk in chunks:
        if merged and len(chunk.split()) < 4:
            merged[-1] = merged[-1] + " " + chunk
        elif merged and len(merged[-1].split()) < 4:
            merged[-1] = merged[-1] + " " + chunk
        else:
            merged.append(chunk)
    return merged or [text]


def _binaries():
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        try:
            from static_ffmpeg import run as _run

            ffmpeg = _run.get_or_fetch_platform_executables_else_raise()[0]
        except Exception:
            pass
    if not ffmpeg:
        try:
            import imageio_ffmpeg

            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            pass
    if not ffmpeg:
        sys.exit("ffmpeg پیدا نشد.")
    return ffmpeg


def _run(cmd, stdin=None):
    proc = subprocess.run([str(c) for c in cmd], input=stdin, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True)
    if proc.returncode != 0:
        sys.exit(f"دستور شکست خورد:\n{' '.join(map(str, cmd))}\n{(proc.stdout or '')[-800:]}")


_MMS = {}


def _to_wav_24k(src: Path, dest: Path):
    _run([_binaries(), "-y", "-i", src, "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", dest])


def synth_wav(text: str, dest: Path, engine: str, voice: str, rate: str, length_scale: float):
    """یک عبارت را به WAV تک‌کانالهٔ ۲۴kHz تبدیل می‌کند."""
    if engine == "piper":
        model = VOICES / f"{voice}-medium.onnx"
        if not model.exists():
            sys.exit(f"مدل پیپر پیدا نشد: {model}")
        exe = shutil.which("piper") or str(Path(sys.executable).parent / "piper")
        _run([exe, "-m", model, "-f", dest, "--length-scale", f"{length_scale}",
              "--sentence-silence", "0.15"], stdin=text)
        return dest
    if engine == "mms":
        import torch
        from transformers import AutoTokenizer, VitsModel

        if voice not in _MMS:
            _MMS[voice] = (AutoTokenizer.from_pretrained(voice), VitsModel.from_pretrained(voice).eval())
        tok, model = _MMS[voice]
        with torch.no_grad():
            wav = model(**tok(text, return_tensors="pt")).waveform[0].numpy()
        peak = float(np.abs(wav).max()) or 1.0
        pcm = (wav / peak * 0.89 * 32767).astype("<i2")
        tmp = dest.with_suffix(".raw.wav")
        with wave.open(str(tmp), "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(model.config.sampling_rate)
            f.writeframes(pcm.tobytes())
        _to_wav_24k(tmp, dest)
        tmp.unlink(missing_ok=True)
        return dest
    # edge
    exe = shutil.which("edge-tts")
    base = [exe] if exe else [sys.executable, "-m", "edge_tts"]
    tmp = dest.with_suffix(".edge.mp3")
    _run(base + ["--voice", voice, f"--rate={rate}", "--text", text, "--write-media", tmp])
    _to_wav_24k(tmp, dest)
    tmp.unlink(missing_ok=True)
    return dest


def _concat_wavs(paths, dest: Path, gap: float = GAP):
    frames, gap_pcm = [], np.zeros(int(SR * gap), dtype="<i2")
    for p in paths:
        with wave.open(str(p), "rb") as f:
            frames.append(np.frombuffer(f.readframes(f.getnframes()), dtype="<i2"))
        frames.append(gap_pcm)
    with wave.open(str(dest), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(SR)
        out.writeframes(np.concatenate(frames).tobytes())
    return dest


def synthesize(text: str, dest: Path, engine="edge", voice="fa-IR-FaridNeural", rate="+0%",
               length_scale=1.08, force=False, raw=False, gap=GAP):
    """متن → mp3. اگر raw=True باشد، بدون نرمال‌سازی و شکست جمله (برای مقایسه)."""
    dest = Path(dest)
    if dest.exists() and dest.stat().st_size > 2000 and not force:
        return dest
    prepared = text if raw else normalize_text(text)
    phrases = [prepared] if raw else split_phrases(prepared)
    tmp_dir = dest.parent / f".{dest.stem}-parts"
    tmp_dir.mkdir(exist_ok=True)
    wavs = []
    for i, phrase in enumerate(phrases, 1):
        wavs.append(synth_wav(phrase, tmp_dir / f"{i:03d}.wav", engine, voice, rate, length_scale))
    merged = _concat_wavs(wavs, tmp_dir / "merged.wav", gap=gap)
    _run([_binaries(), "-y", "-i", merged, "-c:a", "libmp3lame", "-b:a", "192k", "-ac", "1", dest])
    shutil.rmtree(tmp_dir, ignore_errors=True)
    return dest


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="آزمون موتور گفتار")
    ap.add_argument("--text", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--engine", default="edge")
    ap.add_argument("--voice", default="fa-IR-FaridNeural")
    ap.add_argument("--rate", default="+0%")
    ap.add_argument("--raw", action="store_true")
    a = ap.parse_args()
    synthesize(a.text, Path(a.out), engine=a.engine, voice=a.voice, rate=a.rate, force=True, raw=a.raw)
    print("ok", a.out, "| phrases:", len(split_phrases(normalize_text(a.text))))
