# Geetzy: full app analysis (2026-12-05)

Covers the mobile app, the backend (API and pipeline), the database (32 migrations and the seed) and the admin dashboard. Read-only review: no code was changed.

**Health check (run 2026-12-05)**
- `mobile`: `tsc --noEmit` is clean.
- `admin`: `tsc --noEmit` is clean.
- Backend: `pytest` passes, 365 tests.
- Git: no secret files are committed; only the `.env.example` files are tracked.

How sure each finding is:
- ✅ = confirmed in the code. Every ⭐ item was checked by hand.
- 🟡 = likely.
- 🔍 = worth checking.

---

## 1. Fix first (merged, most important on top)

| # | Problem | Where | Why it matters | Fix |
|---|---|---|---|---|
| 1 ⭐✅ | **Fake payments.** With `ALLOW_FAKE_PAYMENTS=true`, any signed-in user gets HD free. The app sends no purchase token. | `backend/app/api/payments.py:41-47`, `mobile/app/create/preview.tsx:285` | Free HD for everyone. Blocks release. | Turn the flag off in production. Check the Google Play token and compare its product with the price or offer tier. |
| 2 ✅ | **No limit on gifts.** Each `POST /gifts` starts a paid Shotstack render. `song.type=ai` without `draftId` makes an ElevenLabs song per gift and skips the 5-a-day song cap. | `api/gifts.py:22-89`, `pipeline.py:152-163`, `create_gift` RPC | A script (or a bug loop) can run up an unlimited Shotstack + ElevenLabs bill. | Daily gift cap per user inside `create_gift`. Refuse `ai` songs without a `draftId`. |
| 3 ⭐✅ | **Paying twice / two HD renders.** `verify_payment` checks the status, then `consume_credit`, then `mark_paid`. None of it is atomic, and `mark_paid` has no `where status='preview_ready'`. The sweep (step 4) can also start a second HD render while `mark_paid` is still preparing photos, because the `render_jobs` row is inserted only after `prepare_photos`. | `api/payments.py:17-47`, `pipeline.py:247-259, 328-341, 383-392` | A double tap or retry takes 2 credits, writes 2 payment rows, starts 2 paid HD renders and counts 2 sales in stats. If `mark_paid` fails after `consume_credit`, the credit is lost. | One SQL function: lock the gift `FOR UPDATE`, check `preview_ready`, take the credit or voucher, insert the payment, set `paid`, all in one transaction. Insert the HD `render_jobs` row first, behind a partial unique index on `(gift_id, kind)` where status is pending or running. Unique index on `payments(gift_id)` where `status='verified'`. |
| 4 ⭐✅ | **Account deletion leaves face-cropped photos and personal songs.** `remove_folder` goes only 2 folders deep; the crops are in `{user}/{gift}/clean/` (3 deep). Songs in `gift-media/cache/` are never removed. | `backend/app/db.py:53-64`, `services/photo_prep.py:47-51`, `services/songs.py:34` | Breaks the privacy policy and the DPDP Act. | Make `remove_folder` recursive. Delete the user's song files. |
| 5 ⭐✅ | **Anyone can read every template, drafts included.** The RLS rule checks only `is_active`, and drafts are active. It exposes `movie_json`, all prompts, prices and sample photos. | `supabase/migrations/20261118000000_init.sql:326-327` | Anyone with the anon key from the APK can copy unreleased designs. The app never reads tables directly. | Drop the policy (or add `status='published'`). |
| 6 ⭐✅ | **Name bug.** `firstName` uses `split(/s+/)` (the letter "s") instead of `/\s+/`. | `mobile/src/store/createFlow.ts:16` | "Suresh Kumar" → "Sure", "Vikas" → "Vika", and this prefills the name that goes **into the video**. | `/\s+/`. One-character fix. |
| 7 ✅ FIXED 2026-12-05 | **Phone login is fake even in real mode.** → Now only test number 9999999955 / OTP 123456 signs in, with a real Supabase session (`POST /auth/phone`); every other number is declined. Was: The button always shows; `signInWithPhone` makes a demo user with no Supabase session. | `mobile/app/(auth)/login.tsx:73`, `src/store/auth.ts:57-60` | Every call then gets a 401 and the app looks broken (a Play reviewer could hit this). | Hide the phone button when real auth is on, until real OTP exists. |
| 8 ✅ | **The create flow is not reset**, so the last gift's photos, names, date and "for whom" leak into the next one. `reset()` runs only from preview's `finish()`, or when a *different* template is picked. | `mobile/app/create/preview.tsx:294`, `create/template/[id].tsx:150`, `making.tsx:142,143,238`, TabBar "+" | Wrong photos or names in a new gift; the who-is-it-for sheet never shows. | Call `reset()` whenever a new flow starts (TabBar +, Home, Explore, templates). |
| 9 ✅ | **Sign-out leaves the last user's data.** The React Query cache, create flow, popup queue and cached HD videos are not cleared. The `['library']` key has no user id. | `mobile/src/store/auth.ts:62-68`, `src/api/hooks.ts:16` | On a shared phone, user B can briefly see A's library, popups and half-made gift. | In `signOut`: `queryClient.clear()`, `createFlow.reset()`, clear the popups, delete the cached videos. |
| 10 ✅ | **Going back after a gift is created makes a duplicate gift and throws away the song.** `useStartGift` clears `songDraft`; "Change song or photos" and the hardware Back go back to song/details. | `mobile/src/hooks/useStartGift.ts:376`, `preview.tsx:473` | A new ElevenLabs song (uses up the daily cap), a second paid render, and an orphan unpaid gift. | Keep `songDraft`/`draftId` until payment or reset. Block Back on the making screen. |
| 11 ✅ | **A paid user can be left without HD forever.** After 3 HD errors the gift is skipped with no alert. Step 4 is an unordered `limit(5)`, so 5 failed gifts block all others. | `backend/app/pipeline.py:383-387` | The customer paid and never gets the video. | `hd_failed` state + admin alert + push. Order by `updated_at` and leave out gifts that already failed 3 times. |
| 12 ✅ | **The paid HD can use a different song from the preview.** The gift snapshot (`DESIGN_KEYS`) does not freeze `song_mode`, `default_song_path` / `start_sec`, `song_source`, `song_instrumental` or `layout_id` / `art_*`. | `backend/app/pipeline.py:64`, `create_gift` in `20261216000000_for_self.sql:152-157` | If the admin regenerates the song or changes the mode, the HD differs, or fails with "Gift is missing its song" after payment. | Add these keys to the snapshot and to `DESIGN_KEYS`. |

