# Geetzy promo v5: "Camera Love Story — some moments deserve more than a photo" (Hinglish)

45 s, 9:16 (1080×1920, 30 fps), H.264 + AAC. Built from the "GEETZY — CAMERA LOVE STORY, Promo 03" brief (9 scenes, exact voice script).
Storyboard, voice lines and on-screen text: Desigma page **"Promo v5 – Camera Love Story"**.
Editable timeline: FilmCraft project `edit/geetzy-promo-v5` (sequence "Geetzy promo v5 Camera Love Story (9:16)").

## What is real
- App footage = new screen recordings of the real app on the test phone over USB (status bar in demo mode, 9:41), `device/*.mp4`:
  `a_browse` (Home → Couple → Camera Love Story TPL-AP-8452 → its full-screen preview → Continue),
  `b_photos` (picker search "love_" in grid view, 10 photos selected, they fill the details mosaic; name "Riya", from "Arjun"),
  `c_making` (the template's song, Use this song, the real making screen 2% → 44%). Only our own test files are visible in the picker.
- **The finished video is NOT Riya's gift.** The gift render failed on the server: Shotstack answered
  `402 Payment Required — This render requires more credits than are available` (Vercel logs, 2026-12-08 09:08–09:12 UTC).
  The making screen sat at 44% and then showed "We couldn't make the video" (`device/c2_making.mp4`, not used).
  So S2 glimpse, S3, S7 and S8 show the **real Camera Love Story template preview** (a real Shotstack render of TPL-AP-8452 with
  the template's sample photos, `assets/hero/camera-love-story-preview.mp4`, 540×960 upscaled). S7 labels it on screen:
  "Camera Love Story · template preview". To swap in Riya's real gift: add Shotstack credits, record the flow again, replace
  `HERO` in `script/render.py` (and the S3/S8 segments) and re-render.
- The S8 share screen of this gift does not exist (no finished gift), so S8 = the real in-app preview screen + the Save / WhatsApp /
  Instagram marks as graphics. The old v2 share screen ("Send it to Priya", a birthday video) was NOT used.
- Hero sound: the template preview's soundtrack is a **sung Hindi song with lyrics** (Scribe transcript), uploaded through the analyzer's
  "use this video's own audio" option, so its copyright is unknown. It is **not** used in the promo. The hero plays over our own music.
- S1 gallery = a drawn, unbranded gallery screen. All photos (S1 gallery + cuts, S2 frames, the 10 photos picked in the app) =
  Unsplash, `assets/photos/credits.json` (mixed couples: no single Unsplash couple has 10 party photos).
- The template's own art shows a camera with a "Canon" logo (part of the real template design, visible in S3/S4/S7/S8).
- Voice = ElevenLabs "Tara" (female, warm, North Indian Hinglish), model eleven_v3, the exact script as ONE take with emotion tags
  (`script/vo_takes.py`), picked from 8 voices (`audio/takes/`). Hindi words in Devanagari, English in Latin. Scribe check: word-perfect.
- Music = ElevenLabs Music, romantic Bollywood party-pop, 118 BPM plan (measured ~117.5), instrumental, biggest section at 32–40 s
  (`script/music.py`). SFX = ElevenLabs sound generation (camera shutter, burst, flash whine, film wind) + the v4 UI sounds.
- Left out on purpose: prices, time estimates ("About 1 min left" is painted out), ratings, download counts, reviews, emoji.
  Only WhatsApp / Instagram marks and the official Google Play badge (with the trademark line).

## Rebuild (from `script/`)
```
python vo_takes.py make tara     # one take of the script (eleven_v3); `check` = word timings + pitch / pace numbers
python use_take.py tara          # cut it into the 9 lines (audio/vo/, audio/vo-lines.json)
python music.py                  # music + sfx
python place_vo.py               # lines on the timeline (timeline.json "vo") -> audio/vo-placed.wav, words-timeline.json
python extract.py                # frames of the phone takes (device/*.mp4)
python render.py --prep          # hero frames (template preview)
python render.py --stills 3,12,33.5
python render.py --video ../edit/geetzy-v5-scenes.mp4
python render.py --video ../edit/geetzy-v5-scenes-nocaps.mp4 --nocaps
python audio_master.py --stems   # audio/master.wav (-14 LUFS, -1.5 dBTP) + edit/stems/
python finalize.py               # final/*.mp4 (<50 MB) + poster
python build_filmcraft.py <sequence_id>   # FilmCraft must be open
```
Photos: `search.py` (Unsplash search sheets), `photos.py` (download + credits). Recording scripts: `rec_a.py`, `rec_b.py`, `rec_c.py`,
`rec_c2.py` (use `phone.py`; `phone.ftap` = a real finger tap for the system picker).
Keys (ElevenLabs, Unsplash) are read from `backend/.env`, never written here. Big folders are git-ignored.
