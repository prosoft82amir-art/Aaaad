# استودیو — نظام تولید ویدیوی آموزشی اسلامی

این پوشه، کارگاه من است: مهارت‌ها، قالب‌ها، ابزار اجرایی و پروژه‌ها. هر قطعه از این مسیر تولید می‌شود و هیچ مرحله‌ای حذف نمی‌شود.

## نقشهٔ پوشه

```
islamic-video-studio/
├── README.md               همین راهنما
├── SETUP.md                نصب و بازسازی محیط
├── requirements.txt        وابستگی‌های پایتون
├── skills/                 شش مهارت تولید (خواندنی و قابل اجرا)
│   ├── 01-research-and-sourcing.md
│   ├── 02-scriptwriting.md
│   ├── 03-storyboard-and-design.md
│   ├── 04-voice-and-audio.md
│   ├── 05-render-and-edit.md
│   ├── 06-qa-publishing-and-impact.md
│   └── 07-micro-lesson-craft.md
├── templates/              قالب‌های کاری
│   ├── brief.md
│   ├── source-sheet.csv
│   ├── script.md
│   └── storyboard.csv
├── tools/
│   ├── studio.py           خط تولید (doctor / slide / tts / build)
│   └── theme.json          هویت بصری: رنگ، فونت، حاشیه
├── assets/fonts/           وزیرمتن + نسخ
└── projects/               هر قطعه یک پوشه: deck.json + out/
```

## شروع سریع

```bash
. .venv/bin/activate
python islamic-video-studio/tools/studio.py doctor
python islamic-video-studio/tools/studio.py build islamic-video-studio/projects/000-selftest/deck.json
```

خروجی در `projects/<نام>/out/`: `video.mp4`، `subtitle.srt` و PNG هر صحنه.

## ساختار `deck.json`

```json
{
  "title": "عنوان قطعه",
  "voice": "fa-IR-FaridNeural",
  "rate": "+0%",
  "scenes": [
    {"type": "title",   "kicker": "سواد رسانه‌ای", "title": "...", "subtitle": "...", "narration": "..."},
    {"type": "section", "number": "۱", "title": "...", "narration": "..."},
    {"type": "points",  "title": "...", "points": ["...", "..."], "narration": "..."},
    {"type": "quote",   "quote": "...", "attribution": "...", "narration": "..."},
    {"type": "sources", "title": "منابع", "sources": ["..."], "narration": "..."}
  ]
}
```

- `narration`: متن گویندگی همان صحنه؛ اگر نباشد، `title` خوانده می‌شود.
- زیرنویس به‌طور خودکار از `narration` ساخته می‌شود (جمله‌به‌جمله، متناسب با مدت صدا).
- `rate`: سرعت گفتار، مثلاً `-5%` برای لحن آرام‌تر.

## قالب زمانی

هر قطعه **۲ تا ۵ دقیقه** است (پیش‌فرض ۳ دقیقه: ۵۲۰ واژهٔ گفتار، ۱۰ صحنه). زیر ۲ دقیقه ساخته نمی‌شود و موضوعی که در ۵ دقیقه جا نشد، دو قطعه است. `build` اگر مدت از این بازه بیرون بزند هشدار می‌دهد.

## قواعد غیرقابل‌عبور

1. هیچ ادعایی بدون ردیف در `source-sheet.csv` وارد فیلم‌نامه نمی‌شود.
2. هر نقل قول دینی، درجهٔ اعتبار دارد و روی صفحه نمایش داده می‌شود.
3. اختلاف نظر عالمان، اگر موضوع را تحت تأثیر قرار می‌دهد، بیان می‌شود.
4. ممنوع: توهین، تکفیر، دشمن‌سازی، آمار گزینشی، موسیقی هیجانی برای اقناع.
5. «سند محکمی ندارم» یک خروجی پذیرفته‌شده است.

## وضعیت نصب (بررسی‌شده)

| قلم | وضعیت |
|---|---|
| ffmpeg 8 + ffprobe | ✓ |
| Pillow 13 + reshaper + bidi | ✓ |
| صدای نورال فارسی (Farid / Dilara) | ✓ (نیازمند اینترنت) |
| وزیرمتن ۳ وزن + Noto Naskh | ✓ |
| رندر 1080p با زیرنویس و نرمال‌سازی −14 LUFS | ✓ |
