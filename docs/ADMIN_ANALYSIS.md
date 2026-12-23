# Geetzy admin dashboard: deep analysis (2026-12-05)

Scope: everything in `admin/` (82 files, about 7,200 lines), plus the database functions and backend endpoints the admin calls.
Read-only review: no code was changed.

This goes deeper than section 6 of `docs/APP_ANALYSIS.md`. Items that were already listed there are marked **(known)**. Items found in this review are marked **(new)**.

**Health check**
- `tsc --noEmit`: clean.
- No ESLint config and no tests in `admin/`.
- Every server action checks the admin role first (`assertAdmin()`). Checked one by one.
- `admin/.env.local` has only `VERCEL_OIDC_TOKEN` and `INTERNAL_SECRET`. The Supabase keys are missing, so `npm run dev` cannot work locally. (They were probably "sensitive" on Vercel, so `vercel env pull` skipped them.)

---

## 1. Summary

**What is good**
- Clear structure: one page per area, one `actions.ts` per area, shared helpers in `lib/`.
- Safe by default: the secret key is server-only, every action re-checks the role, every change writes the audit log.
- Long jobs never block the admin. The admin only flips a status column; a DB trigger calls the backend; the page polls a tiny status read.
- Big files go straight from the browser to Storage with one-time signed URLs (not through Vercel).
- Careful details: compare-and-set on job buttons (a double click cannot start two jobs), keyset pagination, IST dates everywhere, "SEND" confirm for pushes to everyone.

**The 5 problems that matter most**
1. **A published template cannot be refreshed.** "Regenerate preview", "Rebuild", "New sample photos", "Make a new song" and "Save and make preview video" all fail with a raw `template_not_ready` error. (new)
2. **The Overview shows fake money as revenue.** Test payments (`provider = 'fake'`) are counted at full price. (new)
3. **Free rewards have no limits.** A scratch card for all users needs no "SEND", and a *support* admin can grant 100,000 free videos or 100,000 days of Unlimited in one click. (partly known)
4. **Saving a published template can take it out of the app**, and a timing bug in the song cropper can trigger this even when nothing really changed. (partly known)
5. **Free and custom prices cannot be set from the UI**, and a template on an inactive price tier cannot be saved. (known)

---

## 2. How it is built

### Stack
- Next.js 15 (App Router, server components + server actions), React 19, Tailwind 3, zod, dnd-kit.
- Supabase: `@supabase/ssr` for the login cookie, `@supabase/supabase-js` with the **secret key** for all data.
- `@anthropic-ai/sdk`: used only to test an Anthropic key (`models.list`).
- Own Vercel project. `next dev -p 3001`.

### Sign-in and access (3 layers)

| Layer | File | What it does |
|---|---|---|
| Login | `login/actions.ts` | Email + password via Supabase Auth, then a lookup in the `admins` table. A non-admin is signed out again. |
| Middleware | `middleware.ts` | Refreshes the session cookie. Sends signed-out visitors to `/login`. Checks only "is someone signed in", not "is an admin" (no DB in the edge runtime). |
| Pages | `lib/auth.ts` `requireAdmin()` | In the `(dash)` layout and in every page. Looks up the `admins` row once per request (React `cache`). `requireAdmin('super')` for API keys. |
| Actions | `lib/auth.ts` `assertAdmin()` | First line of every server action. Throws instead of redirecting. |

Roles:
- **super**: everything.
- **support**: everything except API keys, delete user, clear credits, delete template, delete category.

Admins are added only with SQL; there is no admin-management page.

### Data access
- `lib/supabase/admin.ts` `db()`: one cached client with the secret key. It bypasses RLS. The `server-only` import makes the build fail if client code imports it.
- `lib/supabase/server.ts` `sessionClient()`: publishable key + cookies. Used only to find out who is signed in.

### Long jobs (art, preview, song, analyzer, campaigns)
The admin never calls the backend for long work. It changes a status column, and the database starts the job:

