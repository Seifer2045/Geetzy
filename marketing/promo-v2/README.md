# Geetzy promo v2: "Turn memories into a gift"

55 s, 9:16 (1080×1920, 30 fps). Built from the "GEETZY — PROMOTIONAL VIDEO SCRIPT" (9 scenes).
The storyboard, voice lines and on-screen text are on the Desigma page **"Promo v2 – 9:16 (script)"**.
The editable timeline is the FilmCraft project `edit/geetzy-promo-v2`.

## What is real
- App footage = screen recordings of the real app on the test phone (status bar in demo mode, 9:41).
- The gift in S2, S6 and S8 = one real Geetzy gift made in the app (a Birthday template, recipient "Priya", sender "Aman") with its real ElevenLabs song.
- S7 cards = real template previews (TPL-BI-6853, BI-1871, AN-6832, AN-5377, AP-9921, AP-8452).
- S1 photos = Unsplash (credits in `assets/s1/credits.json`).
- Voice = ElevenLabs, voice Devi. Music = ElevenLabs Music (`audio/music-plan.json`).
- Left out on purpose: prices, time estimates ("About 1 min left" is painted out), ratings, download counts, emoji.
- The WhatsApp / Instagram tiles in S8 are drawn from the app's own marks (`mobile/src/components/SocialGlyph.tsx`), because neither app is installed on the test phone.

## Rebuild (from `script/`)
```
python render.py --prep                                   # frames from the gift + previews (once)
python render.py --stills 12.3,29.2,47.5                  # check single frames -> frames/still_*.png
python render.py --video ../edit/geetzy-v2-scenes.mp4                  # with captions
python render.py --video ../edit/geetzy-v2-scenes-nocaps.mp4 --nocaps  # without captions
python audio_master.py --stems                            # audio/master.wav (-14 LUFS) + edit/stems/
python finalize.py                                        # final/*.mp4 (<50 MB) + poster
python build_filmcraft.py <sequence_id>                   # FilmCraft timeline (FilmCraft must be open)
node icons.cjs                                            # share tiles -> assets/icons/
```
Timing lives in `timeline.json` (scenes) and `render.py` (`MAIN` phone segments, `TAPS`, headlines);
sound-effect cues are in `audio_master.py` (`CUES`). Keys (ElevenLabs, Unsplash) are read from `backend/.env`, never written here.

Big folders (`assets/ audio/ device/ frames/ edit/ final/`) are git-ignored.
