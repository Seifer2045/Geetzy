# Admin dashboard setup

Next.js app in `admin/`, deployed as its **own Vercel project**. It talks to Supabase from the server with the secret key (never in the browser). Plan: `C:\Users\HP\.claude\plans\` (see the session) — decisions are summarised below.

## What it does
| Page | What |
|---|---|
| Overview | users, free-credit holders, videos made, paid, revenue, AI cost, 30-day chart, latest failures (numbers come from the `daily_stats` rollup, cached 60 s) |
| Users | search + filter, 25 per page (keyset pagination). Detail: profile, purchases, videos, AI usage, grants. Grant free videos / unlimited days, block, **permanent delete** (super only) |
| Video templates / Photo templates | **Template builder** (see below), drag-and-drop order inside a category |
| Categories | add, hide, drag-and-drop order. The app reads them from `GET /categories` |
| API keys (super) | per provider: last 4 digits, usage, **Test key**, **Rotate** (tests key → Vercel env var → redeploy) |
| Audit log | every admin action |

## One-time setup
1. **Apply the migration** `supabase/migrations/20261121000000_admin.sql` (Supabase SQL editor, or `supabase db push`).
2. **Make yourself super admin** (SQL editor):
   ```sql
   -- first create the user in Supabase → Authentication → Add user (email + password), then:
   insert into public.admins (user_id, role)
   select id, 'super' from auth.users where email = 'you@example.com';
   ```
   Roles: `super` = everything. `support` = read, grant credits, block, edit templates/categories (no delete user, no API keys).
3. **Env vars** — copy `admin/.env.example` to `admin/.env.local`:
   `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `SUPABASE_SECRET_KEY`.
   For key rotation also `VERCEL_API_TOKEN`, `VERCEL_BACKEND_PROJECT_ID` (and `VERCEL_TEAM_ID` if the project is under a team). Create the token at Vercel → Account → Tokens, scoped to the team; the project id is in the `geetzy-api` project settings.
4. **Run locally**: `cd admin; npm install; npm run dev` → http://localhost:3001
5. **Deploy**: `cd admin; npx vercel link` (new project, e.g. `geetzy-admin`), add the same env vars in Vercel (Production), then `npx vercel --prod`. Keep the admin URL private; consider Vercel password protection too.
6. **Apply the migrations** `20261122000000_template_studio.sql` and `20261123000000_template_builder.sql`, and set `ELEVENLABS_API_KEY` on the backend (Vercel).
7. **Redeploy the backend** (`cd backend; npx vercel --prod`) so it knows the new template fields, `GET /categories`, free credits and blocked users. `pillow` is now in `requirements.txt`.

