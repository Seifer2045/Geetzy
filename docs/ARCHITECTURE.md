# Architecture — Geetzy

AI song & video gifting app. A user picks an occasion template, adds 3–5 photos and a name,
gets a 15-second song video (AI song or their own trimmed song), pays per video, and shares it.

> App name: **Geetzy** (replaced the placeholder "Tarana" on 2026-11-17).
> Change it in one place: `mobile/src/config/brand.ts` (+ `app.json` name/slug).

---

## 1. Requirements

**Functional**
- Browse templates by occasion (Birthday, Anniversary, Couple, Festivals) and style (Bollywood, Retro, Gen Z)
- Template preview with name, ID and **dynamic price** from the API
- Upload 3–5 photos, enter recipient name / sender / fun fact
- Song: AI song (mood, singer, 3 versions, editable lyrics) **or** upload own song + trim to 15 s
- Background generation with progress, push when ready
- Watermarked preview → pay (Google Play Billing) → HD download / share
- Library of everything the user generated (videos, images, drafts)
- Profile, settings, logout, delete account

**Non-functional**
- Android first (Expo, TypeScript), iOS later from the same code
- Video ready in ~1–2 min; app usable while waiting
- Cost per video ≤ ₹2 at launch (price ₹29–₹99)
- Users 18+ (DPDP Act / Play Families policy)

**Constraints**
- Solo developer, ~8 weeks to v1
- Backend: Python FastAPI on DigitalOcean; AI models from Hugging Face

---

## 2. High-level design

```
┌────────────── Expo app (TypeScript) ──────────────┐
│ expo-router screens → hooks (React Query)          │
│        → src/api/client.ts ──┬── mock (now)        │
│                              └── HTTP (later)      │
│ zustand: auth, create-flow draft                   │
└───────────────┬───────────────────────────────────┘
                │ HTTPS (JSON) + presigned uploads
┌───────────────▼───────────────┐      ┌────────────────────┐
│ FastAPI (CPU Droplet, BLR)    │─────▶│ Postgres (Supabase)│
│  /templates /gifts /payments  │      └────────────────────┘
│  /uploads (presigned URLs)    │      ┌────────────────────┐
└───────────────┬───────────────┘      │ R2 / DO Spaces     │
                │ enqueue job          │ photos, songs, mp4 │
        ┌───────▼────────┐             └─────────▲──────────┘
        │ Redis queue    │                       │
        └───────┬────────┘                       │
        ┌───────▼──────────────────────────────┐ │
        │ Worker (Python)                      │ │
        │ 1 lyrics (template text / LLM)       │ │
        │ 2 song: ACE-Step 1.5 (MIT)           │─┘
        │    hosted API → own GPU Droplet later│
        │ 3 trim upload: FFmpeg -ss -t + fades │
        │ 4 render: FFmpeg template JSON 9:16  │
        │ 5 preview (watermark) + HD           │
        └──────────────────────────────────────┘
```

### Gift job states
`queued → writing_lyrics → composing → rendering → preview_ready → paid` (or `failed`)

The app polls `GET /gifts/{id}` every ~2 s while on the Making screen and gets a push
notification (expo-notifications) when the user leaves.

### API contract (mirrors `mobile/src/api/types.ts`)
| Method | Path | Purpose |
|---|---|---|
| GET | `/templates?occasion=&style=&q=` | list templates (price is dynamic) |
| GET | `/templates/{id}` | template detail |
| POST | `/uploads/presign` | presigned URLs for photos / song |
| POST | `/songs/ai` | generate AI song versions for a draft |
| POST | `/gifts` | create gift job (template, photos, names, song) |
| GET | `/gifts/{id}` | status + progress + preview URL |
| POST | `/payments/verify` | verify Play purchase token, unlock HD |
| GET | `/library` | user's videos / images / drafts |

---

## 3. ADRs

### ADR-019: Credits and a Razorpay plan (2026-12-28)
**Status:** Accepted for testing. Live money and the Play version are still to be decided.

**Context:** every video was free although each one costs ElevenLabs and Shotstack money. The Play closed test shares this backend and must stay free.

