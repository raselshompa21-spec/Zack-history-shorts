# Zack-history-shorts

একটি স্বয়ংক্রিয় **Zack D. Films-স্টাইল ভার্টিক্যাল (9:16) History Shorts** ভিডিও জেনারেটর। এটি **বাংলা** ও **ইংরেজি**—দুই ভাষাতেই ভয়েসওভার, অ্যানিমেটেড ক্যাপশন, Ken Burns ক্যামেরা মোশন এবং ব্যাকগ্রাউন্ড অ্যাম্বিয়েন্ট সাউন্ডসহ ১০৮০×১৯২০ MP4 শর্টস তৈরি করে।

An automated pipeline for producing **Zack D. Films-style vertical (9:16) History Shorts** in **English and Bangla** — complete with neural voiceovers, word-highlighted captions, smooth Ken Burns camera motion, subtle cinematic drone audio, and 1080×1920 H.264 MP4 output.

---

## Features / বৈশিষ্ট্য

- **9:16 Vertical Shorts (1080×1920, 30 fps)** — YouTube Shorts, Reels ও TikTok-এর জন্য প্রস্তুত।
- **Bilingual Neural TTS (`edge-tts`)** — বাংলা (`bn-BD-PradeepNeural`) ও ইংরেজি (`en-US-ChristopherNeural`) ভয়েসওভার এবং exact WordBoundary টাইমিং।
- **Active-Word Highlighted Captions (`libass`)** — Zack-স্টাইল বোল্ড ক্যাপশন, যেখানে চলমান শব্দটি হলুদ রঙে হাইলাইট হয় (বাংলা `Noto Sans Bengali` যুক্তাক্ষরসহ সঠিকভাবে রেন্ডার হয়)।
- **Smooth Ken Burns Motion** — প্রতিটি দৃশ্যে `zoom_in`, `zoom_out`, `pan_left`, `pan_right` ইফেক্ট, vignette ও কালার গ্রেডিং।
- **Built-in Fallback Visuals** — কোনো দৃশ্যের ছবি না থাকলেও স্বয়ংক্রিয়ভাবে placeholder কার্ড তৈরি করে ভিডিও রেন্ডার করে।
- **Zero-Asset Cinematic Bed** — `ffmpeg` দিয়ে তৈরি হালকা অ্যাম্বিয়েন্ট ব্যাকগ্রাউন্ড সাউন্ড (চাইলে `"bgm": false` দিয়ে বন্ধ করা যাবে)।

---

## Requirements / প্রয়োজনীয় টুল

- Python 3.10+
- `ffmpeg` (with `libass` enabled) + `ffprobe`
- Fonts: `Noto Sans` & `Noto Sans Bengali`

Ubuntu / Debian:
```bash
sudo apt-get update && sudo apt-get install -y ffmpeg fonts-noto-core fonts-beng
pip install -r requirements.txt
```

---

## Quick Start / ব্যবহারবিধি

ইংরেজি ডেমো ভিডিও তৈরি করতে:
```bash
python3 -m src.generate stories/zanzibar_1896_en.json
```

বাংলা ডেমো ভিডিও তৈরি করতে:
```bash
python3 -m src.generate stories/zanzibar_1896_bn.json
```

কাস্টম আউটপুট পাথ দিতে:
```bash
python3 -m src.generate stories/zanzibar_1896_en.json -o output/my_short.mp4
```

আউটপুট ভিডিও `output/<slug>.mp4`-এ সংরক্ষিত হবে।

---

## Creating a New Story / নতুন গল্প যোগ করা

`stories/` ফোল্ডারে নতুন একটি JSON ফাইল তৈরি করুন:

```json
{
  "slug": "my_history_short",
  "title": "The Shortest War",
  "hook_badge": "38-MINUTE WAR!",
  "language": "bn",
  "voice": "bn-BD-PradeepNeural",
  "bgm": true,
  "scenes": [
    {
      "narration": "এখানে আপনার প্রথম দৃশ্যের ভয়েসওভার স্ক্রিপ্ট লিখুন।",
      "image": "assets/my_short/scene1.jpg",
      "visual_prompt": "Description used if the image file is missing",
      "motion": "zoom_in"
    }
  ]
}
```

Available motion values: `zoom_in`, `zoom_out`, `pan_left`, `pan_right`.

---

## Project Structure

```text
Zack-history-shorts/
├── assets/
│   └── zanzibar/          # 4 generated 9:16 sample scene visuals
├── stories/
│   ├── zanzibar_1896_en.json
│   └── zanzibar_1896_bn.json
├── src/
│   ├── generate.py        # Main CLI renderer
│   ├── tts.py             # edge-tts + WordBoundary timings
│   ├── captions.py        # ASS subtitle builder (EN & BN)
│   └── visuals.py         # Fallback scene card renderer
├── requirements.txt
└── README.md
```