## Rules to remember
- The backend never shows or stores full API keys; the admin only saves last 4 digits (`api_providers`). Real keys stay in Vercel env vars.
- Free credits: when a user pays on the preview screen, `/payments/verify` first calls `consume_credit` (unlimited → no charge, else −1 credit). A `payments` row with `provider='credit'`, amount 0 is written.
- Blocked users get 403 on `/gifts` and `/payments/verify`.
- Photo templates (`output_type='image'`) are composed with Pillow (photos in the layout's slots on the template background): full-size JPG kept as `hd_path`, small watermarked JPG as the preview. No AI call.
- Deleting a user removes Storage files in both buckets, then `auth.admin.deleteUser`; the DB cascades everything else (including `payments`). Only the user id is kept in the audit log.
- Categories keep `legacy_occasion` so old app builds and `gifts.occasion` keep working. New categories default to `festival` there.
- Shotstack horizontal layout of the built-in design (text size/position) is a first guess — check a horizontal preview.

## API keys: where they go
| Key | Where | How |
|---|---|---|
| `XAI_API_KEY` (Grok, only for **Fix with AI**) | **backend only** | same as the other keys; optional `XAI_MODEL` (default `grok-4`), `XAI_FIX_CALLS_PER_DAY` (30) |
| `SHOTSTACK_API_KEY` + `SHOTSTACK_ENV` (`stage` = free sandbox with a Shotstack watermark, `v1` = production) | **backend only** | local: `backend/.env` · production: Vercel project **geetzy-api** -> Settings -> Environment Variables (Production), or fill `backend/.env` and run `backend\scripts\push-env.ps1`; then redeploy (`cd backend; npx vercel --prod`) |
| `ELEVENLABS_API_KEY` | **backend only** | same as above |
| `UNSPLASH_ACCESS_KEY` (stand-in photos in template previews; only the Access Key, never the secret key) | **backend only** | same as above; empty = drawn silhouettes |
| `INTERNAL_SECRET` + `BACKEND_URL` | **admin** (`admin/.env.local` and Vercel project geetzy-admin) | same `INTERNAL_SECRET` as the backend; lets Validate / Save check the design JSON |
Never put these keys in the mobile app or in git. Later you can rotate them from **API keys** in this admin (rows `xai`, `elevenlabs`, `shotstack`; the Shotstack key test accepts a stage or a production key). Apply `supabase/migrations/20261130000000_remove_grok.sql`, `20261201000000_xai_fixer.sql` and `20261207000000_shotstack.sql`.

## Designing the video (Shotstack)
In the template form, section **Design the video**:
1. **Start from a starter** (Royal Birthday, Romantic Anniversary, Neon Party, Sweet Couple, Festival Glow, Photo Wall Birthday and the five Birthday pack designs). The JSON appears in the box and the photo range is set for you.
2. Or design your own in **Shotstack Studio** (dashboard.shotstack.io): output **1080 x 1920**, tracks of clips, each clip with a `start` and a `length` in seconds. The **first track is drawn on top** (texts first, then decorations, then photos). Put the placeholders where things change: `{{photo_1}}` as the `src` of the image clip for photo 1 (and `{{photo_2}}`…), `{{name}}` `{{sender}}` `{{fun_fact}}` `{{occasion}}` inside text (or `{{name}}` in a text-to-speech clip), `{{audio}}` for the song (added for you if missing), `{{background}}` for this template's background picture. Copy the JSON and paste it in the box.
3. Press **Validate** (plain-English problems). If there are problems, press **Fix with AI**: Grok repairs the JSON (errors, canvas size, timings, transition / effect names) and turns a raw Studio export (merge fields like `{{ NAME }}`, sample photos) into our placeholders. It does not redesign. Check the result (**Restore my version** undoes it), then **Save**, then **Generate preview**. The preview shows your design with sample photos, a sample name **and the song** (the AI song from your audio prompt, or your own song). Press play: sound is on.
4. Publish when the preview looks right.
Notes (learned from real Shotstack renders, 2026-11-27):
- If a user adds fewer photos than the design shows, their photos are reused in turn (`{{photo_4}}` with 3 photos = photo 1). The whole timeline is stretched to the template length.
- A photo is cut to the size of its clip (`width` x `height`, `fit: cover`) with the face kept in view. A **boxed photo must not have a zoom effect**: Shotstack grows the whole box, past its frame. Only full-width photos zoom.
- Decorations = `shape` clips (rectangles, circles) with colour + opacity. **html does not draw CSS gradients or boxes** (text only). **Slide effects drop a clip's position**: don't use them on placed shapes.
- Fonts: Montserrat, Open Sans, Roboto, Arapey, Permanent Marker… are built in; any Google Font works when its TTF is listed in `timeline.fonts`.
- Not supported: Shotstack merge fields, `callback`/`output` of the template's own, AI assets (text-to-image, image-to-video).
- On `SHOTSTACK_ENV=stage` every video carries a Shotstack watermark. Production needs a paid plan, `SHOTSTACK_ENV=v1` and the production key.
**Sample photos (Unsplash):** the preview fills every photo slot with real stand-in photos from Unsplash; in a gift the user's own photos replace them. They are searched once (box **Sample photo search**, empty = words from the category and style) and saved on the template, so later previews reuse them. The photographers are credited under the preview (an Unsplash rule). **New sample photos** under the preview searches again and re-makes the preview. Unsplash demo apps get 50 searches per hour; if Unsplash is off, the drawn silhouettes are used.
**Decorative frame:** **Free design (no frame)** is the default. A frame layout puts every photo in the same bordered box (older templates).

## Free templates and the Birthday pack
- A template with custom price **0** is free: the app shows "Free" and unlocks the HD video without payment (no credit used). The admin form keeps the 0 when you save.
- Five free Birthday templates come from `backend/scripts/seed_birthday_pack.py`: Pastel Balloon Party, Golden Cake Night, Retro Polaroid Memories, Confetti Pop and Starry Royal Wish (3–5 photos, 15 s). Each has its own shared AI song (made once with ElevenLabs, name spoken over it) and a preview. The designs are also starters in the template form.
- To make them again or finish one that stopped: `cd backend; .venv\Scripts\python.exe -m scripts.seed_birthday_pack` (add preset ids to do only some). It never makes duplicates; a changed design gets a new preview. Cost: one song + one preview render per template that still needs them.

## Video analyzer (reverse engineer a video into a template)
Sidebar -> **Video analyzer**. Upload a reference video (a Reel, Short or VN / CapCut template, max **60 s / 100 MB**, MP4 works best). Download it yourself first if it is on YouTube or Instagram.

1. **Prepare screen**: watch the video, drag the gold handles on the timeline to choose the part to copy (1–30 s; arrow keys move a handle by 0.1 s, Shift by 1 s), and either let the area be found automatically or drag the 9:16 box onto the real video. The browser measures the beat (BPM) of the chosen part. Press **Analyze this part**. Nothing costs money until then.
   **Directions for Grok** (optional, max 1000 characters, also on the upload screen): tell Grok what to do differently from the reference, e.g. "gold elegant title", "5 photos: a grid, then full screen", "slower transitions". They win over the reference's look but never break the template rules. On the result page you can change them and press **Design again with these directions** (one Grok call, the measurements are kept); Grok says how it followed them.
   Results made before the switch to Shotstack show an **old format** notice: press **Design again** to get a Shotstack version (the old JSON cannot be used for a template).
2. The backend measures the video with OpenCV (free, ~10 s): every cut, dip through black (fade lengths), pop-in (with its box), zoom, the title that stays on screen, black bars, a one-frame cover, and a QR promo end card (left out). It draws contact sheets.
3. Grok (with picture input) reads the sheets + measurements and writes: a breakdown (shot by shot, text and fonts, what was left out), suggested settings (name, description, style, photos, length, AI song prompt with the BPM) and the Shotstack template. The template uses **as many photos as the video shows** (min = max).
4. Our checker validates the JSON. If it finds problems, **Fix with AI** runs once automatically. Anything left is listed on the result page.
5. Press **Create template from this**: Templates -> New opens filled in (design JSON, photos, length, song prompt, free layout). Pick a category and a price, Save, make the preview, publish.
Buttons on a result: **Retry** (after an error; finished steps are kept, nothing is measured twice), **Trim again** (back to the Prepare screen; the result is removed, the video stays), **Design again** (one more Grok call), **Delete** (removes the video and sheets).
Setup: apply `supabase/migrations/20261202000000_video_analyzer.sql`, `20261203000000_analyzer_crop.sql`, `20261204000000_analyzer_link_trim.sql` and `20261205000000_remove_link_download.sql`, redeploy the backend and the admin. Uses `XAI_API_KEY`; optional `XAI_DESIGN_MODEL` (default = `XAI_MODEL`; use a faster Grok vision model if designs time out) and `ANALYSES_PER_DAY` (10, all admins together). Cost: one Grok vision call per video (logged in `ai_requests` as `analyze`), plus at most 2 text calls when a repair is needed.
Limits: the backend runs on Vercel without ffmpeg, so it cannot read audio (the tempo comes from the browser; HEVC .mov files from iPhones may not decode: export as MP4 H.264). The design is Grok's best rebuild, not a pixel copy: always check the preview. Do not publish other creators' work as-is: change it enough to make it yours.

## Template builder (`/templates/new?type=song_video&cat=<categoryId>`)
Sections, top to bottom:
1. **Basics** — name, category (decides where the app lists it), description, tags.
2. **Video** — layout (frame), **min / max photos the user can add**, length, style, colours, and the **video text prompt** (line 1 = opening title, line 2 = closing line; placeholders allowed). The renderer does not make pictures from prompts, so this prompt is on-screen text only (used by the built-in design, which shows exactly as many photos as the user adds).
3. **Song** — who chooses: user (AI or own), AI only, own only, **Template song** (same song for everyone, free) or none. **Audio prompt** goes to ElevenLabs (once per video, cached). Upload a **template song** and drag the 15 s window (the file is stored whole; the renderer skips into it with the audio `trim`).
4. **Background picture** — optional upload. None = free gradient from the two colours.
5. **Price** — standard tier, optional **custom price** (the app shows it; Play bills the nearest tier), strike-through price.
6. **Preview** (bottom) — instant sketch while you type (free). **Save & generate preview** builds the background, then renders the real video with Shotstack (render credits for the video length, free on stage, plus one ElevenLabs song if the template uses an AI song and has no template song).
Publishing needs a built background and a ready preview. Editing anything the preview depends on sends the template back to Draft.

## Home screen and tags (2026-12-03)
Apply `supabase/migrations/20261217000000_home_screen.sql` (it also renames the Apology category to **Couple**).
- **Home screen** (sidebar): the templates the app's Home screen shows as a 2-column grid. Add published templates from the list under it, drag ⠿ to order them, pick one tag per template, Remove takes it off Home. The phone on the right shows what the app will show. An empty list = the app shows the templates marked Trending.
- **Tags** (sidebar): make, edit, reorder, hide or delete the badges (name, emoji, colour). Trending, New, Amazing and Retro are made for you. Deleting a tag keeps its templates on Home without a badge.

## Notifications (2026-12-03)
Apply `supabase/migrations/20261218000000_notifications.sql`. Phone pushes also need Firebase: see `docs/PUSH_SETUP.md`. Without Firebase, pop-ups and the in-app inbox still work.
- **Notifications** (sidebar) lists everything sent, with its status and results:
  - status: scheduled, sending, sent, live or ended for pop-ups, cancelled, failed;
  - results: pushed / failed, opened, saw it / closed, scratched / won.
- Row buttons: **Cancel** (a scheduled send), **End now** (a live pop-up), **Send a copy** (opens the form already filled in).
- **New notification:**
  - **Type:**
    - **Push**: a phone notification, also saved in the app's Notifications screen.
    - **Pop-up**: shows inside the app once per user, until they close it or scratch it. It can also be sent as a push.
      - **Scratch card**: the prize is free HD videos (credits) or a discount (% or ₹ off, valid N days). **Win chance** is 1–100%, and the server decides who wins. A discount drops the price to the nearest Play price tier at or below the discounted price; 100% off makes it free. It is used once, on the user's next payment.
      - **Update app**: a minimum version (e.g. `1.3.0`). **Force** blocks the app until the user updates; soft can be closed.
      - **Notice**: a picture, text and an optional button.
  - **Content:** title up to 65 letters and message up to 180. The **picture** (up to 1 MB) is the big picture of the push and the background of the card in the app. A 2:1 picture works best for pushes and 4:5 for pop-ups.
  - **Button / tap opens:** Home, Library, Notifications, a category or a template.
  - **Who gets it:**
    - All users, or one user (search by email, name or phone);
    - or a group: joined in the last 7 days, never paid, or has an unpaid preview;
    - optionally only app versions from / up to a version.
  - **When:** now, or a date and time (India time). Pop-ups can have an end time.
- **Send test to me** sends the push only to your own phone. The app must be signed in with your admin Google account and allowed to notify. Nothing is saved.
- A push to **all users** asks you to type `SEND` first.
- "Video ready" and "Video failed" pushes go out by themselves. You don't send them.