**Decision:** 1 video = 50 credits, first video free, ₹49 trial (100 credits, 7 days), then ₹299 a month by autopay (600 credits).
- **Server decides:** the app never sends a price, an amount or a balance.
- **One transaction:** `create_gift_charged` locks the wallet, takes the credits and makes the gift. `request_id` makes a retry return the same gift. A trigger returns the charge once when a gift fails.
- **One grant path:** checkout verify, webhook and re-sync all call `billing.sync()`, which reads Razorpay itself and grants once per payment id. A missed, repeated or late webhook does no harm.
- **Trial** = a subscription on the ₹299 plan that starts in 7 days, with a ₹49 upfront add-on.
- **Two pots:** plan credits end with the paid period; bonus credits (admin, scratch card) never end.
- **`CREDITS_MODE=off | optin | on`** keeps the Play test free on the same backend.
- **One render:** a prepaid gift renders in HD directly, with no watermarked preview.

**Options considered:**
| Option | Why not (now) |
|---|---|
| Google Play Billing | Needed for a Play version, but slower to test and Google takes a fee. Still open |
| Own monthly charging | We would store payment mandates and handle retries ourselves |
| One balance number without a ledger | No proof for support, and a repeated webhook could give credits twice |

**Consequences:**
- A Razorpay build must never go to Google Play (`app.config.js` blocks it).
- Account deletion and admin block/delete stop the autopay first, and fail if that is not possible.
- Setup and the list before real money: `docs/RAZORPAY_SETUP.md`.

### ADR-001: Two folders (`mobile/`, `backend/`) instead of a monorepo
**Status:** Accepted · **Date:** 2026-11-17

**Context:** Solo developer, two languages (TypeScript + Python), little shared code.

| | Two folders | Turborepo monorepo |
|---|---|---|
| Complexity | Low | Medium |
| Shared TS code | none needed yet | yes |
| Tooling | npm + pip | turbo + workspaces + pip |