```
admin action  ──update status='queued'──▶  Postgres trigger  ──pg_net──▶  backend /internal/…
     ▲                                                                       │
     └──── page polls getStudioStatus / getAnalysisStatus every 3–4 s ◀──────┘ (writes status='ready'/'error')
```

- Triggers: `dispatch_template_job` (art / preview / song), `dispatch_campaign`, the analyzer trigger.
- Safety net: the every-minute `geetzy-sweep` re-sends jobs left `queued` for 2 minutes and fails jobs left `running` for 6–7 minutes.

Direct backend calls (with `x-internal-secret`) are used only for quick checks:
- `/internal/movie/validate`
- `/internal/movie/fix` (Claude, up to 115 s; pages set `maxDuration = 120`)
- `/internal/presets`
- `/internal/campaigns/{id}/test`

### Uploads
1. The browser asks a server action for a signed upload URL (`createUploadUrl`, `createAnalysisUpload`).
2. The browser uploads straight to Storage.
3. Only the path goes back into the form.

Buckets:
- `template-media` (public): art, songs and notification pictures.
- `reference-videos` (private): analyzer videos, contact sheets and frames.

### Caching
- The Overview is cached 60 s (`unstable_cache`, tag `overview`). The Refresh button clears it.
- Other pages are dynamic. Actions call `revalidatePath` afterwards.
- The app's catalogue is CDN-cached for 60 s on the backend, so admin changes reach phones in about a minute.

---

## 3. Page by page

| Page | Who | What it does | Data |
|---|---|---|---|
| `/` Overview | all | 8 stat cards, videos-per-day chart (30 days), latest 5 failures | `admin_refresh_stats()` then `admin_overview()`, `daily_stats`, `gifts` |
| `/users` | all | Search (email / name / phone), filters "has credits" / "blocked", 25 per page | `profiles` (keyset paging) |
| `/users/[id]` | all | Profile, purchases, last 50 videos, grant history, AI cost. Grant (all), Block (all), Clear credits (super), Delete forever (super, type the email) | 5 reads in parallel |
| `/templates`, `/photo-templates` | all | Templates of one category, drag to reorder, Draft / Live / Hidden pills | `templates` + tier price |
| `/templates/new`, `/templates/[id]` | all (delete: super) | The template studio: name, category, frame, photo count, background, song mode, Shotstack JSON (starters, Validate, Fix with AI), sample photo words, price, then art → preview → publish | `templates`, `categories`, `price_tiers`, `layouts` |
| `/home-screen` | all | Drag-and-drop Home list, one tag per card, "Add templates" picker, phone preview | `home_templates`, `template_tags`, `templates` |
| `/tags` | all | Badge name, emoji, colour, show/hide, order | `template_tags` |
| `/categories` | all (delete: super) | Name, emoji, colours, video/photo type, show/hide, order | `categories` |
| `/notifications`, `/notifications/new` | all | Push or pop-up (scratch card / update app / notice), audience, schedule (IST), phone preview, "Send test to me", results per campaign | `campaigns`, `admin_campaign_stats()` |
| `/analyzer`, `/analyzer/[id]` | all | Upload a reference video, Prepare (trim ≤ 30 s, 9:16 area, keep its audio, tempo), measuring, area check, Claude design, "Create template from this" | `video_analyses`, private bucket |
| `/api-keys` | super | Per provider: last 4 digits, 30-day calls / errors / latency / cost, Test key, Rotate key (test → Vercel env → redeploy) | `api_providers`, `ai_requests`, Vercel REST |
| `/audit` | all | Every admin action, newest first, 25 per page | `admin_audit_log` |

---

## 4. Problems

### 4.1 Fix first

**1. A published template cannot be refreshed (new, confirmed)**
- **What happens:** On a published template, these buttons all fail with the raw text `template_not_ready`:
  - "Regenerate preview", "Rebuild (free)", "New sample photos", "Make a new song"
  - "Save and make preview video" when nothing else changed