---

## 2. Database (Supabase)

### What exists (final state)

**Extensions:** pg_net, pg_cron, pg_trgm.

**Enums:**
- occasion
- template_style
- gift_status (still has `writing_lyrics`, `composing`)
- song_source, song_mood, song_singer
- render_kind, render_status
- payment_status, report_status

**Sequence:** `gift_code_seq` (gift codes `GFT-2001…`).

**Tables:** 28, all with RLS on. Only 4 have read policies: `profiles` (your own row), `templates` (active), `categories` (active) and `price_tiers` (active). Everything else is reachable only with the backend's secret key.

| Table | What it holds |
|---|---|
| profiles | One per auth user (cascade). `free_credits` ≥ 0, `unlimited_until`, `blocked_at`, `push_enabled`, `my_dates`, `app_language`, `birth_date`, `onboarded_at`. Trigram search indexes. |
| price_tiers | Play products (₹29/39/49/99), unique `play_product_id`. |
| templates | Text id `TPL-…`. Tier, category and layout FKs. Many checks (duration 5–60, photos 1–10, `song_mode` is ai/upload/fixed/none, `custom_price_inr` 0–9999, `status` is draft/published). Triggers: updated_at, `templates_sync_category`, `templates_publish_guard`, `templates_dispatch`. |
| categories / layouts | Categories with unique slug; photo layouts (slot JSON). |
| gifts | User (cascade), template (restrict), names, `for_self`, birth day/month/year, status, progress, `price_inr`, frozen `design`, media paths, `deleted_at`. The insert trigger calls the backend. |
| gift_photos / gift_songs | Photos (positions 0–9), one song per gift. |
| song_drafts / song_cache | Personal-song drafts (`template_id` has no FK); ElevenLabs cache by prompt hash. |
| render_jobs / template_preview_jobs | Shotstack jobs (`provider_project_id` unique). |
| payments | `purchase_token` unique, `provider` is free text, cascades from gift and from user. |
| ai_requests | Cost log (kinds: lyrics, song, image, movie, video, analyze, download). |
| reports, admins, credit_grants, api_providers, admin_audit_log, daily_stats | Admin and back-office data. |
| video_analyses | Analyzer jobs: stage, trim, crop, direction, audio_path. |
| template_tags / home_templates | Tags for the app; the ordered Home list. |
| devices | FCM tokens (unique), app version. |
| campaigns / notifications / popup_states / user_rewards | Push and pop-up campaigns, inbox (dedupe_key, archived/deleted), pop-up seen/closed/scratched, vouchers. |

**Functions:** every SECURITY DEFINER function sets `search_path=''`.
- **Gifts:** `create_gift` (service only).
- **Credits and rewards:**
  - `consume_credit` → `'unlimited'` / `'credit'` / null
  - `claim_scratch` (idempotent, `FOR UPDATE`)
  - `use_discount` (one conditional UPDATE)