**Decision:** Two folders. The API contract lives in `mobile/src/api/types.ts` and
`backend/app/schemas.py`; keep them in sync by hand (or generate TS from FastAPI's OpenAPI later).

**Revisit when:** a web app or admin panel needs the same TS types.

### ADR-002: Mock-first data layer with a single switch
**Status:** Accepted

**Decision:** All screens talk to `src/api/client.ts`. `EXPO_PUBLIC_USE_MOCK=true` (default)
serves `src/api/mock.ts` with realistic delays and a simulated job timeline.
Set it to `false` and `EXPO_PUBLIC_API_URL` to hit FastAPI. Screens never change.

### ADR-003: Server-side rendering of video
**Status:** Accepted

**Context:** ffmpeg-kit for React Native was retired; phone rendering is slow and drains battery.
**Decision:** Phone uploads photos and sends trim start/end only. FFmpeg runs in the worker.

### ADR-004: State management
**Decision:** React Query for server state (templates, gifts, library) + zustand for
client state (auth session, create-flow draft). No Redux.

### ADR-005: Styling
**Decision:** `StyleSheet` + typed theme tokens (`src/theme`). Motion with Reanimated,
illustrations with react-native-svg, celebration/ambient loops with Lottie.

### ADR-006: Payments
**Decision:** Google Play Billing (one-time consumables) mapped to **price tiers**
(₹29 / ₹49 / ₹99). Each template points to a tier, so prices stay dynamic without
creating a Play product per template. Server verifies the purchase token.

### ADR-018: Notifications, pop-ups and vouchers (2026-12-03)
**Decision:** push goes through **FCM HTTP v1 directly** (`providers/fcm.py`: service-account JWT → OAuth token, httpx, max 20 at once; no firebase-admin, no Expo push service). Everything else (inbox, pop-ups, rewards) comes from our API, so it works without Firebase.
**Data** (migration `20261218000000_notifications.sql`, RLS on, backend/admin only):
- `devices`: one row per FCM token, with the app version as `version_num`; `disabled_at` is set when FCM says the token is dead.
- `campaigns`: one row per admin message.
- `notifications`: the per-user inbox. `dedupe_key` is unique, so a retried pipeline step never pushes twice.
- `popup_states`: seen / closed / scratched, per campaign and user.
- `user_rewards`: discount vouchers. A free-HD prize goes to `profiles.free_credits` instead.

**Flows:**
- **Video ready / failed:** `pipeline._set_status` → `notify.gift_event` (best effort: an error never breaks the pipeline).
- **Admin push:**
  1. The admin inserts the campaign. The trigger `campaigns_dispatch` calls `/internal/campaigns/{id}/send` when it is due; the every-minute sweep calls `notify.send_due()` for scheduled sends and unfinished ones.
  2. `send_campaign` fans out the inbox once (`campaign_fanout`), then pushes page by page (`campaign_audience`, cursor = last device id) inside a time budget.
  3. A lease (`lease_until`) keeps it to one sender at a time.
- **Pop-ups are pulled, not fanned out:** `GET /popups?appVersion=` checks the audience and version and skips closed ones. A force update comes first.
- **Scratch:** `claim_scratch` is atomic and idempotent: the server rolls `win_chance` once and stores the result.
- **Vouchers at payment:**
  - `pricing.offer_price` = the highest tier at or below the discounted price; if there is none, the cheapest tier when it is below the price; 0 when free. `GET /gifts/{id}` returns it as `gift.offer`.
  - `/payments/verify` order: free template → credit/unlimited → voucher (`use_discount`, provider `voucher` when 0) → payment at the offer price.

**App:**
- `src/notifications/push.ts` (lazy `expo-notifications`, channel `geetzy`, tap → `data.route`);
- `PushPrompt` pre-prompt, `PopupHost` (scratch / update / info), `app/notifications.tsx`.

**Setup:** `docs/PUSH_SETUP.md`.

### ADR-017: Unsplash stand-in photos in template previews (2026-11-27)
**Problem:** previews (shown to users in Explore) had drawn silhouettes in every photo slot and looked empty.
**Decision:** `providers/unsplash.py` (search with `Client-ID`, `content_filter=high`, portrait) + `studio/sample_photos.py` (`query_for`: admin's `sample_query` or occasion + style words; `ensure_photos`: one search, saved in `templates.sample_photos` with credits, reused later, `download_location` pinged once per photo used). Video previews hotlink `urls.raw` with imgix `w/h/fit=crop&crop=faces`: one URL for full screen and one per frame of the design (`photo_variants`), so boxed photos get an exact, face-centred crop without our own cutting. Photo-template previews download slot-sized versions into the Pillow composite. Any Unsplash problem -> the drawn silhouettes; a preview never fails because of Unsplash. Gifts never use these photos.
**Rules (Unsplash API guidelines):** hotlink, track downloads, credit photographers (admin, under the preview, with utm links). Only the Access Key is used. **Limits:** demo app = 50 requests/hour; apply for production access before launch.

### ADR-016: Shotstack replaces JSON2Video; templates are Shotstack Edit JSON (2026-11-27)
**Status:** Accepted. Supersedes the JSON2Video parts of ADR-007, -014 and -015 (and the compact format of the Grok era).
**Decision:** every video (gift preview, HD after payment, admin template preview) is rendered by the **Shotstack Edit API**.
`video/shotstack.py`: `create_render` (`POST {SHOTSTACK_BASE}/{SHOTSTACK_ENV}/render`), `get_render` (`GET …/render/{id}`, used by the
sweep), the built-in fallback design. Shotstack calls `POST /webhooks/shotstack?secret=…&job=…[&type=template]` with
`{status: done|failed, url, error}`; in-between statuses are ignored. `SHOTSTACK_ENV=stage` (free sandbox, Shotstack watermark) now;
`v1` + a production key before launch. Key `SHOTSTACK_API_KEY` on the backend only; the admin's key test tries stage and v1.
**Templates:** `templates.movie_json` = Shotstack Edit JSON (`{"timeline": {"background", "fonts", "tracks": [{"clips": [...]}]}}`) with our
placeholders, validated and rendered by `video/shotstack_template.py`. Shotstack has no scenes, so: fewer photos than the design shows =
photos reused in turn; the timeline is stretched to `duration_sec`; the song is an audio clip (`trim` = own-song start, fades);
spoken name = `text-to-speech` clips at the song spec's slots (voice `NAME_VOICE`, default `Kajal`); gift previews get an html watermark
on the top track; output is always 1080×1920. Starters (`video/presets.py`) are written as scenes with z-ordered layers and compiled to
tracks. The analyzer (`reverse/design.py`) and "Fix with AI" (`services/json_fix.py`) speak the same format.
**Rules found with real stage renders (2026-11-27):** sizes are OUTPUT pixels (render at 1080×1920 or text overflows); first track = on
top; clips may overlap on one track; a boxed photo (`fit: cover` + width/height) works, but any zoom effect grows the whole box, so
boxed photos never zoom; html draws text but not CSS gradients/boxes, so decorations are `shape` clips (rectangle/circle, fill opacity,
stroke; a thick stroke in the scene colour masks a photo into a circle; `transform.rotate` works); slide effects drop a clip's own
position; Google Fonts load from `timeline.fonts` (TTF on github.com/google/fonts) and `font.weight` picks the weight.
**Migration:** gifts in flight with a frozen JSON2Video design use the live template's design (`pipeline.with_frozen_design`);
`scripts/convert_templates_to_shotstack.py` converted the saved native templates (html decorations dropped and listed) and set the
two compact-format ones to draft; the Birthday pack is re-made by `scripts/seed_birthday_pack.py`. Migration `20261207000000_shotstack.sql`.
**Open:** Shotstack pricing/credits per render and the production watermark-free output (paid plan); TTS voice list beyond `Kajal`.

### ADR-015: The background picture is drawn inside each scene; starters move (2026-11-25)
*(JSON2Video era; superseded by ADR-016.)*
**Problem:** a template preview was one flat pink→purple gradient for all 15 s: no photos, no text. The pasted JSON had `{{background}}` as a full-screen image in the movie-level `elements`, and with no upload it was filled with the studio's auto gradient. JSON2Video draws movie-level elements over every scene (z-index does not cross levels), so it covered the whole design. The renderer also auto-added that background at movie level.
**Decision:** `native_template.render` and `movie_template.render_template` draw `{{background}}` (written anywhere, or auto-added) as the first element of every scene at z -99. For native templates, `render_body.movie_body` fills `{{background}}` only when the admin uploaded a picture (`art_upload_path`). Otherwise the JSON's own scene colours and html glows are the background. The starters (`video/presets.py`) no longer have a movie-level picture. They now use animated text styles (003 word by word, 005 jumping, 006 revealing; not 004 letter by letter, which left names faint in a real render), photo zoom in and out in turn, seeded html sparkles, light rays and per-mood transitions. Regression test: `tests/fixtures/pasted_royal_birthday.json`.
**Rule:** never put a full-screen visual in movie-level `elements`. Only audio, voice, the watermark and small overlays go there.

### ADR-014: Templates are JSON2Video JSON; Grok only repairs them (2026-11-24, amended 2026-11-25)
*(Superseded by ADR-016: templates are now Shotstack JSON; the Grok-repairs-only rule stays.)*
**Amendment:** Grok (xAI) is back as a repairer only: admin button "Fix with AI" (`services/json_fix.py`): no call when the JSON is valid, max 2 tries with the validator's errors, result re-validated, shown to the admin before Save, daily cap. It converts a raw Editor export into our placeholders and fixes canvas / durations / transition names. The shared-song generator, animated clip and expert settings left the admin UI.
**Decision:** no Grok design, no AI background picture or clip (ADR-009, -010 and -013 are superseded). JSON2Video has no "design from a prompt", so the admin brings the design: a **starter template** from code (`video/presets.py`, five full designs) or **JSON pasted from the JSON2Video Editor**. It is stored in `templates.movie_json` and rendered for every gift by `video/native_template.py` (validate on save, render with placeholders, drop and stretch scenes, add song / name voice / watermark, force size, webhook and client data). The older compact format still renders. The admin preview plays the template with the ElevenLabs song (AI sample from the template's audio prompt, cached, or the admin's own song).
**Rules found with real renders (JSON2Video):** an `html` layer collapses to nothing unless its div has pixel sizes; an `image` with `resize: "cover"` ignores `width`/`height` (the photo spills out of its box), so boxed photos carry no `resize`; credits are per second at any resolution, so preview and HD both use 1080 x 1920 and only HD is high quality and watermark-free.
**Photos:** user photos still replace the placeholders, each cut to its frame with the face placed well (ADR-012). Frames come from the element's `width` x `height`.
**Cost:** nothing per template any more (no Grok). JSON2Video seconds per preview and per HD video; ElevenLabs once per song.
**Open:** the starters were rendered on a free JSON2Video plan (small JSON2Video.com mark); a paid plan removes it before launch.

### ADR-013: Different video templates per prompt: free layout, background picture, safe layers (2026-11-23)
**Problem:** a Grok design looked the same for every prompt and its title was invisible. Causes: the frame art (the whole background with transparent photo holes) was added movie-wide at z 10, above Grok's text (z 5) and over scenes without a photo; the movie JSON can only place photos and text (no petals, glow, bokeh); one example layout was copied; the old preview stayed in the row.
**Decision:** (1) renderer: text z is always >= 20, the frame is drawn only in scenes that have a photo (z 10), photos stay under it, and a template background picture is added when the JSON forgot it. This fixes existing templates at the next render. (2) New layout `free` ("Free design, no frame", first in the picker, the default): Grok chooses every photo box. (3) Grok also returns `background_prompt` (popped before validation, saved in `templates.bgimage_prompt` / `bgimage_suggested`); `services/bgimage.py` makes ONE 9:16 picture from it (xAI image API, admin click, synchronous, cap `XAI_IMAGE_JOBS_PER_DAY`, hash skip, logged as `ai_requests.kind='image'`) and stores it as the template's `art_upload_path`, so art, preview and gifts need no other change. (4) Four different example layouts, temperature 0.8, `PROMPT_VERSION` in the brief hash (a changed prompt designs the same brief again), and a new design clears the stale preview.
**Cost:** Grok chat once per click (unchanged); one image call per click; nothing per gift.
**Unverified:** xAI image endpoint fields / price (`providers/xai.generate_image`), and JSON2Video z-order of a background picture under photos and text.

### ADR-012: Every photo is cut for the frame it is shown in (2026-11-23)
**Problem:** photos come in any size and orientation; JSON2Video's `cover` crops around the picture's centre and our old sideways `pan` slid it further, so faces were cut or drifted out.
**Decision:** before a render, `services/photo_prep.py` cuts each photo once per distinct frame (`video/framing.py`): the frame's exact aspect, all faces (OpenCV YuNet, `video/faces.py`) together at 50% across / 40% from the top, clamped to the photo; no face = a numpy edge-and-contrast smart crop. Frames come from the same box logic the renderer uses (`movie_template.photo_frames`, `json2video.builtin_frames`, `render_body.photo_frames`), keyed `"{photo}:{w}x{h}"` at HD size, so preview and HD use the same file (`gift-media/{user}/{gift}/clean/…`, reused by retries). Any failure falls back to a clean full copy, then the original upload. User photos only zoom slowly; no `pan`.
**Why not sharp / ffmpeg:** sharp is Node-only (backend = Python on Vercel) and cannot find faces; ffmpeg cannot find faces. OpenCV's saliency lives in `opencv-contrib` (too big), so the smart crop is plain numpy.
**Unverified:** JSON2Video's centred `zoom` on an already-fitted image; YuNet on profile or tiny faces (they fall back to the smart crop).

### ADR-011: Personal song made on the phone, one per video (2026-11-23)
**Decision:** the song screen has Relationship, Nature (max 3), Language, Music style, Mood, Singer and a free "idea" box. "Make my song" calls `POST /songs/draft` (`api/songs.py`, `services/song_draft.py`); the prompt is built in code from ids and cleaned text (`services/song_prompt.py`: admin brief, who/what/fun fact, sound, fixed rules, user idea last). The user listens (`SongPlayer`, expo-video) and "Use this song" creates the gift with `draftId`; `create_gift` stores the draft's MP3 in `gift_songs.audio_path`, so the pipeline makes **no second ElevenLabs call**.
**Cost rules:** one song per create flow (the draft id is the primary key of `song_drafts`, claimed before the call, so a double tap cannot pay twice; HTTP 402 afterwards, a paid re-make comes later) · `SONG_DRAFTS_PER_DAY` per user (429) · song cache · a failed ElevenLabs call removes the draft row, so the try is not used · every real call is logged in `ai_requests`.
**Fallback:** a gift without a draft (old app) still gets its song made by the pipeline with the same prompt (`song_prompt.gift_prompt`).
**Unverified:** how well ElevenLabs follows language / name instructions, and which prompts it rejects (copyright errors become a friendly 422).

### ADR-010: Grok Imagine background clip with a replaceable photo window (2026-11-27)
**Decision:** the admin writes a prompt, xAI **Grok Imagine** makes ONE silent 9:16 clip per template (`services/bgvideo.py`, `providers/xai.py`). The prompt always asks for a flat green (#00B140) rectangle where the photo goes. The clip waits for the admin's approval as a *candidate*; "Use this clip" copies it to `templates.bgvideo_path`.
**Replaceable image:** a finished video cannot have pixels swapped, so JSON2Video puts the user photo UNDER the clip and keys the green out (`bgvideo_mode='window'`, box in `bgvideo_window`). After download the backend checks the window on 5 frames (`video/window_check.py`, PyAV + Pillow): clean rectangle, big enough, still. If it fails, the admin can use `overlay` mode (clip as background, photo on top in the layout box, transparent frame art `art.frame_only`). Every `{{photo_k}}` in the movie JSON is also a marker with a required `box`, and `render_template` refuses to output any leftover `{{...}}`.
**Why not wait inside one request:** xAI takes minutes, Vercel stops a request at 300 s. `start()` stores the xAI `request_id`; the minute sweep (`poll_running`) resumes the job (own 20-minute timeout, not the 6-minute rule).
**Cost:** once per template, never per gift · same prompt + settings = no call (`bgvideo_hash`) · daily cap `XAI_VIDEO_JOBS_PER_DAY` · logged as `ai_requests.kind='video'` · gifts freeze `bgvideo_path/mode/window` in `gifts.design`.
**Unverified (check on first real run):** xAI video model/fields, JSON2Video `video` element fields (`muted`, `loop`, `chroma-key`), credit use of video inputs.

### ADR-009: Grok writes the movie template JSON, once per template (2026-11-24)
**Decision:** the admin writes a design brief; **xAI Grok** returns a JSON *movie template* (`templates.movie_json`) that says which photo, text and sound goes where. JSON2Video renders that JSON for every gift. Grok runs only on the admin's "Generate with Grok" click (job `/internal/templates/{id}/movie`, started by the DB trigger like art/preview), never per gift.
**Format** (`backend/app/video/movie_template.py`): only `image`/`text`/`audio`; pictures and sound only as markers (`{{photo_1}}`, `{{audio}}`, `{{art}}`, `{{background}}`), text markers `{{name}} {{sender}} {{fun_fact}} {{occasion}}`; geometry as fractions of the canvas so one JSON renders at 540x960 and 1080x1920; the backend alone sets size, quality, webhook and export. A scene whose photo number is above the user's photo count is dropped and the rest stretched to keep the length.
**Safety:** Grok output is untrusted: strict validator (whitelists, no links, size limits), checked again on Save, and again when rendering; if a stored JSON ever fails, the gift uses the built-in design.
**Cost:** `movie_hash` (same brief + settings = no call), max 2 Grok calls per click (1 retry that shows Grok its errors), daily cap `XAI_CALLS_PER_DAY`, every call logged in `ai_requests` (kind `movie`).
**Layers:** `providers/xai.py` -> `services/movie_design.py` (generate) · `services/render_body.py` (template JSON or built-in) -> `video/json2video.py`.

### ADR-008: ElevenLabs songs, no Gemini (2026-11-23)
**Decision:** Gemini (lyrics, Lyria, AI art) and Loudly are removed. AI songs = **ElevenLabs Music**, one call per gift after "Use this song", exactly the video length (15 s), 64 kbps MP3. The admin's *audio prompt* (placeholders `{name} {sender} {fun_fact} {occasion}`) is sent as is; there is no lyrics step. Template art = admin upload, or a free gradient in the template colours (Pillow, no AI).
**Cost rules:** `song_cache` (same prompt = same MP3, never paid twice) · `render_jobs.input_hash` (identical render request is not sent twice) · preview and HD both 1080×1920 (Shotstack sizes are output pixels), HD only after payment · a template can have its own cropped song (`song_mode='fixed'`, free) · template preview uses that song instead of paying ElevenLabs.
**Layers:** `app/api/*` (routers) → `app/services/*` + `pipeline.py` (steps) → `app/providers/elevenlabs.py`, `app/video/shotstack.py` · `app/studio/*` (admin template jobs).
**Price:** `templates.custom_price_inr` (optional) is what the app shows and `create_gift` charges; Google Play bills the nearest `price_tiers` tier.

### ADR-007: Hosted APIs on Vercel + Supabase (replaces Droplet + Redis + FFmpeg + ACE-Step)
**Status:** Accepted (2026-11-18). Supersedes the hosting/worker parts of ADR-003 and §4 below.

**Context:** A solo developer should not run servers, queues or GPUs. Auth is already Supabase.
**Decision:**
- **API:** Python FastAPI on Vercel (`backend/`).
- **Data and files:** Supabase Postgres + Storage, schema in `supabase/migrations/`.
- **Song:** ElevenLabs Music (see ADR-008; was Gemini lyrics + Lyria, removed 2026-11-23).
- **Video:** Shotstack Edit API (was JSON2Video until 2026-11-27, see ADR-016).

**Consequences:**
- Vercel Python has no reliable "work after response", so Supabase drives every step: an insert trigger with `pg_net`, `pg_cron` every minute, plus the Shotstack callback. Steps are idempotent; the sweep retries (max 3) and polls renders.
- The app uploads photos/songs straight to Storage (RLS: own `{userId}/` folder only). All other data goes through the API, which checks the Supabase JWT (JWKS).
- HD is rendered only after payment, to save credits.
- Vendor lock-in and per-use cost instead of fixed server cost. Both are fine at launch volume.
- Full setup: `docs/BACKEND_SETUP.md`.

---

## ADR-020: Prices and paywall texts from the admin (2026-12-28)

**Context.** Prices were numbers in the backend and one Razorpay plan id in the environment, so a new price needed a deploy.

**Decision.** Table `billing_offers`: one row per published version (trial on/off, prices, credits, days, credits per video, EN + HI texts). The newest row is the offer; the prices of old rows never change. `subscriptions.offer_id` points at the row that was bought.
- **Subscribers keep their price and credits.** Payments and renewals are checked against the subscriber's own row (`offers.of(sub)`). Credits per video is the exception: it counts for everybody at once, and the admin page warns about it.
- **Razorpay plans cannot be edited**, so a new monthly price makes a new plan before the row is saved; the same price and credits reuse the old plan.
- **Nobody pays a price they did not see.** The app sends the `offerId` it shows; if it is old, `/billing/subscribe` answers 409 `offer_changed` and the app loads the new price first.
- Texts may hold `{credits} {videos} {days} {price} {cost}`. The autopay sentence and dates are never editable; they come from the numbers.

**Consequences.** The backend needs the migration `20261229000000_billing_offers.sql` before it is deployed. Price tests (A/B) would need a second "current" row.

## 4. Scale & cost (launch)
- **Vercel:** free / Pro plan, functions up to 300 s.
- **Supabase:** free / Pro plan (DB + Storage + Auth).
- **Song:** Lyria 3 clip ≈ $0.04 per gift (paid tier only).
- **Video:** Shotstack: free on the stage sandbox (watermarked); production renders use paid credits (check the current Shotstack pricing). One render for the preview + one for HD after payment. A 15 s render took ≈ 30 s on stage.
- **Storage:** delete source photos after 30 days (privacy + cost). TODO: a cleanup job.

## 5. What to revisit
- Google Play Billing purchase-token verification (`/payments/verify` is fake today)
- Paid Shotstack plan + `SHOTSTACK_ENV=v1` with the production key before launch (stage = watermark, testing only)
- Content moderation of uploaded photos/songs; report + takedown flow (`reports` table exists)
- If Shotstack/ElevenLabs cost or limits hurt: own FFmpeg worker / own music model behind the same pipeline steps
