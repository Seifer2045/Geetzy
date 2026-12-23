# Geetzy promo v4: "The gift nobody else is giving" (Hinglish)

45 s, 9:16 (1080×1920, 30 fps), H.264 + AAC. Built from the "GEETZY VIDEO PROMO 02" brief (9 scenes, exact voice script).
Storyboard, voice lines and on-screen text: Desigma page **"Promo v4 – Gift nobody else is giving"**.
Editable timeline: FilmCraft project `edit/geetzy-promo-v4` (sequence "Geetzy promo v4 Gift nobody else is giving (9:16)").

## What is real
- App footage = new screen recordings of the real app on the test phone over USB (status bar in demo mode, 9:41), `device/*.mp4`:
  `a_browse` (Home → Birthday → Birthday Pop Collage), `b_details` (8 photos, cover, "Priya" from "Aman", fun-fact chip),
  `c_song` + `c2_make` (AI song steps, real ElevenLabs song), `d_making` (Use this song → real making screen),
  `f1_mysong` / `f2_trim` / `f3_chorus` (own song "Our Party Song.mp3" on Favourite Person Birthday, a "Template song" template).
  The file picker was never recorded (photos and the song were picked with picker search, off camera).
  S8 reuses the v2 takes `r4_making` (preview) and `r5_share` (share screen).
- The finished video = the real HD gift from v2/v3 (`promo-v2/assets/gift/priya-hd.mp4`, Birthday Pop Collage TPL-BI-1871, "Priya").
  The v4 HD render got stuck on the server, so the earlier real gift is reused. Its photos (promo-v1 p1–p8) differ from the photos
  seen on the details screen in S4 (`assets/gift_photos/priya_*`). S7 plays 2.95 s of its own AI song, in sync with the picture.
- S1 group chat is drawn and unbranded (not any real messaging app). S1 photos + the details-screen photos = Unsplash
  (`assets/photos/credits.json`, rebuilt by `script/credits.py`).
- S7 glimpses = real birthday template previews: TPL-BI-4446, TPL-BI-9584, TPL-BI-1871, TPL-BI-3450.
- Voice = ElevenLabs "Viraj" (warm, medium-low, North Indian Hinglish), model eleven_v3, the exact script as ONE take with emotion
  tags (`script/vo_takes.py`), picked from 7 voices (`audio/takes/`). Hindi words in Devanagari, English in Latin. Scribe check: word-perfect.
- Music = ElevenLabs Music, Bollywood party-pop, 126 BPM plan (measured 125), instrumental (`script/music.py`).
- Left out on purpose: prices, time estimates ("about 30 seconds", "About 1 min left" are painted out), ratings, download counts,
  reviews, emoji. Only WhatsApp / Instagram marks and the official Google Play badge (with the trademark line).

## Rebuild (from `script/`)
```
python vo_takes.py make viraj    # one take of the script (eleven_v3); `check` = word timings + pitch / pace numbers
python use_take.py viraj         # cut it into the 9 lines (audio/vo/, audio/vo-lines.json)
python music.py                  # music + sfx
python place_vo.py               # lines on the timeline (timeline.json "vo") -> audio/vo-placed.wav, words-timeline.json
python extract.py                # frames of the phone takes (device/*.mp4)
python render.py --prep          # gift + preview frames
python render.py --stills 3,12,33.5
python render.py --video ../edit/geetzy-v4-scenes.mp4
python render.py --video ../edit/geetzy-v4-scenes-nocaps.mp4 --nocaps
python audio_master.py --stems   # audio/master.wav (-14 LUFS, -1.5 dBTP) + edit/stems/
python finalize.py               # final/*.mp4 (<50 MB) + poster
python build_filmcraft.py <sequence_id>   # FilmCraft must be open
```
Recording scripts: `rec_a.py` … `rec_f.py` (use `phone.py`; `phone.ftap` = a real finger tap for the system picker).
Keys (ElevenLabs, Unsplash) are read from `backend/.env`, never written here. Big folders are git-ignored.
