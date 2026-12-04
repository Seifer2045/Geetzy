# Design System (code) — from Figma "v2 – Premium"

Source of truth in code: `mobile/src/theme/tokens.ts`. Never hardcode hex or spacing in screens.

## Tokens

### Colors
| Token | Value | Use |
|---|---|---|
| `bg` | `#0A0A0F` | app background |
| `surface` | `#14121C` | sheets, sticky footers, tab bar |
| `glass` | `rgba(255,255,255,0.06)` | cards, inputs, chips |
| `border` | `rgba(255,255,255,0.09)` | 1px borders on glass |
| `text` | `#FFFFFF` | primary text |
| `textSecondary` | `#C9C3DA` | chip labels, secondary |
| `muted` | `#9A93B0` | captions, hints |
| `faint` | `#7D7790` | inactive tab, placeholders |
| `pink` / `pinkSoft` | `#FF4D8D` / `#FF7AA8` | brand, links |
| `violet` | `#7C5CFF` | brand end |
| `gold` | `#FFC857` | price, offers, badges |
| `success` / `danger` | `#2BD97C` / `#FF5C5C` | status |

**Brand gradient:** `#FF4D8D → #C04CF0 → #7C5CFF` (left → right).

### Typography — Inter
| Variant | Size / weight | Letter spacing |
|---|---|---|
| `display` | 30 / Bold | −3% |
| `h1` | 28 / Bold | −3% |
| `h2` | 24 / Bold | −3% |
| `h3` | 20 / SemiBold | −1% |
| `title` | 17 / SemiBold | 0 |
| `body` | 15 / Medium | 0 |
| `bodySm` | 13 / Regular | 0 |
| `caption` | 12 / Medium | 0 |
| `overline` | 11 / SemiBold, UPPERCASE | +6% |
| `micro` | 10 / SemiBold | +4% |

**Display — Baloo 2** (`fonts.display` 700 / `fonts.displayHeavy` 800): only for big, friendly titles — question titles + step titles on the song screen, the Making %, the onboarding headline (32 / 38). Never for body text.

**Hindi (app language हिन्दी):** `AppText` swaps each Inter weight for the same weight of **Noto Sans Devanagari** (400–800, it also has Latin letters), sets letter spacing to 0 (negative spacing breaks joined letters) and raises line height to at least 1.4 × font size (room for matras). Uppercase variants do nothing in Devanagari, so badge words are written in the dictionary (नया, जल्द). Baloo 2 (display) has Devanagari and is kept. Never write raw `'Inter_…'` names — use `fonts.*` so the swap works.

### Spacing · Radius
Spacing: `xs 4 · sm 8 · md 12 · lg 16 · xl 20 · xxl 24 · xxxl 32` (screen padding = 20).
Radius: `sm 8 · md 12 · lg 16 · xl 20 · xxl 24 · pill 999`.

### Motion (Reanimated)
| Token | Value | Use |
|---|---|---|
| `enter` | 300 ms, ease-out-quad, translateY 12 → 0 | content enter |
| `stagger` | 100 ms (60 ms for grids) | between groups |
| `exit` | 150 ms, translateY 0 → −12 | content exit |
| `press` | scale 0.97, 120 ms | every pressable |
| `iconSwap` | scale 0.25 → 1 + opacity, spring no bounce | heart, play/pause |

Rules: no bounce/overshoot (except the splash logo pop), interruptible shared-value
animations for interactive state, respect **Reduce motion** (`useReducedMotion`).