- **Why:** The DB guard `templates_publish_guard` (latest in `20261211000000_song_modes.sql`) runs on **every** update. A published row may never have `preview_status`, `art_status` or `song_status` other than `ready`. The actions set `queued` but keep `status = 'published'`:
  - `templates/actions.ts:283-308`
  - `actions.ts:365-380`
  - `actions.ts:225-229`
- **Extra damage:**
  - `newSamplePhotos` (`actions.ts:311-317`) first wipes `sample_photos`, then fails, so the saved Unsplash photos are lost for nothing.
  - "Save and make preview video" saves the form and *then* fails, so the admin sees an error after a successful save.
  - Only `setPublished` translates the error into words (`actions.ts:327-329`).
- **Fix (pick one):**
  - Change the guard to check only when a row *becomes* published: `if new.status = 'published' and old.status is distinct from 'published'`. The old preview stays live while the new one renders.
  - Or: in these actions, refuse with a clear message ("Unpublish first") when the template is published.

**2. Overview revenue includes fake payments (new, confirmed)**
- `refresh_daily_stats` (`20261222000000_cron_savings.sql`) sums `amount_inr` of every verified payment except `provider = 'credit'`.
- With `ALLOW_FAKE_PAYMENTS=true`, `/payments/verify` records `provider = 'fake'` with the real price (`backend/app/api/payments.py:46`). Until Play Billing is live, **all "revenue" on the Overview is test money**.
- The same applies to "Total paid" on a user's page (`users/[id]/page.tsx:39-41`).
- **"Paid videos"** counts every verified payment row, including `free`, `credit` (incl. Unlimited users) and `voucher` unlocks. So it means "HD unlocked", not "paid".
- **Fix:**
  - Revenue = only real store providers (`provider = 'play'` once it exists). Exclude `fake`, `credit`, `free` and `voucher`.
  - Split the card into "Paid" and "Unlocked free".
  - Re-run `refresh_daily_stats(date '2000-01-01')` once after the change.

