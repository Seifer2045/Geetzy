# Geetzy: Google Play store assets

| Folder | What | Size | Play slot |
|---|---|---|---|
| `final/phone/` | 6 screenshots | 1080×1920 (9:16) | Phone screenshots |
| `final/tablet-7/` | 6 screenshots | 1350×2400 (9:16) | 7-inch tablet screenshots |
| `final/tablet-10/` | 6 screenshots | 1620×2880 (9:16) | 10-inch tablet screenshots |
| `final/feature-graphic/` | feature graphic | 1024×500 | Feature graphic |
| `final/icon/` | app icon (from `mobile/assets/images/icon.png`) | 512×512 | App icon |

Upload the screenshots in file-name order (01 → 06). The backgrounds join up from one picture to the next, so the order matters.

Story: 01 their own song · 02 a template for every occasion · 03 photos + sweet words · 04 AI song · 05 we make the video · 06 share in HD.

## How they are made
- The app screens are rebuilt in HTML (`script/app.py`) with the app's own colours, Inter + Baloo 2 fonts, icons and English text
  (`mobile/src/theme/tokens.ts`, `components/Icon.tsx`, `i18n/messages/*`). They are not real phone screenshots.
- Tablets use the app's tablet layout: a centred column and a 3-column template grid.
- No prices, ratings, download counts, "free" or "#1" claims (Play listing rules). WhatsApp / Instagram marks show up only
  inside the share screen, the same way they appear in the app.
- Template card designs (Great Vibes / Playfair text) are drawn mock-ups of the kind of templates the admin makes.

## Rebuild
```
cd marketing/store-assets/script
..\..\..\backend\.venv\Scripts\python.exe search.py <tag> "<query>"   # Unsplash search → cache/<tag>.jpg contact sheet
..\..\..\backend\.venv\Scripts\python.exe photos.py                   # download the picks → photos/ + credits.json
..\..\..\backend\.venv\Scripts\python.exe build.py                    # everything (or: phone | tablet-7 | tablet-10 | feature | icon)
```
Needs Google Chrome (headless render). The Unsplash key comes from `backend/.env`; it is never written here.

## Photos
All photos are from Unsplash (Unsplash License: free for commercial use, no credit required). Credits + links are in
`photos/credits.json`. The download endpoint was called for each photo, as the Unsplash API rules require.