## Components (`mobile/src/components`)
| Component | Variants / props | Notes |
|---|---|---|
| `Button` | `primary` (gradient + glow), `glass`, `light` (white), `ghost`; `loading`, `disabled`, `icon` | 56 px, radius 16, haptic on primary |
| `PressableScale` | `scaleTo` | base of all tappables |
| `GlassCard` | `padding`, `radius`, `tone` | glass surface |
| `Chip` | `selected`, `icon`, `count` | filters, mood, singer |
| `Segmented` | `options`, `value` | AI song / My song |
| `TopBar` | `title`, `step (1–4)`, `right` | back + progress pills |
| `Input` | `label`, `prefix`, `hint`, `labelRight` (e.g. `5/40`), `size 'md'｜'sm'` | uppercase label, glass field, Hindi font via `useFontFamily` |
| `Select` / `BottomSheet` | `options`, `value` / `visible`, `title`, `maxHeightRatio` | shared bottom sheet |
| `WheelPicker` | `options`, `value`, `label` | iOS-style wheel inside a sheet |
| `BirthdayPicker` | `day`, `month`, `year`, `withYear`, `kind`, `forSelf`, `compact`; **new:** `copy` (own title/placeholder/missing/icon), `sheetNote`, `initial` (where the wheels start), `firstYear` | field + Day｜Month (｜Year) sheet; video dates by default, onboarding passes its own words |
| `LanguageSheet` / `LanguagePill` / `LanguageChoice` | — | Profile sheet / login `EN｜हि` pill / onboarding tiles (below) |
| `CollectionBanner` | `collections` (id, title, icon, colors; no price/count shown), `onOpen(id)` | Explore featured card: rotates through every category with templates. Title typewriter (`hooks/useTypewriter.ts`: 70 ms/letter, holds 2.6 s, erases 32 ms/letter, Hindi typed per whole letter via `letters()`), gold blinking caret, background + art crossfade 700 ms, gold page dots; paused when Explore is not focused; Reduce Motion = whole title swaps, no caret. Titles per slug in `t.explore.collectionTitles` (Shaadi Season, Birthday Bash, Couple Goals, Festive Vibes; other categories use their name) |
| `StepRail` / `StepSlide` | steps, active / title (Baloo 2) | song screen slide steps |
| `TemplateCard` | `template`, `width`, `height`, `showPrice` | gradient thumb, badge, play |
| `TabBar` | custom bottom tabs | Home · Explore · ＋ · Library · Profile |
| `StickyFooter` | children | surface sheet over content |
| `GlowBackground` | `variant` | radial SVG glows |
| `Lottie` | `name`, `loop`, `speed`, `resizeMode 'contain'｜'cover'` | confetti, equalizer, notes, loader, success, halo, bell, **onboarding** (full-screen background); Reduce Motion = still frame |
| `Screen` | `glow`, `scroll`, `footer`, `bottomInset`, `scrollRef`, **`background`** | `background` = a layer between the glow and the content (pointerEvents none) |
| `Icon` | 40+ stroke icons | 24 grid, 1.9 stroke |
| `Toggle`, `Badge`, `Avatar`, `SectionHeader`, `Waveform`, `Logo` | | |

### `LanguageChoice` (onboarding)
Two equal tiles in a row, 96 px high, radius `lg`: a big glyph in Baloo 2 800 (`Aa` / `अ`, 30 px) over the language name written in its own script and font (`fontFor(fonts.semibold, lang)`).
| State | Look |
|---|---|
| Default | `surface` fill, 1.5 px `border` ring, glyph `textSecondary`, name `muted` |
| Selected | 1.5 px **brand-gradient ring**, `surfaceRaised` fill, white text, 20 px gradient tick badge top-right |
| Press | `PressableScale` 0.97 + selection haptic; the whole app re-renders in that language at once |
A11y: `radiogroup` of two `radio`s with `selected` state.

## Patterns

### Onboarding (after login, once per user) — `app/onboarding.tsx`
One screen, not a numbered sequence. Desigma page **"Onboarding v1"** (01a empty date · 01b date sheet · 01c language revealed · 01d Hindi · Motion & Lottie spec).
- **Background:** `GlowBackground default` + the `onboarding` Lottie (`resizeMode="cover"`, 55% opacity, behind everything): music notes, hearts and four-point sparkles rise and sway, three soft orbs breathe; 360×800, 60 fps, seamless 8 s loop, vectors only. Generated by `mobile/scripts/lottie-onboarding.cjs` (edit its particle lists and run `node scripts/lottie-onboarding.cjs` from `mobile/`); a LottieFiles export named `onboarding-bg.json` can replace it.
- **Top row:** `LogoMark` 30 + app name; right: "Not you? **Log out**" (wrong Google account).
- **Headline:** Baloo 2 800, 32/38, left-aligned, greets the first name live ("Hi Rahul,\nnice to meet you"; empty = "Let's make it\npersonal") + `bodySm` muted subtitle.
- **Card 1 (GlassCard, gap 16):** `Input` "Your name" (pre-filled from the profile/Google name, max 40, counter) + "Date of birth" `BirthdayPicker withYear` (opens on 1 Jan 2000, years 1930 → now, own copy, caption once picked). No age check.
- **Card 2 (language):** appears with `enterUp` once name + date are filled and stays; title, `LanguageChoice`, caption "Change it any time in Profile."; the screen scrolls to it.
- **Footer:** `StickyFooter` — missing line "Add your … to continue" (info icon, fades) + disabled "Continue"; when filled: "Start making songs" with a sparkle icon.
- **Rules:** no skip, Android Back does nothing, no numbered steps, one motion moment (the language card). Gate: `useOnboardingGate()` in `(tabs)/_layout.tsx`.

## Accessibility
- Touch targets ≥ 44 px (`hitSlop` on small icons)
- Every icon-only button has `accessibilityLabel`
- Text contrast on glass ≥ 4.5:1 for body text (white / `#C9C3DA` on `#0A0A0F`)