- **Admin:** `admin_grant`, `admin_overview`, `admin_reorder` (4 tables), `refresh_daily_stats`, `admin_campaign_stats`.
- **Campaigns:** `user_in_audience`, `campaign_audience`, `campaign_fanout` (locks the campaign).
- **Backend calls:** `call_backend` (reads Vault `backend_url` + `internal_secret`, pg_net POST with a 300 s timeout).
- **Not locked down:** `increment_made_count` and `version_num` have no revoke.

**Trigger functions:**
- `handle_new_user`, `set_updated_at`
- `dispatch_gift`, `dispatch_template_job` (art, preview, song), `dispatch_video_analysis`, `dispatch_campaign`
- `templates_sync_category`, `templates_publish_guard`

**Cron:**
- `geetzy-sweep`: every minute → `/internal/sweep`.
- `geetzy-daily-stats`: at :07 every hour.

**Storage:**

| Bucket | Access | Size limit | Rules |
|---|---|---|---|
| gift-uploads | private | 25 MB | Users insert, read and delete only in their own `{uid}/` folder. |
| gift-media | private | 50 MB | Service only. |
| template-media | **public** | 50 MB | Signed uploads. |
| reference-videos | private | 100 MB | Service only. |

### Problems
1. ✅ Payments are not tied to a gift and there is no unique "verified" payment per gift (see §1 #3).
2. ⭐✅ Templates are readable by anyone (see §1 #5).
3. ✅ The snapshot misses the song fields (see §1 #12).
4. 🟡 **`templates_publish_guard` runs on every update, not only when the template is published.** "Generate preview / art / song" on a *published* template sets `queued`, and the guard throws `template_not_ready` (raw error in the admin). Fix: check only when the status changes to published.
5. ✅ **`campaign_fanout` with a version range** has no `d.disabled_at is null`, so dead phones count. It also cannot use the partial index, so it scans devices once per profile and will time out as users grow, then retry every minute. Fix: add the condition and an index on `devices(user_id, version_num)`.
6. ✅ **The `never_paid` segment** counts ₹0 payments (free, credit, voucher) as "paid". Fix: `amount_inr > 0`.
7. 🟡 **`claim_scratch`:**
   - A discount reward with neither, or both, of percent/amount off breaks the `user_rewards` check, so every claim fails.
   - `if not user_in_audience(...)` lets a NULL through. Use `coalesce(...,false)`.
8. 🔍 **Payments cascade-delete** with the user and the gift, so refund, chargeback and GST records are lost when an account is deleted. Use `on delete set null`.
9. ✅ **Foreign keys without indexes:** `gifts.template_id`, `notifications.gift_id`, `ai_requests.gift_id`, `reports.gift_id`, `user_rewards.gift_id` and `.campaign_id`, `credit_grants.admin_id`. They slow account deletion and template deletion.
10. 🔍 **The sweep can overlap itself:** pg_net is async and a sweep can take more than 60 s. `cron.job_run_details` also grows about 1,440 rows a day with no clean-up.
11. ✅ **Hygiene:**
    - Revoke `increment_made_count` from anon and authenticated.
    - Add `set search_path` to `create_gift`, `set_updated_at`, `templates_sync_category` and `templates_publish_guard`.
    - No per-user quota on `gift-uploads`.
    - Users can delete their photos while a gift is still rendering.
    - The analyzer's copied reference audio (`templates/_incoming/song-*.wav`) sits in the **public** bucket and is never cleaned up.
12. 🔍 **Production may differ from these files:** `20261215` (Anthropic) is marked "not yet applied", and `20261214` was partly applied. Compare `supabase_migrations.schema_migrations` with the folder.

---

## 3. Backend API (FastAPI on Vercel)

### Endpoints

**Public (no login, CDN-cached 60 s):**
- `GET /`, `/health`
- `GET /templates?occasion&style&q&category&outputType&limit≤200`
- `GET /home`, `/categories`, `/templates/{id}`

**Signed in (Supabase JWT):**

| Endpoint | What it does |
|---|---|
| `POST /gifts` | Checks paths, template, date and song mode → RPC `create_gift`; can save `my_dates`. |
| `GET /gifts/{id}` | The gift, plus the best voucher offer. |
| `GET /library` | Up to 100 gifts with signed poster and preview links. |
| `GET /me`, `PATCH /me`, `POST /me/onboarding` | Profile, settings, onboarding. |
| `DELETE /me` | Deletes the storage folders, then the auth user. |
| `POST /songs/draft` | One ElevenLabs song per draft id, 5 a day. |
| `POST /payments/verify` | Free → credit → voucher → (fake) pay → `mark_paid`. |
| `POST /devices`, `DELETE /devices/{token}` | Push tokens. |
| `GET /notifications?box=`, `POST /notifications/read`, `/archive`, `/delete`, `/restore` | Inbox. |
| `GET /popups?appVersion=`, `POST /popups/{id}/seen`, `/close`, `/scratch` | Pop-ups and scratch cards. |
| `GET /rewards` | Credits and vouchers. |

**Internal (`x-internal-secret` header, compared in constant time):**
- `POST /internal/gifts/{id}/run`
- `/internal/templates/{id}/art`, `/preview`, `/song`
- `/internal/analyses/{id}/run`
- `/internal/song/validate`, `/movie/validate`, `/movie/fix`
- `GET /internal/presets`, `/presets/{id}`
- `/internal/campaigns/{id}/send`, `/test`
- `/internal/sweep`

**Webhook:** `POST /webhooks/shotstack?secret&job&type` → `pipeline.on_render_done` or `studio.on_template_preview_done`.

**Helpers:**
- `auth.py`: JWKS verify (ES256/RS256/EdDSA, `aud=authenticated`) with a fallback for old HS256 keys; `current_user`, `require_internal`, `check_webhook_secret`.
- `db.py`: client, `one`, `signed_url` / `signed_urls` (1 h), `upload_bytes`, `remove_folder`, `public_url`.
- `i18n.py`: `LanguageMiddleware` + `tr()`.
- `placeholders.py`: `fill`, `strip`, `used_keys`, `drop_signoff`.

**Environment variables:**
- Required: `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `SHOTSTACK_API_KEY`, `INTERNAL_SECRET`, `WEBHOOK_SECRET`.
- Shotstack: `SHOTSTACK_ENV` (v1), `SHOTSTACK_BASE`.
- Songs: `ELEVENLABS_API_KEY`, `ELEVENLABS_MODEL` (music_v1), `NAME_VOICE` (Kajal), `SONG_DRAFTS_PER_DAY` (5), `SONG_JOBS_PER_DAY` (30).
- AI: `ANTHROPIC_API_KEY`, `AI_MODEL` (claude-haiku-5-5), `AI_DESIGN_MODEL` (claude-opus-5-5), `AI_EFFORT` / `AI_DESIGN_EFFORT` (medium), `AI_DESIGN_SPEED` (standard), `AI_FIX_CALLS_PER_DAY` (30), `ANALYSES_PER_DAY` (0).
- Other: `UNSPLASH_ACCESS_KEY`, `FIREBASE_SERVICE_ACCOUNT`, `ALLOW_FAKE_PAYMENTS` (false), `PUBLIC_BASE_URL`, `PLAY_STORE_URL`.

### Checked and fine
- Every user route filters by `user.id`; no user can open another user's gift (no IDOR).
- `check_own_path` blocks other folders and `..`.
- Handlers are sync, so they run in the threadpool.
- The CDN-cached catalogue has no per-user or Hindi text.
- `maxDuration` 300 matches the pg_net timeout.

### Problems
1. Items §1 #1, #2, #3 and #4.
2. 🟡 **The daily song cap can be beaten** with parallel requests (count, then insert). `services/song_draft.py:73-89`. Do the count and insert in one locked SQL function.
3. 🔍 **Webhook secret:**
   - It is in the callback URL query string, so it is stored at Shotstack and written to Vercel logs.
   - `check_webhook_secret` does not refuse an **empty** `WEBHOOK_SECRET`. Then anyone can post a fake "done" with any `url`, which the backend downloads (SSRF).
   - Fix: refuse an empty secret, use a per-job HMAC token, check the job id and the URL host.
4. 🟡 **The HS256 fallback turns a bad token into a 500** instead of a 401, and calls Supabase Auth on every bad token. `auth.py:30-35`.
5. 🟡 **Non-UUID ids give 500s** (Postgres `22P02`). Type the ids as `uuid.UUID`.
6. 🟡 **A render callback that arrives twice** (webhook + sweep poll) downloads and uploads twice and runs `increment_made_count` twice. Claim the job with a conditional update first.
7. 🔍 **A song draft is not checked against its template:** a 15 s draft can be reused on a 30 s template.
8. **Smaller security points:**
   - A non-ASCII secret makes `compare_digest` raise, so the request gets a 500.
   - `/popups/{id}/scratch` skips `ensure_active`, so blocked users can still scratch.
   - `/devices` lets anyone take over any FCM token.
   - `/docs` and `/openapi.json` list every internal route publicly; turn them off in production.
   - CORS is `*`.
9. **Old apps can still send `lyrics`** (600 characters, no moderation), and it is drawn on the built-in design. Stop storing it.

### Contract drift (`schemas.py` ↔ `mobile/src/api/types.ts`)
- **`Reward`:** the backend sends one flat model where every field can be null. The app uses a union with `credits: number` and `expiresAt: string`.
- **`LibraryItem.occasion`:** `str` on the backend, `Occasion` in the app.
- **`VerifyPaymentInput.purchaseToken`:** missing in the app.
- **No TS types** for the ids inputs. The backend needs 1–200 ids, so an empty list gets a 422.
- **`AiSongInput.lyrics`:** required in TS but unused.
- **`Me.onboarded`:** defaults to `false` on the backend, but the app comment says a missing value means done.

---

## 4. Backend pipeline (songs, video, analyzer, notifications)

### How it flows

**Gift:**
1. The insert trigger, or the sweep, calls `/run`. `run_gift` claims the gift (queued → composing).
2. If needed it makes the ElevenLabs song, sets `rendering`, then `start_render("preview")`. That step prepares the photos (face crop) and calls Shotstack.
3. The webhook or the sweep poll calls `on_render_done` → `preview_ready` (inbox + push).
4. `/payments/verify` → `mark_paid` → `paid` → HD render → `hd_path`.
5. Failures re-queue up to 3 times, then `failed`.

**Template song:** the admin sets `song_status=queued` → `song_design.generate` (claim, cap, cache) → `fixed` + `song_json`.

**Analyzer:** prepare → analyze (OpenCV) → crop stop or design (Claude vision) → review → repair (`json_fix`) → done. A running job errors out after 7 min.

**Notifications:** gift events go through `notify.gift_event` (dedupe key). A campaign insert → `/send` (lease) → fan-out → pages of 500. The sweep continues the work within a 40 s budget.

### Modules (main functions)
- **pipeline:** `with_frozen_design`, `_set_status`, `run_gift`, `_make_song_and_render`, `_compose_photo_template`, `start_render`, `on_render_done`, `mark_paid`, `sweep`.
- **services:**
  - Songs: `songs.get_or_make_song`; `song_draft.make_draft` / `approved_draft`; `song_prompt.build_user_prompt` / `gift_prompt`; `song_design.build_spec` / `make` / `ensure` / `generate`.
  - Render: `render_body.movie_body`; `photo_prep.prepare_photos`.
  - Dates and money: `birthday.valid` / `birthday_values` / `date_kind`; `pricing.effective_price` / `offer_price`; `rewards.best_offer` / `use`.
  - AI: `json_fix.fix`.
  - Notifications: `notify.push_user` / `gift_event` / `send_campaign` / `send_due` / `send_test`.
- **providers:**
  - `elevenlabs`: `build_prompt`, `compose_song`, `song_hash`.
  - `claude.chat_json`.
  - `unsplash`: `search_portraits`, `track_download`, `sized_url`.
  - `fcm`: `message`, `send_many`.
- **video:**
  - `shotstack`: `create_render`, `get_render`, `build_movie`, `watermark_track`, `audio_clip`, `voice_clip`.
  - `shotstack_template`: `validate`, `heal`, `render`, `uses_birthday` / `uses_year`.
  - Photos: `framing`, `faces` (YuNet), `poster`, `watermark`.
  - Songs and fonts: `song_spec`, `fonts`.
  - `presets` (starter designs).
- **studio:**
  - `service`: `run_art`, `run_preview`, `on_template_preview_done`, `sweep_templates`.
  - Also: `sample_photos`, `layouts`, `compose`, `art`, `imaging`, `samples`.
- **reverse (analyzer):**
  - `service`: `run`, `_analyze`, `_design`, `_review`, `_repair`, `sweep`.
  - `analyze.analyze` (OpenCV measuring).
  - `design.build` + safety nets.
  - `frame.detect_frame`.
- **scripts:** `seed_birthday_pack`, `make_posters`, `convert_templates_to_shotstack`, `wipe_old_files`.

### Problems
1. Items §1 #2, #3, #11 and #12.
2. ✅ **Render jobs that never finish:** when `get_render` raises (for example a 404), the sweep does `continue` and never applies the 20-min timeout. The gift stays `rendering` forever. With 10 or more such jobs, the unordered `limit(10)` starves real jobs. The same pattern is in `studio/service.py:306-310`. Fix: apply the timeout in the except branch and order by `created_at`.
3. ✅ **A gift can be stuck in `rendering` with no job:** the status is set before the job insert, and the sweep rescues only composing. A function killed at 300 s or out of memory = stuck forever. `pipeline.py:165, 349`.
4. 🟡 **The analyzer can lose a paid Claude design:** it saves only after `_review`, so if Vercel kills it at 300 s, Retry pays again. The stream timeout is per read, not total. Save the first design first; add a wall-clock deadline.
5. ✅ **Users block the admin's "Generate song":** the admin's song cap counts every user's draft songs too (`song_design.py:36-40`). Add `.is_("user_id","null")`.
6. ✅ **The preview watermark is weak:** a 45%-opacity band at 8–18% of the height on a full 1080×1920 video. Easy to crop or screen-record, then never pay. Use a diagonal or tiled watermark, and/or a lower preview resolution. `video/shotstack.py:113-124`.
7. ✅ **`drop_signoff` removes too much:** "Happy birthday, my love," becomes "Happy birthday, my", and "Love!" is deleted. It also never cleans html clips. `placeholders.py:39-50`.
8. ✅ **Silent fallback:** any template render error gives a generic built-in video with only a log line. `render_body.py:59-60`. Mark the gift or alert the admin.
9. 🟡 **`fonts.reachable` caches `False` forever** per warm instance: one GitHub 429 removes a font from every later gift. `fonts.py:16-24`.
10. 🔍 **`" ".join(split())`** removes line breaks in text clips. `shotstack_template.py:421`.
11. 🔍 **A Shotstack create timeout (30 s)** can leave a paid orphan render, and the retry starts another one.
12. **Small issues:**
    - A campaign that keeps failing is retried every minute forever.
    - Full-size image decode in 4 threads; a crafted huge PNG can run out of memory.
    - AI preview songs have no cap.
    - The preview prompt says "female vocals" even when the song is instrumental.
13. ✅ **Cold start:** `cv2` is imported at the top level (`video/poster.py:9`, `reverse.analyze`), so OpenCV loads on every cold start, even for the public catalogue. Import it lazily.
14. ⚠️ **`scripts/wipe_old_files.py` deletes ALL user uploads and media if it is run again.** Delete it or add a guard.

### Checked and fine
- User text is HTML-escaped in Shotstack html clips.
- User data never goes to Claude.
- `run_gift`, studio jobs, song generation and campaigns are claimed atomically.

---

## 5. Mobile app (Expo)

### Screens
- **Start and login:**
  - `_layout`: fonts, settings, persisted query cache, auth, notifications, splash, AlertHost.
  - `index`: chooses login or tabs.
  - `(auth)/login`: Google + phone (mock). `(auth)/phone`.
  - `onboarding`: name, date of birth, language.
- **Tabs** (`(tabs)/_layout`: auth + onboarding gate, PopupHost, PushPrompt, TabBar):
  - Home: Top templates, bell, categories.
  - Explore: catalogue, filtered on the phone.
  - Library: gifts → making or preview.
  - Profile: push toggle, language, support, legal, delete account.
- **Other screens:** `notifications` (Inbox / Archived, swipe, undo), `terms`, `privacy`.
- **Create flow:** `templates` → `template/[id]` (+ `watch`) → `details` → `song` (AI steps / template song / upload) → `trim` → `making` (smooth progress) → `preview` (pay, share).

### API and state
- **API calls:** every screen goes through `src/api/hooks.ts` → `client.ts` (mock or http); the endpoints are as in §3. Public catalogue calls are sent without the token.
- **Stores:**
  - `auth`: only the demo user is persisted.
  - `settings`: language, onboarded users (persisted).
  - `createFlow`: the draft (not persisted).
  - Popup queue, alert queue, undo toast.

### Problems
1. Items §1 #6, #7, #8, #9 and #10.
2. ✅ **A song made before the names change keeps the old name:** Edit → change "Priya" to "Anu", and the old draft is still used. Clear the draft when names or for-whom change.
3. ✅ **No error states, endless spinners:**
   - `template/[id].tsx:121` and `preview.tsx:254`: a bad or removed id is a dead end with no back button.
   - Making crawls to 97% forever on a fetch error.
   - Library, Explore and templates show "empty" when the request failed.
   - `fetch` has no timeout.
4. 🟡 **Mock mode is the default:** `useMock` is on unless the variable is exactly `'false'`, and `apiUrl` defaults to localhost. A release build without `.env` = fake app. Default to real mode in release builds and stop when keys are missing.
5. 🟡 **React Query is not wired to AppState:** gift polling (3 s) and notifications keep running in the background; nothing refreshes when the app comes back.
6. 🟡 **Push taps:**
   - A tap during the create flow → the preview's back resets the draft.
   - `tabsReady` is never reset on sign-out.
   - `unregisterDevice` deletes the saved token *before* the server call, so if it fails, user A's pushes keep arriving.
7. ✅ **Library:**
   - Hard-coded "₹49".
   - Buttons that do nothing: Rename, Delete, search, sort, the Explore filter, the mic icon, Profile "Payment history".
   - The template "save" heart is local only.
8. 🟡 **Photos:**
   - Picking the same photo twice is not deduplicated (duplicate keys).
   - Upload decodes full-size photos all at once (out-of-memory risk on cheap phones).
9. ✅ **Long grids look empty:** the entry delay is `i*60` with no cap, so card 100 appears about 6 s late. Cap it as Notifications does.
10. 🔍 **Races:**
    - Archive then Undo can apply in the wrong order.
    - A video download that was cut short is reused forever.
11. **Speed:**
    - `useMakingProgress` re-renders every 100 ms.
    - Trim updates state on every pan frame.
    - Details and song read the whole store with no selector.
    - Memoised cards get new handlers each render.
    - `PreviewMedia` re-downloads when the signed link changes.
    - Home, Explore and Library are not virtualized.
12. ✅ **Rule breaks (CLAUDE.md):**
    - About 240 hard-coded colours: Illustrations 35, song 12, ScratchCard 11, library 11, trim 10, plus making, preview, profile and details.
    - Hard-coded text: "HD", "1080p", 'Priya', 'R', the English Google error, mock messages.
    - `PopupHost.tsx` and `push.ts` call the API without `hooks.ts`.
    - Clean: no `Alert.alert`, no raw `Inter_` names, no RN KeyboardAvoidingView, no emoji.
13. **Config:**
    - The cache buster has no app version.
    - `brand.version` is hard-coded to 1.0.0.
    - No `android.versionCode`.
    - `@types/react` and `typescript` are in dependencies.
    - `expo-build-properties` is installed but not in plugins.
    - No secrets in `EXPO_PUBLIC_*`.
14. **Dead code:**
    - `utils/lyrics.ts`, `components/Select.tsx` (no callers found; CLAUDE.md still lists it), `hooks/useTypewriter.ts`.
    - `createFlow` fields `lyrics`, `version`, `retriesLeft`.
    - Exports `discountPercent`, `buildSupportMailto`, `Pad`.

---

## 6. Admin dashboard (Next.js)

### How it works
- **Login:** `/login` signs in with email and password, then checks the `admins` table.
- **Middleware:** only checks that *some* Supabase user is signed in.
- **Admin check:**
  - Pages call `requireAdmin()`.
  - All 48 server actions call `assertAdmin()` (except login and logout).
  - Roles: super and support.
- **Secrets:** the secret key is `server-only`, and there is no `dangerouslySetInnerHTML`.

**Pages:**
- `/` overview
- `/users`, `/users/[id]` (grant, block, clear credits, delete)
- `/templates`, `/photo-templates`, `/templates/new` (`?analysis=`), `/templates/[id]`
- `/home-screen`, `/tags`, `/categories`
- `/notifications`, `/notifications/new`
- `/analyzer`, `/analyzer/[id]`
- `/api-keys` (super), `/audit`

**Actions:**
- **Templates:** `saveTemplate`, `createUploadUrl`, `generateArt/Preview/Song`, `newSamplePhotos`, `setPublished`, `setTemplateActive`, `reorderTemplates`, `deleteTemplate`, `getStudioStatus`, `listPresets` / `loadPreset`, `fixMovie`, `validateMovie`.
- **Analyzer:** `createAnalysisUpload`, `startAnalysis` / `startPrepared`, `retrim`, `retry`, `redesign`, `setDirection`, `confirmCrop` / `recrop`, `delete`, `getStatus`.
- **Notifications:** `createCampaign`, `sendTestToMe`, `cancelCampaign`, `endPopup`, `searchUsers`.
- **Users:** `grant`, `resetGrant`, `block`, `deleteUser`.
- **Categories, tags, home:** save, reorder and delete for categories and tags; add, remove, set tag and reorder for home.
- **API keys:** `rotateKey` (test → Vercel env → redeploy, stores `last4`), `checkKey`.
- Every action writes `admin_audit_log`.

### Problems
1. 🟡 **The Overview page has no `requireAdmin()` of its own:** it relies on the shared layout, and the middleware lets any app user through. Add the check to the page; optionally check `admins` in the middleware. `admin/src/app/(dash)/page.tsx:34`.
2. ✅ **Redirect loop** for a signed-in non-admin: `requireAdmin` → `/login`, and the middleware → `/` (ERR_TOO_MANY_REDIRECTS). Sign out before redirecting.
3. ✅ **Price picker:** the hidden old `custom_price_inr` overrides the tier choice, and there is no field to set or clear a custom price, so **free templates can't be made from the UI**. `TemplateStudio.tsx:152`, `templates/actions.ts:128,158`.
4. ✅ **Saving a published template can silently unpublish it** (including a mere `sample_query` change). Warn first, or keep the old preview. `templates/actions.ts:197-219`.
5. ✅ **A scratch-card pop-up to "All users"** (up to 10 free HD each, 100% win) or a segment send needs no "SEND" confirmation, and support admins can do it. Require SEND, and make reward campaigns super-only.
6. 🟡 **Drag-and-drop rollback** can show the wrong order after two quick drops. Block dragging while saving, or refresh on error.
7. 🟡 **Deleting a user** removes files one by one before deleting the auth user, with no `maxDuration`, so it can time out half-done.
8. ✅ **No confirm dialog** for delete template, unpublish, delete category, block user, clear credits, or remove from Home.
9. ✅ **A template on an inactive price tier can't be saved:** the page shows all tiers, but the save accepts only active ones.
10. **Smaller issues:**
    - The store link accepts `javascript:` / `intent://` URLs.
    - Unchecked cursor in PostgREST `or` filters.
    - `CategoryForm` resets during render.
    - `previewKeys` misses `song_instrumental`.
    - The analyzer's suggested `style` is dropped.
    - Support admins can delete tags.
    - The login error says "not an admin" and shows the password length.
    - `MAX_VIDEO_MB=100` is above the Free plan's 50 MB cap.
11. **Leftovers:**
    - StudioPanel says previews are "free on the stage sandbox"; they are **paid** since 2026-11-29.
    - `docs/ADMIN_SETUP.md` still describes Grok / `XAI_*`.
    - The xai row in api-keys if `20261215` is not applied.
    - Dead JSON2Video branches.
    - `song_provider: null`.
    - Orphan files in `_incoming`, plus art, preview and posters of deleted templates.

### Checked and fine
- Keys are shown only as `last4` and stored on Vercel as encrypted.
- Server actions have Next.js's built-in CSRF (Origin) check.
- No open redirects.
- IST scheduling is correct.
- "Send test" can't fan out.
- Every column and RPC the admin uses exists.

---

## 7. Leftovers from removed features (clean-up list)
- **DB:**
  - Status `writing_lyrics`.
  - `ai_requests` kinds `lyrics`, `movie`, `video`, `download`, `image`.
  - `gift_songs.lyrics`, `version`, `model`.
  - Template columns `prompt`, `art_prompt`, `song_provider`, `movie_prompt`, `movie_source='grok'`, `movie_hash`, 12 `bgvideo_*` and 5 `bgimage_*` columns.
  - `create_gift` still snapshots `bgvideo_*`.
  - Comments mentioning Lyria, Gemini, Loudly and JSON2Video.
- **Backend:**
  - An empty `backend/service.py`.
  - `main.py:3` says "xAI".
  - `db.py` says "Lyria".
  - Unused: `placeholders.used_keys`, `art.frame_only`, `pricing.nearest_tier`.
  - Imports in `main.py` kept "for tests".
- **App:** `lyrics.ts`, `Select.tsx`, `useTypewriter.ts`, the old `createFlow` fields.
- **Docs:** `ADMIN_SETUP.md` (Grok/xAI).

## 8. Missing tests (risky paths with no test)
- **Auth:** `auth._verify` (expiry, audience, unknown key).
- **Ownership:** user B blocked from user A's gift or payment.
- **Payments:**
  - Two `verify_payment` calls at once.
  - The 501 path when `ALLOW_FAKE_PAYMENTS` is off (`conftest.py` turns it on everywhere).
- **Gifts:**
  - `DELETE /me` storage clean-up.
  - `POST /gifts` with an AI song and no draft.
- **Pipeline:**
  - An empty `WEBHOOK_SECRET`.
  - `run_gift`, `sweep`, `on_render_done` and `mark_paid` (no direct tests).
  - The `mark_paid` / sweep HD duplicate.
- **Notifications:** `/devices`, `/popups/{id}/seen|close`, `/rewards`.

## 9. Suggested order of work
1. **Today, small changes:**
   - The `firstName` regex.
   - Hide phone login in real mode.
   - Check `ALLOW_FAKE_PAYMENTS` on Vercel.
   - Drop the templates read policy.
   - Recursive `remove_folder`.
   - Delete or guard `wipe_old_files.py`.
2. **Money safety:**
   - Atomic pay RPC + unique indexes (§1 #3).
   - Daily gift cap + require a song draft (§1 #2).
   - Fix the stuck HD and render jobs (§1 #11, §4 #2, #3).
   - Stronger preview watermark.
3. **Create-flow correctness:** reset on a new flow and on sign-out, keep the song when going back, clear the song when names change, error states.
4. **Data correctness:**
   - Snapshot the song fields.
   - The publish guard.
   - Campaign fan-out index and `disabled_at`.
   - `never_paid`.
   - FK indexes.
5. **Admin:**
   - Page admin check.
   - Redirect loop.
   - Custom price field.
   - Unpublish warning.
   - SEND confirmation for rewards.
   - Confirm dialogs.
6. **Then:**
   - Real Google Play Billing.
   - Tests from §8.
   - Clean-up from §7.
   - Colour/text rule clean-up.
