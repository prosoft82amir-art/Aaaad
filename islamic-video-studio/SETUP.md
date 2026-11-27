# نصب و بازسازی محیط

همهٔ مراحل بدون دسترسی root اجرا می‌شود (سندباکس اجازهٔ sudo نمی‌دهد).

```bash
# ۱. محیط پایتون
python3 -m venv .venv && . .venv/bin/activate
pip install -U pip setuptools wheel
pip install -r islamic-video-studio/requirements.txt

# ۲. فونت‌ها (یک‌بار)
cd islamic-video-studio/assets/fonts
for f in Vazirmatn-Regular.ttf Vazirmatn-Bold.ttf Vazirmatn-Medium.ttf; do
  curl -fsSL -o $f "https://raw.githubusercontent.com/rastikerdar/vazirmatn/master/fonts/ttf/$f"
done
curl -fsSL -o NotoNaskhArabic-Regular.ttf \
  "https://github.com/notofonts/notofonts.github.io/raw/main/fonts/NotoNaskhArabic/hinted/ttf/NotoNaskhArabic-Regular.ttf"

# ۳. بررسی سلامت
python islamic-video-studio/tools/studio.py doctor
```

## چه چیزی نصب می‌شود و چرا

| ابزار | نقش | نکته |
|---|---|---|
| `ffmpeg` + `ffprobe` (static-ffmpeg، v8) | رندر، کانکت، نرمال‌سازی صدا، استخراج مدت | باینری استاتیک، بدون نیاز به root |
| `Pillow` | ساخت اسلاید، تایپوگرافی، ترکیب لایه‌ها | با Raqm اگر موجود باشد |
| `arabic-reshaper` + `python-bidi` | شکل‌دهی و ترتیب راست‌به‌چپ وقتی Raqm نیست | برای فارسی/عربی حیاتی |
| `edge-tts` | گویندگی نورال فارسی (زن/مرد) | نیاز به اینترنت |
| فونت وزیرمتن (۳ وزن) | متن فارسی روی تصویر | مجوز OFL |
| فونت نسخ (Noto Naskh Arabic) | آیات و احادیث | مجوز OFL |

## موتورهای صدا (سه گزینه)

| موتور | کیفیت | نیاز |
|---|---|---|
| `edge` | نورال ابری؛ روان ولی ماشینی | اینترنت (بدون کلید) |
| `piper` | محلی؛ ONNX؛ ۶ گویندهٔ فارسی | ~۶۰MB برای هر گوینده |
| `mms` | محلی؛ VITS فیس‌بوک؛ یک گویندهٔ زن | torch + transformers (~۱GB) |

```bash
# piper + گویندگان فارسی
pip install piper-tts
mkdir -p .venv/voices && B=https://huggingface.co/rhasspy/piper-voices/resolve/main/fa/fa_IR
for v in ganji ganji_adabi amir gyro reza_ibrahim magnoliasis; do
  curl -fsSL -o .venv/voices/$v-medium.onnx "$B/$v/medium/fa_IR-$v-medium.onnx"
  curl -fsSL -o .venv/voices/$v-medium.onnx.json "$B/$v/medium/fa_IR-$v-medium.onnx.json"
done

# mms (اختیاری، سنگین)
pip install torch --index-url https://download.pytorch.org/whl/cpu && pip install transformers

# ساخت با موتور دلخواه
python tools/studio.py build projects/<name>/deck.json --engine piper --voice ganji -o out-piper
python tools/studio.py build projects/<name>/deck.json --engine mms -o out-mms
```

مسیر گویندگان با متغیر `STUDIO_VOICES` قابل تغییر است (پیش‌فرض: `.venv/voices`).

## صداهای فارسی موجود

```bash
edge-tts --list-voices | grep fa-IR
# fa-IR-FaridNeural  (مرد)
# fa-IR-DilaraNeural (زن)
```

## مشکلات رایج

- **`externally-managed-environment`**: از venv استفاده کنید (بالا).
- **فارسی برعکس/جدا می‌شود**: `studio.py doctor` را ببینید؛ اگر Raqm فعال است متن خام داده می‌شود، وگرنه reshaper+bidi.
- **صدای فارسی تولید نشد**: دسترسی به شبکهٔ Microsoft لازم است؛ در محیط بدون اینترنت از فایل ضبط‌شده استفاده کنید و `--force` نزنید تا کش حفظ شود.
- **فونت پیدا نشد**: مسیر `assets/fonts/` باید دقیقاً همان نام‌های `tools/theme.json` باشد.
