# Geetzy promo v1 — 9:16, 38.5 s — script + storyboard

Format: 1080×1920, 30 fps. Music ~100 BPM (1 beat = 0.6 s); cuts land on beats and get snapped to the real
music beats once `audio/music.mp3` exists. Safe zone for text: x 60–960, y 250–1500.
Voice: Indian-English female, warm + confident, ~2.3 words/s. 74 words.

## Facts checked (2026-12-07)
| Claim | Source | Status |
|---|---|---|
| "From just ₹29" | live DB: tier_29 active; 12 of 13 published templates are ₹29 (one is ₹49) | TRUE |
| "Ready in about a minute" | `useMakingProgress.ts` (5 s + 10 s + 60 s); preview copy "This takes about a minute" | TRUE for the video render. The personal AI song is made before it, on the song screen ("about 30 seconds"). |
| Song languages | `catalog.ts`: Hinglish, Hindi, English, Punjabi, Tamil, Telugu | 6, shown as real chips |
| Music styles | Bollywood pop, Punjabi bhangra, Acoustic, Lo-fi chill, EDM party, Sufi / Qawwali, Slow ballad | real chips |
| Mood / singer | Happy, Filmy, Romantic, Party / Female, Male, Duet | real chips |
| App language English / हिन्दी | `store/settings.ts`, LanguageSheet | TRUE |
| Share to WhatsApp / Instagram | `share/social.ts` | TRUE |
| Occasions | Birthday, Anniversary, Couple (Festivals = "soon", not shown) | TRUE |
| Price-card ticks | `preview.ts`: "No watermark, full 1080p" · "Post to Instagram story or WhatsApp status" · "Yours to keep in Library" | use the REAL ticks, not invented ones |

## Voice-over + scenes

| # | Time (s) | Voice-over | On-screen headline (Baloo 2) | Caption chunks (Inter 800) | Visual | SFX |
|---|---|---|---|---|---|---|
| S1 Hook | 0.0–3.0 | "Turn your photos into a song they'll never forget." | **Their photos. Their song.** | Turn your photos / into a song / they'll never **forget** | Black → gradient light sweep; 3D-tilted phone (15°) drifting, playing a finished birthday video ("Happy Birthday Riya!", photo collage, confetti) | riser → sub hit at 0.6 |
| S2 Logo | 3.0–6.0 | "Meet Geetzy." | (lockup) | Meet **Geetzy** | Phone flies back; G Wave reveal: ring draws 600 ms → bars pop 1.3× (90 ms apart) → gold spark (45° twist) → equaliser beat; "geetzy" slides up | sparkle chime on the spark |
| S3 Pick + photos | 6.0–12.6 | "Pick a template. Add a few photos, and their name." | **1 Pick · 2 Add photos** | Pick a **template** / Add a few **photos** / and their **name** | Home "Top templates" grid (Trending / New badges) scrolls → tap ripple → template detail with ₹29 → details: mosaic fills (cover 2×2 + tiles, faces centred), name types "Riya" | UI taps, light whoosh |
| S4 AI song | 12.6–20.4 | "Tell us about them, and AI creates a song made just for them. Your language, your mood, your style." | **AI song, made for them** | Tell us about **them** / AI creates a **song** / made just for them / Your **language** / your **mood**, your **style** | Song v4: StepRail About·Sound·Feel·Idea; chips picked (Friend; Funny, Foodie; Hinglish, Bollywood pop; Happy, Female); cards slide with depth (86% + fade); "Make my song" → waveform plays | chip pops |
| S5 Speed | 20.4–25.2 | "Your video is ready in about a minute." | **Ready in about a minute** | Ready in **about a minute** | Making screen: bar glides 0→100 %, 4 steps tick (Getting everything ready · Adding your song · Syncing photos to the beat · Final touches), stopwatch ring closes | ticks, soft ding at 100 % |
| S6 Price | 25.2–29.4 | "Starting at just twenty-nine rupees." | **From just ₹29** (gold) | Starting at just **₹29** | Pay screen: glass price card, ₹ counter lands on 29, the 3 real ticks | soft shimmer |
| S7 Easy + share | 29.4–34.2 | "So simple, anyone can make one. Share it straight to WhatsApp or Instagram." | **So simple, anyone can** | So **simple** / anyone can make one / Share to **WhatsApp** / or **Instagram** | 3-phone fan: Home · English / हिन्दी sheet · Share panel (Instagram story / WhatsApp status tiles) + success burst | whoosh, confetti pop |
| S8 End card | 34.2–38.5 | "Geetzy. Songs that say it for you." | G Wave + **geetzy** · "Songs that say it for you" · GET IT ON Google Play | (none, the card says it) | Dark glow, lockup, official Play badge, trademark line small grey; bars do one last beat on the final chord; last 1 s still | final chord |

Note: S1 headline changed from "A song made just for them" to "Their photos. Their song." so it doesn't repeat S4.

## Voice direction (for the TTS take)
- One take for the whole script (same tone). Smile in the voice on S1 and S8; slightly slower + lower on "Meet Geetzy."
- Pauses: 0.4 s after "forget.", 0.3 s between "Pick a template." and "Add a few photos", 0.5 s before "Geetzy." at the end.
- Say "twenty-nine rupees" clearly; "WhatsApp" as "whats-app"; "Geetzy" as "GEET-zee" (geet = song).

## Music brief (ElevenLabs Music, 40 s, instrumental)
Premium cinematic tech-launch underscore, 100 BPM, warm modern pop with a light Indian touch (soft santoor / sitar
pluck motif, airy pads, gentle piano, subtle claps and a soft kick from bar 3), uplifting and elegant, no vocals,
small lift at 12.6 s (AI song) and 34.2 s (end card), clean resolving final chord at 38 s, studio mix.
