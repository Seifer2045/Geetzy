# Geetzy promo v3: Birthday, Hinglish ("Is birthday, gift them a memory")

45 s, 9:16 (1080×1920, 30 fps), H.264 + AAC. Built from the "Master creative prompt – Geetzy birthday promo" (9 scenes, strict timings).
Storyboard, voice lines and on-screen text: Desigma page **"Promo v3 – Birthday 45s (Hinglish)"**.
Editable timeline: FilmCraft project `edit/geetzy-promo-v3` (sequence "Geetzy promo v3 Birthday (9:16)").

## What is real
- App footage = screen recordings of the real app on the test phone (status bar in demo mode, 9:41).
  New for v3: `promo-v2/device/r7_birthday.mp4` (Explore → Birthday chip → scroll → Birthday Pop Collage). The rest is reused from v2.
- The finished video (S2, S3, S6, S7, S8) = the one real gift made in the app (Birthday Pop Collage TPL-BI-1871, "Priya" from "Aman")
  with its real ElevenLabs song. S5 plays 2.9 s of that song ("Happy Birthday Priya, aaj jashn manao").
- S7 glimpses = real birthday template previews: TPL-BI-6853, TPL-BI-9584, TPL-BI-4446, TPL-BI-3450.
- S1/S2 photos = Unsplash (`assets/photos/credits.json`, and `promo-v2/assets/s1/credits.json`) + the v1 sample photos.
- Voice = ElevenLabs "Rian – Energetic Hindi Conversational" (male), model eleven_v3: the whole script as ONE continuous excited take
  with emotion tags (`script/vo_takes.py`), cut into lines by `script/use_take.py`. Hindi words in Devanagari, English in Latin.
  Other takes to compare: `audio/takes/{viraj,bunty,mayank}.mp3`. The first, flat voice (Abhishek) is kept in `audio/vo-abhishek/`.
  Music = ElevenLabs Music, 120 BPM (`audio/music-plan.json`).
- Left out on purpose: prices, time estimates ("About 1 min left" is painted out), ratings, download counts, emoji.
- WhatsApp / Instagram marks in S8 are drawn from the app's own marks (the share screen shows them when those apps are installed).

## Rebuild (from `script/`)
```
python vo_takes.py make rian     # one excited take of the script (eleven_v3); `check` = word timings + liveliness numbers
python use_take.py rian         # cut it into the 9 lines (audio/vo/, audio/vo-lines.json)
python music.py                  # music + confetti sfx
python place_vo.py               # lines on the timeline (timeline.json "vo") -> audio/vo-placed.wav, words-timeline.json
python extract.py                # frames of the new phone take
python render.py --prep          # birthday preview frames
python render.py --stills 3,12,33.5
python render.py --video ../edit/geetzy-v3-scenes.mp4
python render.py --video ../edit/geetzy-v3-scenes-nocaps.mp4 --nocaps
python audio_master.py --stems   # audio/master.wav (-14 LUFS, -1.5 dBTP) + edit/stems/
python finalize.py               # final/*.mp4 (<50 MB) + poster
python build_filmcraft.py <sequence_id>   # FilmCraft must be open
```
Keys (ElevenLabs, Unsplash) are read from `backend/.env`, never written here. Big folders are git-ignored.