**3. Free rewards have no limits (#a known, #b new)**
- **a.** A **scratch-card pop-up to "All users"** needs no "SEND". The check fires only when the campaign also pushes (`notifications/actions.ts:60-61`). With 10 free HD videos and 100 % win, that is up to 10 paid renders per user. A support admin can do it.
- **b.** A **support** admin can grant up to **100,000 free videos** or **100,000 days of Unlimited** per click. There is no confirmation (`users/[id]/actions.ts:13-38`, `admin_grant` allows ≤ 100000). Each free video is a real Shotstack + ElevenLabs cost.
- **Fix:**
  - Require "SEND" for any campaign to "All users" or a segment.
  - Make reward campaigns super-only.
  - Cap support grants (for example ≤ 5 videos, ≤ 30 days). Larger grants need a super admin.

**4. Saving a published template can silently take it out of the app (known), plus a new trigger for it (new)**
- **Known:** If any "preview key" changed (`actions.ts:197`), the save sets `status: 'draft'` (`actions.ts:212-221`). The template disappears from the app until a new preview is made and published again. A change to the sample-photo words alone is enough. The message says "the preview is out of date", but not "it is now hidden from users".
- **New, song cropper timing bug:** `AudioCropper` sends the song start as `clampedStart = min(start, duration − window)` (`AudioCropper.tsx:39-40, 104`). `duration` stays 0 until the saved song has been downloaded and decoded in the browser, and stays 0 for good if decoding fails ("Could not read the saved song"). Until then the hidden field says `0.0`.
  - Saving early resets the real start (e.g. 12.5 s) to 0.
  - `default_song_start_sec` is a preview key, so a **published template goes back to draft** after a harmless name edit.
  - Fix: send `start` (not clamped) while `duration` is 0.
- **Fix for the known part:** keep it published (with the old preview) and show a clear "Preview is out of date" badge. Or ask first: "This hides the template from the app until you publish again. Continue?"

**5. Price: free and custom prices cannot be set, and inactive tiers block saving (known)**
- `custom_price_inr` and `original_price_inr` are hidden inputs that only send the saved value back (`TemplateStudio.tsx:152-153`). There is no field to make a template **free** (0) or to set a custom price.
- When a custom price exists, clicking a tier does nothing visible: the preview keeps showing the custom price (`TemplateStudio.tsx:45-47`), and the save uses `nearestTier(custom)` (`actions.ts:128`).
- The edit page lists **all** tiers (`templates/[id]/page.tsx:24`), but the save accepts only **active** ones (`actions.ts:126`). If you pick an inactive one, you get "Pick a price.".
- **Fix:** add a "Custom price (0 = free)" field with a "Clear" button, and show only active tiers.

**6. No "are you sure?" on destructive buttons (known)**
These act on the first click:
- Delete template: `TemplateStudio.tsx:204-212`
- Unpublish: `StudioPanel.tsx:169`
- Delete category: `CategoryForm.tsx:56-64`
- Block user, Clear all credits: `UserActions.tsx:45-68`
- Remove from Home: `HomeBoard.tsx:151`

Tags, analyzer and campaigns already use `window.confirm`; do the same here.

**7. Redirect loop for a signed-in non-admin (known)**
- If an admin row is deleted while that person is still signed in, `requireAdmin` sends them to `/login`, and the middleware sends a signed-in user from `/login` back to `/`. The browser shows ERR_TOO_MANY_REDIRECTS.
- Fix: sign out before redirecting in `requireAdmin` (`auth.ts:24`), or let `/login` show a "not an admin" page.

### 4.2 Medium

| # | Problem | Where | Fix |
|---|---|---|---|
| 8 (new) | **The chart skips quiet days.** `daily_stats` has rows only for days with activity, so 30 bars may cover 6 weeks, and an empty week disappears instead of showing as zeros. | `(dash)/page.tsx:29,67`, `refresh_daily_stats` | Fill the 30 days in the page (missing day = 0) and show date labels. |
| 9 (new) | **"AI cost (30 days)" leaves out the biggest cost.** Shotstack renders (paid since 2026-11-29) and Unsplash are not written to `ai_requests`. On API keys, Shotstack always shows 0 calls. | `admin_overview`, `api-keys/page.tsx` | Log renders (with seconds × price) in `ai_requests`, or add a separate "Render cost" card. |
| 10 (known) | **Deleting a user can time out half-way.** Files are listed and deleted folder by folder before the auth user is deleted, with no `maxDuration`. | `users/[id]/actions.ts:90-128` | Set `maxDuration` on the page, or delete the auth user first and clean the files in the background (sweep). |
| 11 (known) | **Drag-and-drop rollback** can show the wrong order after two quick drops (the second save's `before` is the first's optimistic order). | `SortableList.tsx:64-80` | Block dragging while saving, or `router.refresh()` on error. |
| 12 (new) | **The Prepare screen downloads the reference video twice:** the `<video preload="auto">` plus a full `fetch()` for thumbnails and audio. That is up to 200 MB from the private bucket each time the page is opened. You already hit the Supabase egress limit once. | `PrepareEditor.tsx:96-98, 269` | Fetch once, then give the same blob URL to the `<video>`. |
| 13 (new) | **Live templates use files from `templates/_incoming/`.** Art, songs and the analyzer's WAVs are never moved to the template's folder. Replaced or removed uploads, unused WAVs (after "Trim again" or delete) and unused notification pictures are never deleted. Because live templates point into `_incoming`, a simple "clean `_incoming`" job would break them. | `templates/actions.ts:276`, `analyzer/actions.ts:107-125, 209-222` | On save, move the file to `templates/{id}/…`. Then `_incoming` files older than a day are safe to delete. |
| 14 (known) | **Deleting a template leaves its files** (art, preview, poster, song) in the public bucket. | `templates/actions.ts:446-456` | Remove `templates/{id}/` after the row is deleted. |
| 15 (new) | **Upload size limits are only checked against what the browser claims.** `createUploadUrl` trusts the `size` argument, and the signed URL does not enforce it. The real cap is the bucket's 50 MB, so "1 MB" for push pictures is not enforced. | `templates/actions.ts:264-280` | Check the size after upload (`storage.list` metadata) when saving, or use separate buckets with their own limits. |
| 16 (new) | **Key rotation can end half-done.** If the redeploy fails after the env var was written, Vercel holds the new key (live on the next deploy), but `api_providers` is not updated and the admin sees an error. `shotstackEnv` treats any status other than 401/403 (429, 5xx) as "this env works", so during a Shotstack outage a sandbox key can be saved with `SHOTSTACK_ENV=v1`, and then every render fails. | `api-keys/actions.ts:26-37`, `keycheck.ts:42-53` | Record `last4` as soon as the env write succeeds and report "saved, redeploy failed: redeploy by hand". Accept only 400/404 as proof in `shotstackEnv`. |
| 17 (new) | **Campaign checks missing:** "Stop showing at" can be before "Starts at" (the pop-up never shows). The from-version can be above the to-version. | `notifications/actions.ts:139-145` | Two more checks in `superRefine`. |

### 4.3 Small things

- **(known)** The login error shows the Supabase message plus email and password lengths, and says "This account is not an admin", which confirms that the password was right. Show one generic message. (`login/actions.ts:19, 24`)
- **(known)** The update pop-up's store link accepts `javascript:` and `intent:` links (zod `.url()` allows any scheme). Allow only `https://play.google.com/…`. (`notifications/actions.ts:44`)
- **(known)** The paging cursor is decoded but not checked for format, and then put inside a PostgREST `or(...)` filter. This is only an admin-to-self risk. Check `t` is an ISO date and `id` a UUID. (`lib/pagination.ts:10-23`)
- **(known)** `previewKeys` misses `song_instrumental` (and `song_source`), so changing them does not mark the preview stale. (`templates/actions.ts:197`)
- **(known)** "Create template from this" drops the analyzer's suggested `style`. (`templates/new/page.tsx:38-46`)
- **(known)** Support admins can delete tags, but deleting a category needs super. Make it consistent. (`tags/actions.ts:63`)
- **(known)** `CategoryForm` calls `form.reset()` during render, on every render after a successful create. (`CategoryForm.tsx:15`)
- **(known)** `MAX_VIDEO_MB = 100` is above the Supabase Free plan's 50 MB upload limit. Uploads fail on that plan. (`lib/analyzer.ts:7`)
- **(new)** `cancelCampaign` and `endPopup` use `z…parse(id)`, which throws a server error instead of returning a message. Use `safeParse`. (`notifications/actions.ts:179, 190`)
- **(new)** The user page's "Videos made" caps at "50+", "Total paid" counts only the last 50 payments, and "AI cost" only the last 500 calls. Use count / sum queries. (`users/[id]/page.tsx:21-41`)
- **(new)** "Total users" is a sum of daily sign-ups, so deleted accounts are still counted.
- **(new)** Lists without paging: analyzer (50), notifications (100), templates per category (200), Home picker (400).
- **(new)** The template preview's "Background" line uses the *saved* JSON, not the one being edited. (`TemplateStudio.tsx:176`)
- **(new)** `VideoDesigner` has a plain function named `useStarter`. A lint rule for hooks would flag it. Rename it to `pickStarter`. (`VideoDesigner.tsx:71`)
- **(new)** The push preview shows a fixed date, "Wednesday, 3 December". (`NotificationComposer.tsx:392`)

### 4.4 Leftovers (clean-up)

- "free on the stage sandbox" is still written in two places. Previews have been **paid** since 2026-11-29. (`StudioPanel.tsx:73`, `LivePreview.tsx:103`)
- `song_provider: null` is written on every save (`templates/actions.ts:145`).
- The JSON2Video "old format" branches: `analyzer/page.tsx:72`, `AnalysisView.tsx:72, 134-139, 292-297`, `templates/new/page.tsx:53-57`.
- Unused exports:
  - `formKit.tsx`: `ColorThemes`, `THEMES`, `More`
  - `tempo.ts`: `detectTempo`, `decodeMono`
  - `LayoutSketch` re-exported from `TemplateStudio.tsx`
  - The "Classic slideshow (no layout)" path for old templates (all were deleted on 2026-11-29)
- `docs/ADMIN_SETUP.md` still describes Grok / `XAI_*`.

---

## 5. Checked and fine

- **Roles:** all 48 server actions start with `assertAdmin()`. Super-only actions use `assertAdmin('super')` *and* hide their buttons. Hiding a button alone is never the only guard.
- **Secrets:** the secret key never reaches the browser (`server-only`). Keys on the API page show only the last 4 digits, and are stored on Vercel as `encrypted`.
- **Input checks:** zod on every form. Storage paths are matched by regex (`templates/…`, `uploads/<uuid>.mp4`, `notifications/<uuid>.jpg`) with no `..`. Search text is stripped of PostgREST special characters.
- **No XSS paths:** no `dangerouslySetInnerHTML`, no `eval`. Unsplash credit links must start with `https://unsplash.com/`.
- **CSRF:** server actions get Next.js's built-in Origin check.
- **Double clicks:** art, preview, song, analyzer steps and campaign cancel are compare-and-set updates (`.in('status', …)` / `.eq('status', …)`), so two clicks never start two jobs.
- **Account deletion:** refuses self-delete and admin accounts, needs the email typed, deletes files recursively (deeper than the backend's own `remove_folder`), and keeps only the id in the audit log.
- **Time zones:** IST for display, and IST-to-UTC for scheduling (`istToIso`).
- **"Send test to me":** uses a draft row (the dispatch trigger ignores drafts) that is deleted afterwards. It cannot fan out.
- **Blocking:** `blocked_at` stops making gifts, paying, making songs and scratching cards (`backend/app/api/common.py` `ensure_active`). A blocked user can still sign in and see the library. That looks intended.
- **Stuck jobs:** analyzer and studio jobs that hang are failed or re-sent by the sweep, so no row stays "running" forever.

---

## 6. What the admin is missing (ideas, not bugs)

1. **Gift lookup:** search a gift by code (`GFT-2001`) and see its status, error, template, payment, render jobs, and "retry HD" / "remake" buttons. Today support can only scroll a user's last 50 videos.
2. **Stuck paid HD list:** paid gifts with no HD after 3 tries (APP_ANALYSIS §1 #11) need a page and a "retry" button.
3. **Reports / takedown:** the `reports` table exists, but there is no page.
4. **Admins page:** add or remove admins and change roles without SQL.
5. **Real money view:** Play payments, refunds and voucher use, once Billing is live.
6. **Costs:** Shotstack seconds rendered and ElevenLabs songs per day, next to revenue.

---

## 7. Suggested order

1. **Quick and safe (about an hour):**
   - Relax the publish guard to "on becoming published" (#1).
   - Fix the `AudioCropper` start (#4, new part).
   - Exclude `fake` / `credit` / `free` / `voucher` from revenue, then re-run the stats (#2).
   - Fix the "stage sandbox" texts.
2. **Money safety:** "SEND" for every campaign to all users or a segment, super-only rewards, a cap on support grants (#3).
3. **Template editing:** custom price / free field, active tiers only, no silent unpublish, confirm dialogs (#4, #5, #6).
4. **Storage hygiene:** move uploads out of `_incoming`, delete a template's files, Prepare screen downloads once (#12–14).
5. **Then:** chart zero-days, render cost, key rotation edge cases, the small things, and the missing pages in §6.
