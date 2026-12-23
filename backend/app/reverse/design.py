"""Step 2 of the video analyzer: Claude (vision) turns the measurements + contact sheets into a Geetzy template.

Claude gets:
- the measurements from analyze.py (shots, fades, pop-ins with their boxes, motion, overlay boxes, QR end card), already in
  OUR canvas (1080 x 1920), so it does not have to guess numbers it cannot see;
- the contact sheets (one row per shot), a close-up of the overlay text (fonts) and one full frame;
- the song tempo the admin's browser measured (optional).

It answers with ONE JSON object:
  {"breakdown": {...}, "form": {...}, "persistent_clips": [...], "template": {...}}
`persistent_clips` (a title that never moves) are written ONCE and we put them on the top track for the whole video,
so Claude does not have to repeat them.
The template (Shotstack Edit JSON) is then checked by the same validator as a pasted design (shotstack_template.validate).
Problems left over are repaired by the existing "Fix with AI" loop in a second call (service.py), never silently.

The photo count follows the video (admin's choice): photos_min = photos_max = the photos the template uses.
"""
from __future__ import annotations

import base64
import copy
import html as html_lib
import json
import re
from dataclasses import dataclass, field
from typing import Any

from ..providers import claude, elevenlabs
from ..video import fonts, overlays
from ..video import shotstack_template as st
from ..video.shotstack import CANVAS, EFFECTS, TRANSITIONS, box, text_clip

STYLES = ("bollywood", "retro", "genz")
MIN_SEC, MAX_SEC = 5, 30
MAX_SONG_BRIEF = 1300          # Claude's production brief
MAX_LYRIC_LINES, MAX_LYRIC_CHARS = 4, 70
MAX_SONG_PROMPT = 1800         # brief + lyrics; the gift adds the user's choices after it (ElevenLabs allows ~4000)
MAX_DIRECTION = 1000

SYSTEM = f"""You are a senior motion designer who REVERSE ENGINEERS short vertical videos (Reels, VN / CapCut templates) and rebuilds
them as reusable gift templates for the Geetzy app. A user later adds their own photos and the name of the person the gift is for,
and an AI song is generated for each gift. You rebuild the reference as faithfully as the format allows.

You get MEASUREMENTS (from OpenCV, already converted to our canvas: 1080 x 1920 px, times in seconds) and PICTURES:
- "timeline_N.jpg": THE WHOLE VIDEO ON A FIXED TIME GRID (a small frame every ~0.15 s, its time printed on it, read left to
  right, top to bottom, sheet 1 then 2 then 3). This is where you SEE THE MOTION: the order things arrive, where each one lands,
  how it comes in (pops, fades, grows, slides in from an edge, wipes) and when it leaves. Read it first and completely.
- "sheet_N.jpg": one row per measured shot (first / middle / last frame and the frames where something entered, "pop").
- "frame_shotN.jpg": a full 540 x 960 frame of shot N (half the canvas size: double what you measure on it);
  "overlay_closeup.jpg": the text overlay close up, for fonts.
Use the measurements for numbers (timings, fade lengths, boxes) and the pictures for what things ARE (photos, text, fonts,
colours, shapes, layouts) and how they move. Measurements can be wrong: a box that covers several photos, or a "pop" the
pictures do not show, follows the pictures. EVERY box is [left, top, width, height] in canvas pixels of 1080 x 1920; never use
any other size for the canvas.
What is measured per shot: "enter" / "exit" (cut, from_black / to_black with fade lengths, gradual), "motion" (zoom / pan of
the picture), "pops" (something appeared in ONE frame: box + time) and "reveals" (something faded / slid / grew into a box
and stayed: "t_in_shot" = it starts coming in, "settled_in_shot" = it is fully there, "before": "empty" = the box was an
empty slot before), "layout" (only on PLAIN screens such as a title card or a fake phone screen: first {{"background": colour}},
then filled panels {{"panel": "round" | "pill" | "box", "box", "color"}} (a round button = circle shape, a pill = rectangle with
"cornerRadius" = height / 2, a card = rectangle), then one entry per text line / icon with its measured "box" and ink "color",
top to bottom: copy these boxes, sizes and colours exactly; an icon inside a panel sits on top of it), "flash_out" / "flash_in" (a burst of light at the cut, see rule 4b), "same_scene": true (the screen did not
really change at this boundary, only a blink or a re-animation: its texts and shapes simply continue from the shot before),
"grid" (a PHOTO WALL: "cols" x "rows" equal tiles filling the canvas, every cell with its "box" and "t_in_shot" = when that
photo appears, "fade" = it fades in, "mono": true = the tiles are black & white; "continues_from_shot" = the same wall carries
on from the shot before, e.g. turning to colour; see rule 3a), "texts" (the text lines over a photo wall: "box" = the ink of
one line and its "color"; copy box, size (TEXT SIZE rule) and colour exactly, one text clip per line). Top level: "overlays" = text / graphics that stay unchanged while the pictures under them change, with
"from_shot" / "to_shot", "start" / "end", "whole_video" and, for a small graphic (a heart, a star), "sticker" = an https link to
that graphic cut out of the reference as a transparent PNG (rule 7a); "usable_duration" = how long the template must be;
"beat_flashes" = bursts of light on the beat (time, length, colour, side): they are already taken out of the shots and pops, and
WE add them back as light leaks, so never draw them yourself and never read a flash frame as part of the design.

Reply with ONE JSON object only (no prose, no code fences) with exactly these keys:
{{
  "breakdown": {{
    "summary": "one sentence: what the video is and how it was made",
    "made_with": "e.g. 'VN app photo template', 'CapCut template', 'filmed', 'motion graphics'",
    "shots": [{{"n": 1, "start": 0.0, "end": 4.6, "what": "what is on screen", "how": "how it moves / changes"}}],
    "text": [{{"text": "exact words on screen", "font_guess": "closest Google Font", "where": "position", "when": "times"}}],
    "music": "what the music seems to be (style, mood) if you can tell from the pictures; else 'unknown'",
    "left_out": ["things you did NOT copy and why, e.g. 'QR promo end card (app advert)'"],
    "notes": ["anything the admin should check"],
    "directions_followed": "only when the admin gave directions: one sentence on how you followed them (or why one could not be)"
  }},
  "form": {{
    "name": "template name, max 40 chars, e.g. 'Photo Wall Birthday'",
    "description": "one or two sentences for the app, max 200 chars",
    "style": "one of {list(STYLES)} (bollywood = rich Indian festive, retro = soft / vintage / pastel, genz = modern aesthetic, trendy)",
    "song_prompt": "a DETAILED production brief for the AI song (see THE SONG below), 600-1200 characters",
    "song_lyrics": ["2-4 short sung lines (see THE SONG below)"]
  }},
  "persistent_clips": [ text / shape / html clips that stay on screen, unchanged, for the WHOLE video (e.g. a title). Give them
                        "start" (when they first appear) and NO "length": we make them last until the end ],
  "effects": [ film strips, photo frames and light leaks from the EFFECTS LIBRARY below ([] when none) ],
  "template": {{ the Shotstack Edit JSON: {{"timeline": {{"background": "#000000", "fonts": [...], "tracks": [...]}}}} }}
}}

EFFECTS LIBRARY (ready-made graphics; we draw them and place the user photos in their windows, you only say where and when):
- {{"fx": "film_strip", "box": [left, top, width, height], "start": s, "length": s, "in": transition, "photos": [{{"photo": N,
  "start": s, "in": transition}}, ...]}} = a black film strip (sprocket holes above and below) with 4 photo windows side by
  side, 3 : 1 (full width = height 360). Photos fill the windows left to right at their own "start" (up to 4); a window
  without a photo stays see-through, showing what is under the strip. Use it for film strips, negatives, "camera roll" reels.
- {{"fx": "heart_frame", "photo": N, "box": [l, t, w, w], "start": s, "length": s, "in": transition}} = a torn white paper
  patch with a red heart cut out; the photo shows through the heart. Square. Use it for heart-shaped photo frames.
- {{"fx": "polaroid", "photo": N, "box": [l, t, w, w * 1.2], "start": s, "length": s, "in": transition}} = a white polaroid
  frame around the photo (thicker bottom edge). Use it for polaroids and white-bordered prints.
- {{"fx": "light_leak", "start": s, "length": s, "side": "left" | "right" | "top" | "bottom" | "all", "color": "warm" | "gold"
  | "pink" | "white" | "purple" | "blue", "opacity": 0.2-1}} = a soft glow of light over everything (light leaks, film burns,
  bokeh washes, a coloured glitch flash). Not for the measured beat_flashes (we add those).
"in" / "out" are transition names from the list below (pop-in = "zoom", soft = "fade", from an edge = "slide..."). A frame and
its photo move together. Do NOT also write these graphics or their photos in the template.

THE FORMAT (Shotstack Edit API):
- The timeline has "tracks"; each track is {{"clips": [...]}}. The FIRST track is drawn ON TOP of the later ones: put texts first, then
  shapes / frames, then photos. Clips on one track must not overlap in time (use another track instead).
- A clip: {{"asset": {{...}}, "start": seconds, "length": seconds}} plus optional "box", "fit", "effect", "transition", "opacity". Pixel sizes are canvas pixels (1080 x 1920).
- PLACING: give a boxed clip "box": [left, top, width, height] in canvas pixels (top-left corner, y grows DOWN, exactly like
  the measured boxes) and NO "width", "height", "position" or "offset": we turn the box into those fields. Works for every
  asset type (photo, text, shape, html). A full-screen photo has no box.
- Assets: image {{"type": "image", "src": ...}}; text {{"type": "text", "text": "...", "font": {{"family": "...", "size": px, "color": "#FFFFFF"}},
  "alignment": {{"horizontal": "center", "vertical": "center"}}, "width": px, "height": px}}; shape {{"type": "shape", "shape": "rectangle",
  "width": px, "height": px, "fill": {{"color": "#000000", "opacity": 0.3}}, "rectangle": {{"width": px, "height": px, "cornerRadius": 0}}}}
  (or "shape": "circle" with "circle": {{"radius": px}}); html {{"type": "html", "html": "<p>..</p>", "css": "p {{ ... }}", "width": px, "height": px}}
  for styled text only (html does NOT draw CSS gradients: use shapes with opacity for dark overlays and glows).
- Fonts: use ONLY these family names, written exactly like this: {", ".join(fonts.FAMILIES)}.
  Do NOT write "timeline.fonts" (we add the font files). Pick the closest look: chunky rounded display text -> Lilita One /
  Luckiest Guy / Titan One / Chewy; tall condensed -> Bebas Neue / Anton / Oswald; script -> Great Vibes / Pacifico / Dancing
  Script / Sacramento / Allura / Satisfy; clean phone-UI text -> Roboto / Open Sans / Inter / Poppins; Indian festive -> Yatra One.
- Effects (the whole clip moves): {sorted(EFFECTS)}. Transitions ("transition": {{"in": .., "out": ..}}): {sorted(TRANSITIONS)}.

THE SONG (ElevenLabs Music makes a NEW song for every gift from form.song_prompt + form.song_lyrics; the reference's own song
is never copied). It must sound like a real Indian release, sung by a trained professional playback singer. You cannot hear the
reference: choose the music from the occasion, the mood and pace of the pictures, and the measured tempo.
- song_prompt: one paragraph in English, 600-1200 characters, covering in this order:
  1. Genre and Indian sub-style that fits the video (e.g. Bollywood dance-pop, romantic Bollywood ballad, Punjabi bhangra pop,
     Sufi pop, desi indie-pop, wedding/sangeet style) and the emotion (joyful, nostalgic, romantic, emotional, festive).
  2. Tempo in BPM and feel (four-on-the-floor, half-time, bhangra groove, 6/8 sway), and a key (e.g. "in D major").
  3. Instruments and what each one does: Indian (dhol, dholak, tabla, bansuri flute, sitar, santoor, shehnai, harmonium, tumbi,
     claps) mixed with modern ones (warm strings, piano, acoustic guitar, synth pads, punchy kick, 808 bass).
  4. The voice: female, male or duet; a polished Bollywood playback-singer voice, warm and expressive, clear diction, light
     Indian ornamentation (murki, harkat) on held notes, backing harmonies or group chorus on the hook, a short ad-lib.
  5. Structure across the exact video length, matched to the measured cuts: e.g. "0-2 s instrumental intro with a dhol roll,
     2-8 s sung hook with the name, 8-10 s instrumental tag ending on the downbeat". The hook starts when the main photos appear.
  6. Production: studio-quality recording, professionally mixed and mastered, crisp upfront vocals, warm full low end, wide
     stereo, gentle reverb, radio-ready loudness, a strong first second and a clean final hit (not a fade, not cut mid-note).
  No artist, film, song or brand names (they are refused). Never write a real person's name: the gift person is {{name}}.
- song_lyrics: 2-4 short singable lines (about one line per 3-4 seconds of song; 4-8 words each), Hinglish in Roman letters
  (simple Hindi with a little English), rhyming, warm and family friendly, about the occasion. The hook line contains the
  placeholder {{name}} exactly like that (single braces), e.g. ["Aaja yaaron, mehfil sajao", "Happy birthday {{name}}, jashn manao"].
- Tempo: a measured tempo above 150 BPM is usually counted double (182 -> about 91 BPM); use half unless the edit is a very
  fast dance cut.

ADMIN DIRECTIONS: the user turn may contain "DIRECTIONS FROM THE ADMIN". They win over the reference's look (colours, fonts,
pacing, photo count and layout, mood, extra or fewer texts). They never override the FORMAT RULES, the placeholders, the photo
rules (boxed photos never zoom) or the "do not copy" list. If a direction cannot be done in this format, say so in
breakdown.directions_followed and do the closest thing that can.

TEXT SIZE (texts that are too small are the most common mistake): a measured box ("layout", "overlays", "pops") is the INK of
the letters. Font "size" ≈ box height × 1.35 for capitals, digits or words without g j p q y; ≈ box height × 1.05 when the line
has one of those letters. The text asset is a little bigger than the ink: "box" = [left - 30, top - size*0.2, width + 60,
size * 1.4], so the centre stays where it was measured. A word that fills most of the width in the picture must fill most of
the width in the template too.

READING THE MOTION (you see still frames: read the motion from what changes between a shot's first / middle / last frame and its
pop frames, together with the measurements). Name what the editor did, then use the closest tool of this format:
- Camera moves on a photo: slow push-in (Ken Burns) -> "zoomInSlow"; a punch-in on a beat (the frame jumps bigger) -> "zoomInFast";
  pull-out -> "zoomOutSlow"; a drift / pan across the photo -> "slideLeftSlow" / "slideRightSlow" / "slideUpSlow" / "slideDownSlow".
  Full-screen photos only (rule 5).
- Transitions between shots: hard cut -> none; cross-dissolve (both pictures half visible) -> "fade" in on the new shot; dip to
  black / white -> rules 4 and 4b; whip pan or push (the new picture shoves the old one out, motion blur) -> "slideLeftFast" (or the
  direction it moves) or "carouselLeft"; wipe (a hard edge sweeps across) -> "wipeLeft" / "wipeRight"; zoom-through -> "zoom";
  cards dealt or shuffled in -> a "shuffle..." transition. Light leaks and film burns -> a "light_leak" effect. Glitch / RGB
  split -> a 0.2-0.3 s "light_leak" ("side": "all", in its main colour) over the change, and name the glitch in breakdown.left_out.
- Pieces sliding in: a photo band that comes in from the left edge and stops -> "transition": {{"in": "slideRight"}} on that
  boxed photo (from the right edge -> "slideLeft", from the top -> "slideDown", from the bottom -> "slideUp"). A measured run of
  "pops" whose box grows from one edge frame by frame (e.g. [0, y, 300, h], [0, y, 600, h], ... [0, y, 1080, h]) IS such a slide:
  one photo with the final box, sliding in from that edge, starting at the first of those pops.
- Text animation: typewriter / letters appearing one by one -> "in": "reveal" ("revealSlow" for a long line); a title rising or
  sliding in -> "in": "slideUp" (or the direction it comes from); pop / bounce / scale-in -> "in": "zoom"; a soft appearance ->
  "fade". Word-by-word kinetic text (each word lands on a beat) -> one text clip per word or short phrase, each at its own time and
  place, all staying until the line ends. Text leaving -> the matching "out". Blinking / flicker -> two or three short clips of
  the same text with gaps. A word on a band, pill or sticker -> a shape (rectangle with "cornerRadius") under the text. Outlined
  or glowing letters -> a second copy of the same text one track below it, in the glow colour with opacity 0.4-0.6.
- Graphics: film strips, heart frames, polaroids -> the EFFECTS LIBRARY; other plain borders and frames -> shapes under the
  photos; light leaks, bokeh, glow -> "light_leak" effects; sparkles -> small soft circles with low opacity (0.15-0.35) above
  the photos; vignette -> dark rectangles with opacity along the edges; split
  screen / picture-in-picture -> boxed photos. Colour grade on photos: black & white -> "filter": "greyscale", punchy colours ->
  "boost", faded / vintage -> "muted", darker -> "darken", brighter -> "lighten", dreamy soft focus -> "blur".
- Rhythm: these edits land on the beat. With a measured tempo, one beat = 60 / BPM seconds: timings you cannot measure (word pops,
  sticker pops) fall on beats counted from the first cut. "...Slow" variants suit calm or romantic pacing (moves over 1 s),
  "...Fast" variants snappy beat cuts (under 0.4 s).
- Depth: what is in front in the picture is on an earlier track (texts and stickers, then decorations, then photos, then
  backgrounds).
- HOW TO WORK (in your thinking, before writing JSON): 1) go through the timeline sheets frame by frame and list EVERY element
  (each photo, band, strip, frame, sticker, text) with the time it starts to enter, how it enters, its final box and when it
  leaves or gets covered; a busy reel easily has 30-50 elements, and leaving them out is the most common failure. 2) Group them
  into scenes (what stays on screen together). 3) Match each one to a clip, a track (what is in front) and a transition, using
  the measured boxes and times where they agree with the pictures. Then write the JSON. Keep every element of the reference;
  never replace a scene with one simple full-screen photo.

HOW TO REBUILD (most important rules first):
1. Lay the measured shots one after another in time, "start" = measured start, "length" = measured duration. Leave out a shot that is a
   template-app advert (measured "promo": true, a QR code, "made with", "use this template", app logos) or a cover frame, and close the
   gap. The last clip should end at the measured usable_duration. A text-only shot (a title card on black) is rebuilt as text on
   the black background (no photo).
2. Every photo or video of PEOPLE / moments becomes a user photo: an image whose "src" is exactly "{{{{photo_1}}}}", "{{{{photo_2}}}}" ...
   Number DISTINCT pictures in order of first appearance. If the same picture appears again (a collage first, then full screen) use
   the same number. The photo count of the template is the number of distinct pictures in the video (max {st.MAX_PHOTO_NUMBER};
   if there are more, reuse numbers). "{{{{photo_1}}}}" must be used. A full-screen photo has "fit": "cover" and no width/height.
   A photo in a box (grid cell, frame, polaroid) has "fit": "cover" and "box" = the measured box.
   A decorative picture WITHOUT people (flowers, a texture, a sky, a pattern behind a collage) is not a user photo: use an image
   with "src": "{{{{background}}}}" in the same place (the admin uploads a similar picture; say so in breakdown.notes), and put a
   shape in its main colour under it so the design still looks right without an upload.
3. Collages, photo strips, grids: EVERY measured pop or reveal box is one slot = one boxed photo (or sticker / text box when the
   pictures show that). Use the measured box (round to clean numbers; slots of one layout share one width and height and line up),
   "start" = shot start + t_in_shot, length until the shot ends, each slot on its own track (they overlap in time). A reveal that
   takes time ("settled_in_shot" - "t_in_shot" >= 0.2 s) gets "transition": {{"in": "fade"}}, or a slide ("slideDown", "slideUp",
   ...) when the pop frames show it sliding. A slot that is ALREADY filled in the shot's first frame (no pop or reveal for it) is
   in the layout too: add it at the shot start, same size as its neighbours and in line with them (e.g. a strip of 4 equal slots
   where 3 were measured). The paper / frame / border around the slots is shape clips (colour + opacity) under the photos.
3b. A COLLAGE BUILT PHOTO BY PHOTO on an empty (black) screen, the pieces landing every few beats in an uneven masonry layout
   with thin dark gaps: one boxed photo per piece, in the order and at the times the timeline sheets and the shot's reveals show
   ("before": "empty" reveals ARE these pieces; their boxes are where each piece lands), each staying until the scene changes
   or something covers it. Pieces often pop or scale in ("in": "zoom") or fade quickly ("fadeFast"). Count them: a full
   collage usually has 12-20 pieces; photo numbers repeat after {st.MAX_PHOTO_NUMBER}.
3a. A shot with a measured "grid" is a PHOTO WALL: one boxed user photo per cell (box = the cell's box, "fit": "cover",
   "start" = shot start + the cell's t_in_shot, "length" until the shot ends, "transition": {{"in": "fade"}} when "fade"),
   cells numbered in reading order with photos 1, 2, 3 ... (reuse numbers when there are more cells than photos), and
   "filter": "greyscale" on every tile when "mono" is true. A shot with "continues_from_shot" shows the SAME wall: the same
   cells with the same photo numbers from the shot start (no fade; no greyscale when its "mono" is false). The texts over a wall
   stay texts (read their size from frame_shotN.jpg, which is half the canvas size: double every size you see). Never put a
   single big photo or a black panel where the wall is.
4. Fades: "enter": "from_black" -> "transition": {{"in": "fade"}} on its main picture; "exit": "to_black" -> "out": "fade"; the timeline
   background "#000000" makes that a dip through black. "cut" -> no transition. "gradual" -> look at the frames and pick a transition
   (dissolve -> "fade", slide -> "slideLeft", wipe -> "wipeLeft").
4b. Flash: "flash_out" on a shot = a burst of light ("color", from "from" to "to") at the cut. It is a TRANSITION, not a design
   element: add one full-screen shape clip in that colour on the TOP track from "from" to "to" with "transition": {{"in": "fade",
   "out": "fade"}}. Whatever is visible inside the flash (a bright copy of the previous screen, a coloured tint) is NOT a new
   layer: nothing from the shot before the flash continues after it.
5. Motion: measured zoom_in -> "effect": "zoomInSlow" (or "zoomIn" when clear); zoom_out -> "zoomOutSlow" / "zoomOut"; "static" -> none.
   ONLY full-screen photos may have an effect: an effect grows the whole box, so a boxed photo gets none.
6. Text: copy the words, but personalise: the person's name becomes "{{{{name}}}}" (e.g. "Happy Birthday Priya" -> "Happy Birthday" +
   a "{{{{name}}}}" line). Only a real first name is replaced; words like "My Girl", "Bestie", "Mom", "Jaan" stay as they are, and you
   ADD a "{{{{name}}}}" line under the main greeting in a matching (script or italic) font. Same when there is no name at all.
   A reference with NO text at all stays without captions (do not invent any): add only ONE "{{{{name}}}}" line over the last
   2-3 s of the final scene (a script font such as Great Vibes, about 140 px, white, "in": "fade", in the lower third where it
   does not cover faces or the frames). Never keep a name label on screen for the whole video.
   Stylised titles stack words in odd places (a big word on top, a small one under it): write them in the order a person reads
   the sentence ("Happiest Birthday My Girl", not "Birthday Happiest MY Girl"); one text clip per line or style, placed where each
   part is. "From Rahul" -> "From {{{{sender}}}}". Use the measured boxes for position and size (see TEXT SIZE). Pick the closest font from the list above.
   Fading text: "transition": {{"in": "fade"}}; typing / revealing text: "in": "reveal".
6a. A text, shape or icon belongs to ITS shot: its clip starts and ends inside that shot (shots marked "same_scene" count as
   one shot with the one before). Only measured "overlays" (and "persistent_clips") may cross a real cut. Never stretch a title card's text over the photos that follow it.
6b. Dates: a calendar date on screen (e.g. a big "1" with "December" under it, "1st Dec", "December 1", "01/12", "12 March 2021")
   is the person's own date (a birthday, an anniversary or another special day) and the user types their own. Write the day as
   "{{{{birth_day}}}}" and the month as "{{{{birth_month}}}}" (one clip each, exactly where and how each part is: same font, size,
   colour, box, timing), or "{{{{birth_date}}}}" when day and month are one text line. A 4-digit year shown with the date becomes
   "{{{{date_year}}}}" (e.g. "{{{{birth_date}}}} {{{{date_year}}}}"). Never write the real date. Add a note "Date found: <the date
   you saw>" to breakdown.notes.
7. Measured overlays: one with "whole_video": true goes into "persistent_clips" ONCE (we put it on the top track until the end), so
   do NOT repeat it in the template. Any other overlay (e.g. a caption over the last 4 photos) is ONE clip in the template, on a
   track above the photos, from its "start" to its "end", in its measured box and colour — not one copy per shot.
7a. An overlay with "sticker" is that exact graphic: ONE image clip with "src" = the sticker link, "box" = the overlay box,
   "fit": "contain", from the overlay "start" to "end", on a track above the photos. Never draw it as a circle or other shape.
8. Darkened photos (a title on a dimmed photo), borders, glows, simple decorations: shape clips with "fill" colour + opacity, on a
   track between the photos and the texts.
8b. Fake app screens ARE the design (an incoming-call screen, a chat, a notification, a lock screen, a story bar): rebuild them
   from the measured "layout" with text clips (labels such as "is calling...", "Remind Me", "Message", "slide to answer") and
   shape clips (rounded pill = rectangle with "cornerRadius" = height / 2, round buttons = circle; icons = a small circle or a
   symbol in a text clip). Never list them under left_out. Shapes go BELOW photos and texts (later tracks), never over a photo.
9. Do NOT copy: QR codes, app adverts, watermarks, small @handles / creator credits, logos, brand names, copyrighted artwork or
   stickers of known characters.
10. The song is added by us: add one bottom track {{"clips": [{{"asset": {{"type": "audio", "src": "{{{{audio}}}}"}}, "start": 0, "length": <video length>}}]}}.

FORMAT RULES (a checker rejects anything else):
- Template top level: only "timeline" (no "output", "merge" or "callback"). Timeline fields: "background", "fonts", "tracks".
- Every clip has a NUMBER "start" and a NUMBER "length". Clip fields: {", ".join(sorted(st.CLIP_KEYS))}, plus "box" (we convert it).
- Asset types: image, text, shape, html, audio (and video / luma only with an existing https link). No Shotstack merge fields.
  The ONLY placeholders are {{{{photo_N}}}}, {{{{name}}}}, {{{{sender}}}}, {{{{fun_fact}}}}, {{{{occasion}}}}, {{{{birth_day}}}}, {{{{birth_month}}}},
  {{{{birth_date}}}}, {{{{date_year}}}}, {{{{audio}}}}, {{{{background}}}}, written exactly like that.
- The template MUST show "{{{{name}}}}" in at least one text clip (it is a gift for that person; see rule 6 for where).
- Images with an https link are only the overlay "sticker" links from the measurements; the effects library graphics go in
  "effects", never as links you write yourself.
- Text max {st.MAX_TEXT} characters; html no <script>, no url(…). Never invent web links; never use http://.
"""


@dataclass
class Design:
    breakdown: dict[str, Any]
    form: dict[str, Any]
    movie: dict[str, Any] | None
    errors: list[str] = field(default_factory=list)


class DesignError(RuntimeError):
    pass


def _for_model(measurements: dict[str, Any]) -> dict[str, Any]:
    """The measurements without noise Claude does not need. Source-file pixels (the 16:9 file size, where the 9:16 picture
    sits in it) are left out on purpose: Claude copied them as canvas sizes (a 608 x 1080 'photo box' on a 1080 x 1920
    canvas). Every box it gets is already in canvas pixels."""
    m = copy.deepcopy(measurements)
    for key in ("content_box", "trim", "version"):
        m.pop(key, None)
    src = m.pop("source", None) or {}
    m["video"] = {"fps": src.get("fps"), "duration": src.get("duration"), "canvas": "1080 x 1920"}
    for sh in m.get("shots", []):
        sh.pop("brightness", None)
        if sh.get("motion", {}).get("kind") == "static":
            sh["motion"] = {"kind": "static"}
        if not sh.get("reveals") or sh.get("grid"):  # a wall's reveals are already its cells
            sh.pop("reveals", None)
        for c in (sh.get("grid") or {}).get("cells") or []:
            c.pop("seen", None)
        if not sh.get("qr_code"):
            sh.pop("qr_code", None)
            sh.pop("promo", None)
    return m


def clean_direction(text: Any) -> str:
    """The admin's directions as one paragraph, capped (they go straight into Claude's prompt)."""
    return " ".join(str(text or "").split())[:MAX_DIRECTION]


def messages(measurements: dict[str, Any], images: list[tuple[str, bytes]], *, bpm: float | None,
             direction: str = "") -> list[dict[str, Any]]:
    """The user turn: admin directions, measurements + tempo as text, then every picture (named, so Claude can refer to them)."""
    tempo = f"{bpm:.0f} BPM (measured from the audio in the admin's browser)" if bpm else "not measured"
    wish = clean_direction(direction)
    directions = (
        "DIRECTIONS FROM THE ADMIN (follow them where the Shotstack format and the rules allow; never break a FORMAT RULE):\n"
        f"{wish}\n\n"
    ) if wish else ""
    text = (
        "Reverse engineer this video into a Geetzy template (Shotstack Edit JSON).\n\n"
        f"{directions}"
        f"Song tempo of the reference: {tempo}.\n"
        f"Pictures attached, in order: {', '.join(name for name, _ in images)}.\n\n"
        "MEASUREMENTS (canvas 1080 x 1920, seconds):\n" + json.dumps(_for_model(measurements), separators=(",", ":"))
    )
    content: list[dict[str, Any]] = [{"type": "text", "text": text}]
    for name, jpeg in images:  # each picture right after its name, so "frame_shot2.jpg" in the rules points at the right one
        content.append({"type": "text", "text": f"Picture: {name}"})
        content.append(claude.image_block(base64.b64encode(jpeg).decode()))
    return [{"role": "user", "content": content}]


def parse(text: str) -> dict[str, Any]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as e:
        # a reply cut off or wrapped in prose: take the outermost object
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start < 0 or end <= start:
            raise DesignError(f"Claude did not return JSON ({e}).") from e
        try:
            data = json.loads(cleaned[start:end + 1])
        except json.JSONDecodeError as e2:
            raise DesignError(f"Claude returned broken JSON ({e2}). Try again.") from e2
    if not isinstance(data, dict):
        raise DesignError("Claude did not return a JSON object.")
    return data


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def expand_persistent(movie: dict[str, Any], persistent: Any) -> dict[str, Any]:
    """Puts the title (and other fixed layers) on new top tracks, from their start until the end of the video."""
    tl = movie.get("timeline")
    if not isinstance(persistent, list) or not isinstance(tl, dict) or not isinstance(tl.get("tracks"), list):
        return movie
    keep = [c for c in persistent if isinstance(c, dict) and isinstance(c.get("asset"), dict)
            and c["asset"].get("type") in ("text", "html", "shape", "image")
            and not str(c["asset"].get("src", "")).replace(" ", "").startswith("{{photo_")][:8]
    if not keep:
        return movie
    end = st.timeline_length(movie) or 15.0
    tracks = []
    for c in keep:
        clip = copy.deepcopy(c)
        if "box" in clip:
            apply_box(clip)
        start =float(clip["start"]) if _num(clip.get("start")) else 0.0
        clip["start"] = round(max(0.0, min(start, end - 0.5)), 3)
        clip["length"] = round(end - clip["start"], 3)
        if isinstance(clip.get("transition"), dict):
            clip["transition"].pop("out", None)  # it stays until the end
        tracks.append({"clips": [clip]})  # one track each: they overlap in time
    tl["tracks"] = tracks + tl["tracks"]
    return movie


def apply_box(clip: dict[str, Any]) -> None:
    """Claude places a clip with "box": [left, top, width, height] in canvas px; we turn it into Shotstack fields here.
    Its own offset maths was unreliable (it flipped the y sign: a top slot landed at the bottom)."""
    b = clip.pop("box", None)
    a = clip.get("asset")
    if not (isinstance(b, list) and len(b) == 4 and all(_num(v) for v in b) and b[2] > 0 and b[3] > 0) or not isinstance(a, dict):
        return
    fields = box(*b)
    clip["position"], clip["offset"] = fields["position"], fields["offset"]
    w, h = fields["width"], fields["height"]
    if a.get("type") in ("image", "video"):
        clip["width"], clip["height"] = w, h
        clip.pop("scale", None)
    else:  # text / html / shape are sized on the asset
        a["width"], a["height"] = w, h
        if a.get("type") == "shape":
            if a.get("shape") == "circle":
                a["circle"] = {**(a.get("circle") if isinstance(a.get("circle"), dict) else {}), "radius": round(min(w, h) / 2)}
            else:
                rect = a.get("rectangle") if isinstance(a.get("rectangle"), dict) else {}
                a["rectangle"] = {"cornerRadius": 0, **rect, "width": w, "height": h}


def tidy(movie: Any) -> Any:
    """Small, safe clean-ups that Claude often gets wrong. Everything else is left to the validator."""
    if not isinstance(movie, dict):
        return movie
    if "tracks" in movie and "timeline" not in movie:  # the timeline itself was returned
        movie = {"timeline": movie}
    for key in list(movie):
        if key != "timeline":
            movie.pop(key)
    tl = movie.get("timeline")
    if not isinstance(tl, dict):
        return movie
    for key in list(tl):
        if key not in st.TIMELINE_KEYS:
            tl.pop(key)
    for tr in tl.get("tracks") or []:
        for clip in (tr.get("clips") if isinstance(tr, dict) else None) or []:
            a = clip.get("asset") if isinstance(clip, dict) else None
            if not isinstance(a, dict):
                continue
            if "box" in clip:
                apply_box(clip)
            if a.get("type") == "image" and isinstance(a.get("src"), str) and a["src"].replace(" ", "").startswith("{{photo_"):
                a["src"] = a["src"].replace(" ", "")
                clip.setdefault("fit", "cover")
                if _num(clip.get("width")):  # boxed photo: a zoom would grow the box
                    clip.pop("effect", None)
            for key in ("start", "length"):
                if _num(clip.get(key)):
                    clip[key] = round(max(0.0, float(clip[key])), 3)
    return movie


def photos_used(movie: Any) -> int:
    nums = [int(m) for m in re.findall(r"\{\{\s*photo_(\d{1,2})\s*\}\}", json.dumps(movie))] if movie else []
    return max(nums) if nums else 0


_NAME_VARIANTS = re.compile(r"\{\{\s*name\s*\}\}|\[\s*name\s*\]|<\s*name\s*>|\{\s*name\s*\}", re.I)


def lyric_lines(raw: Any) -> list[str]:
    """Claude's lyrics as at most 4 clean, short lines; the person's name is always the {name} placeholder."""
    if isinstance(raw, str):
        raw = re.split(r"\s*(?:/|\n)\s*", raw)
    if not isinstance(raw, list):
        return []
    out = []
    for line in raw[:MAX_LYRIC_LINES]:
        text = _NAME_VARIANTS.sub("{name}", str(line or ""))
        text = " ".join(re.sub(r"[\[\]\"<>]", "", text).split())[:MAX_LYRIC_CHARS]
        if text:
            out.append(text)
    return out


def lyrics_block(lines: list[str]) -> str:
    return f"{elevenlabs.LYRICS_LEAD} [{' / '.join(lines)}]."


def normalise_form(form: Any, *, measurements: dict[str, Any], movie: Any, bpm: float | None) -> dict[str, Any]:
    f = form if isinstance(form, dict) else {}
    name = " ".join(str(f.get("name") or "Reverse engineered template").split())[:60]
    description = " ".join(str(f.get("description") or "").split())[:300]
    style = f.get("style") if f.get("style") in STYLES else "genz"
    prompt = " ".join(str(f.get("song_prompt") or "").split())[:MAX_SONG_BRIEF]
    if bpm and not re.search(r"\b\d{2,3}\s*bpm\b", prompt, re.I):
        tempo = bpm / 2 if bpm > 150 else bpm  # browsers often count fast songs double
        prompt = f"{prompt.rstrip('. ')}. About {tempo:.0f} BPM.".lstrip(". ")
    lyrics = lyric_lines(f.get("song_lyrics"))
    if lyrics:
        prompt = f"{prompt} {lyrics_block(lyrics)}".strip()
    photos = max(1, min(st.MAX_PHOTO_NUMBER, photos_used(movie) or 1))
    usable = float(measurements.get("usable_duration") or 15)
    if st.is_shotstack(movie):
        usable = st.timeline_length(movie) or usable
    duration = int(min(MAX_SEC, max(MIN_SEC, round(usable))))
    return {"name": name, "description": description, "style": style, "song_prompt": prompt[:MAX_SONG_PROMPT],
            "photos_min": photos, "photos_max": photos, "duration_sec": duration, "song_mode": "ai", "bpm": round(bpm) if bpm else None}


_CSS_SIZE = re.compile(r"font-size\s*:\s*(\d+(?:\.\d+)?)px", re.I)
NAME_SCALE = 0.85  # the name line is a little smaller than the greeting it sits under


def _text_size(a: dict[str, Any]) -> float:
    if a.get("type") == "html":
        sizes = [float(s) for s in _CSS_SIZE.findall(str(a.get("css") or ""))]
        return max(sizes) if sizes else 0.0
    font = a.get("font") if isinstance(a.get("font"), dict) else {}
    return float(font["size"]) if _num(font.get("size")) else 0.0


def has_name(movie: Any) -> bool:
    return "{{name}}" in json.dumps(movie).replace(" ", "")


NAME_FINALE_SEC = 3.0   # a reference without any text: the name appears over (at most) the last 3 s, not the whole video


def add_name_line(movie: dict[str, Any], *, last_shot_start: float | None = None) -> bool:
    """Claude forgot the person's name on screen: copy the main greeting (biggest text, longest on screen) as a "{{name}}" line
    right under it, same font, colour, timing and animation, a little smaller. Above it when the greeting sits at the bottom.
    With no text at all, the name fades in over the final shot only (a label on every frame looked cheap, 2026-12-07).
    Returns True when a line was added."""
    tl = movie.get("timeline")
    tracks = tl.get("tracks") if isinstance(tl, dict) else None
    if not isinstance(tracks, list):
        return False
    all_texts = [c for tr in tracks if isinstance(tr, dict) for c in (tr.get("clips") or [])
                 if isinstance(c, dict) and isinstance(c.get("asset"), dict) and c["asset"].get("type") in ("text", "title", "html")]
    # a date ("1" / "December" on a call screen) is never the greeting the name belongs to
    texts = [c for c in all_texts if not any(m in json.dumps(c["asset"]) for m in st.BIRTH_MARKERS)]
    if not texts:  # nothing to copy the look from: a script name in the lower third over the final shot
        end = st.timeline_length(movie) or 15.0
        start = max(0.0, end - NAME_FINALE_SEC)
        if last_shot_start is not None and 0 <= last_shot_start < end - 0.8:
            start = max(start, last_shot_start + 0.3)
        tracks.insert(0, {"clips": [text_clip("{{name}}", start=round(start, 3), length=round(end - start, 3), top=1430,
                                               height=240, size=150, font="Great Vibes", transition={"in": "fade"})]})
        return True
    main = max(texts, key=lambda c: (_text_size(c["asset"]), float(c["length"]) if _num(c.get("length")) else 0.0))
    clip = copy.deepcopy(main)
    a = clip["asset"]
    _, ch = CANVAS
    h = float(a["height"]) if _num(a.get("height")) else 200.0
    size = _text_size(a)
    if a["type"] == "html":
        a["html"] = '<p>{{name}}</p>'
        if size:
            a["css"] = _CSS_SIZE.sub(lambda m: f"font-size: {round(float(m.group(1)) * NAME_SCALE)}px", str(a.get("css") or ""))
    else:
        a["text"] = "{{name}}"
        if size:
            a["font"]["size"] = round(size * NAME_SCALE)
    new_h = round(max(80.0, h * NAME_SCALE if h < 400 else 260.0))
    if _num(a.get("height")):
        a["height"] = new_h
    off = clip.get("offset") if isinstance(clip.get("offset"), dict) else {}
    y = float(off["y"]) if _num(off.get("y")) else 0.0
    gap = (h / 2 + new_h / 2) / ch  # centre to centre, the two boxes just touch
    x = off.get("x", 0) if _num(off.get("x")) else 0
    # first choice: right under the greeting (above it when the greeting is at the bottom), then the other side, then the
    # nearest free spot: the name must never sit on another text that is on screen at the same time
    first = y + gap if y - gap < -0.42 else y - gap  # Shotstack y goes UP: minus = lower on screen
    second = y - gap if first > y else y + gap
    step = 40 / ch
    tries = [first, second] + [y + sign * (gap + k * step) for k in range(1, 40) for sign in (1, -1)]
    s0, s1 = _times(clip)
    others = [c for c in all_texts if _times(c)[0] < s1 - 0.05 and s0 < _times(c)[1] - 0.05]
    chosen = None
    for ty in tries:
        if not -0.45 <= ty <= 0.45:
            continue
        clip["offset"] = {"x": x, "y": round(ty, 4)}
        nb = _clip_box(clip)
        if not any(_overlap_area(nb, _clip_box(o)) > 0.05 * nb[2] * nb[3] for o in others):
            chosen = ty
            break
    clip["offset"] = {"x": x, "y": round(max(-0.45, min(0.45, chosen if chosen is not None else first)), 4)}
    clip.setdefault("position", "center")
    tracks.insert(0, {"clips": [clip]})  # its own track on top: it overlaps the greeting in time
    return True


_MONTH_WORDS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november",
                "december", "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec")
_MONTH = r"(?:" + "|".join(sorted(_MONTH_WORDS, key=len, reverse=True)) + r")\.?"
_DAY = r"(?:0?[1-9]|[12]\d|3[01])(?:st|nd|rd|th)?"
_ONLY_MONTH = re.compile(rf"^{_MONTH}$", re.I)
_ONLY_DAY = re.compile(rf"^{_DAY}$", re.I)
_YEAR = r"(?:19[5-9]\d|20[0-3]\d)"  # 1950–2039: a calendar year, not any 4-digit number
_DM = rf"(?:{_DAY}\s*(?:of\s+)?{_MONTH}|{_MONTH}\s*{_DAY})"
_DAY_MONTH = re.compile(rf"^{_DM}$", re.I)
_DAY_MONTH_YEAR = re.compile(rf"^{_DM}\s*,?\s*{_YEAR}$", re.I)
_MONTH_YEAR = re.compile(rf"^{_MONTH}\s*,?\s*{_YEAR}$", re.I)
_ONLY_YEAR = re.compile(rf"^{_YEAR}$")
_TAGS = re.compile(r"<[^>]+>")


def _visible_text(a: dict) -> str | None:
    if a.get("type") in ("text", "title") and isinstance(a.get("text"), str):
        return " ".join(a["text"].split())
    if a.get("type") == "html" and isinstance(a.get("html"), str):
        return " ".join(html_lib.unescape(_TAGS.sub(" ", a["html"])).split())
    return None


def _set_text(a: dict, old: str, new: str) -> None:
    if a.get("type") == "html":
        # Replace the words inside the tags, keep the markup (font, colour …) as it is.
        a["html"] = re.sub(r"(>\s*)" + r"\s+".join(map(re.escape, old.split())) + r"(\s*<)", lambda m: m.group(1) + new + m.group(2),
                           a["html"], count=1) if "<" in a["html"] else new
    else:
        a["text"] = new


def _overlap(a: dict, b: dict) -> bool:
    sa, la, sb, lb = (float(x) if _num(x) else 0.0 for x in (a.get("start"), a.get("length"), b.get("start"), b.get("length")))
    return sa < sb + lb and sb < sa + la


def replace_dates(movie: dict[str, Any]) -> list[str]:
    """Safety net for the custom-date feature (birthday, anniversary, special day): a hard-coded date Claude copied from the
    reference becomes our placeholders, so the user's own date is shown. A month name -> {{birth_month}}; "1 December" /
    "Dec 1st" -> {{birth_date}}; with a year ("12 March 2021", "March 2021") the year -> {{date_year}}. A lone day number ->
    {{birth_day}} and a lone year -> {{date_year}} ONLY when a month / date clip is on screen at the same time (so countdowns
    and other numbers stay). Returns the dates found (for the notes)."""
    tl = movie.get("timeline")
    tracks = tl.get("tracks") if isinstance(tl, dict) else None
    if not isinstance(tracks, list):
        return []
    clips = [c for tr in tracks if isinstance(tr, dict) for c in (tr.get("clips") or [])
             if isinstance(c, dict) and isinstance(c.get("asset"), dict)]
    found: list[str] = []
    months: list[tuple[dict, str]] = []  # month-only clips: a lone day next to one is the day of that date
    dated: list[tuple[dict, str]] = []  # any clip that now shows the date: a lone year next to one is its year
    for c in clips:
        text = _visible_text(c["asset"])
        if not text or "{{" in text:
            continue
        if _DAY_MONTH_YEAR.match(text):
            _set_text(c["asset"], text, "{{birth_date}} {{date_year}}")
            found.append(text)
            dated.append((c, text))
        elif _DAY_MONTH.match(text):
            _set_text(c["asset"], text, "{{birth_date}}")
            found.append(text)
            dated.append((c, text))
        elif _MONTH_YEAR.match(text):
            _set_text(c["asset"], text, "{{birth_month}} {{date_year}}")
            months.append((c, text))
            dated.append((c, text))
        elif _ONLY_MONTH.match(text):
            _set_text(c["asset"], text, "{{birth_month}}")
            months.append((c, text))
            dated.append((c, text))
    for c in clips:
        text = _visible_text(c["asset"])
        if not text:
            continue
        if _ONLY_DAY.match(text):
            month = next((m for m in months if _overlap(c, m[0])), None)
            if month:
                _set_text(c["asset"], text, "{{birth_day}}")
                found.append(f"{text} {month[1]}")
        elif _ONLY_YEAR.match(text):
            near = next((d for d in dated if _overlap(c, d[0])), None)
            if near:
                _set_text(c["asset"], text, "{{date_year}}")
                found.append(f"{near[1]} {text}")
    paired = {f.split(" ", 1)[1] for f in found if " " in f}
    found += [m for _, m in months if m not in paired]
    return found


# ───────────────────────────────────────────────────────────── safety nets on Claude's design
_EDGE = 0.15  # seconds of slack around a cut
GRID_MIN_MATCH = 0.7  # Claude's design must have photos in at least this share of a measured wall's cells, else we build it
STICKER_POP_MAX = 0.35  # share of the canvas: a pop-in photo up to this size over a wall is a sticker, bigger is the wall


def _box_iou(p: tuple[float, ...], q: tuple[float, ...]) -> float:
    inter = _overlap_area(p, q)
    return inter / max(1.0, p[2] * p[3] + q[2] * q[3] - inter)


def _opaque_shape(c: dict[str, Any]) -> bool:
    a = c.get("asset") if isinstance(c.get("asset"), dict) else {}
    if a.get("type") != "shape":
        return False
    fill = a.get("fill") if isinstance(a.get("fill"), dict) else {}
    alpha = (float(fill["opacity"]) if _num(fill.get("opacity")) else 1.0) * (float(c["opacity"]) if _num(c.get("opacity")) else 1.0)
    return alpha >= 0.5


def build_grids(movie: dict[str, Any], measurements: dict[str, Any]) -> int:
    """A measured photo wall (3 x 5 tiles filling up one by one) that Claude did not lay out tile by tile is rebuilt from the
    measurement: one boxed photo per cell at its measured time, fading in, greyscale when the wall is black & white; the
    same cells carry on in a following shot of the same wall. Claude's own photos / opaque shapes inside that shot go (it put
    one big photo and a black panel where the wall was), except one matching a measured pop (a sticker photo landing on
    top). Texts stay. Returns how many wall shots were rebuilt."""
    tracks = (movie.get("timeline") or {}).get("tracks")
    if not isinstance(tracks, list):
        return 0
    shots = [sh for sh in measurements.get("shots") or [] if isinstance(sh, dict) and isinstance(sh.get("grid"), dict)
             and _num(sh.get("start")) and _num(sh.get("end"))]
    if not shots:
        return 0
    photos = min(st.MAX_PHOTO_NUMBER, max(1, photos_used(movie) or len(shots[0]["grid"].get("cells") or [])))
    rebuilt, cell_tracks = 0, {}
    for sh in shots:
        s0, s1 = float(sh["start"]), float(sh["end"])
        cells = [c for c in sh["grid"].get("cells") or [] if isinstance(c, dict) and isinstance(c.get("box"), list)]
        if not cells:
            continue
        inside = [(tr, c) for tr in tracks if isinstance(tr, dict) for c in tr.get("clips") or []
                  if isinstance(c, dict) and _times(c)[0] >= s0 - _EDGE and _times(c)[1] <= s1 + _EDGE]
        boxed = [_clip_box(c) for _, c in inside if _is_photo(c)]
        matched = sum(any(_box_iou(tuple(cell["box"]), b) > 0.5 for b in boxed) for cell in cells)
        if matched >= GRID_MIN_MATCH * len(cells):
            continue
        # a measured pop the size of a sticker (a cut-out photo landing on the wall) may stay; bigger "pops" are the wall
        # itself changing (turning to colour) and a photo there would cover it
        pops = [tuple(p["box"]) for p in sh.get("pops") or [] if isinstance(p, dict) and isinstance(p.get("box"), list)
                and p["box"][2] * p["box"][3] <= STICKER_POP_MAX * CANVAS[0] * CANVAS[1]]
        for tr, c in inside:
            cb = _clip_box(c)
            keep = (any(_box_iou(cb, p) > 0.4 for p in pops) and _times(c)[1] - _times(c)[0] >= 0.2
                    and cb[2] * cb[3] <= STICKER_POP_MAX * CANVAS[0] * CANVAS[1])
            if (_is_photo(c) or _opaque_shape(c)) and not keep:
                tr["clips"].remove(c)
        mono = bool(sh["grid"].get("mono"))
        for i, cell in enumerate(cells):
            t0 = s0 + (float(cell["t_in_shot"]) if _num(cell.get("t_in_shot")) else 0.0)
            clip: dict[str, Any] = {"asset": {"type": "image", "src": "{{photo_%d}}" % (i % photos + 1)},
                                    "start": round(t0, 3), "length": round(max(0.1, s1 - t0), 3), "fit": "cover",
                                    **box(*cell["box"])}
            if mono:
                clip["filter"] = "greyscale"
            if cell.get("fade") and t0 > s0 + 0.05:
                clip["transition"] = {"in": "fade"}
            cell_tracks.setdefault(i, []).append(clip)  # one track per cell: its clips follow each other in time
        rebuilt += 1
    for i in sorted(cell_tracks):
        tracks.append({"clips": cell_tracks[i]})  # last tracks are drawn at the bottom, under texts and stickers
    tracks[:] = [t for t in tracks if not isinstance(t, dict) or t.get("clips")]
    return rebuilt


def _move_to(c: dict[str, Any], cx: float, cy: float) -> None:
    """Moves a clip so its centre is at (cx, cy) canvas px, keeping its size."""
    _, _, w, h = _clip_box(c)
    fields = box(cx - w / 2, cy - h / 2, w, h)
    c["position"], c["offset"] = fields["position"], fields["offset"]


def place_wall_texts(movie: dict[str, Any], measurements: dict[str, Any]) -> int:
    """Texts over a measured photo wall go where the reference has them. Claude guesses positions from the pictures (it put
    the title 200 px too high and in grey); its text lines in that shot are matched to the measured lines in reading order,
    moved onto them and given the measured ink colour (fit_text then sizes them to the box). A {{name}} line sits just
    under the last measured line. Returns how many texts were moved."""
    clips = [c for tr in (movie.get("timeline") or {}).get("tracks") or [] if isinstance(tr, dict)
             for c in tr.get("clips") or [] if isinstance(c, dict) and isinstance(c.get("asset"), dict)
             and c["asset"].get("type") in ("text", "title") and isinstance(c["asset"].get("text"), str)]
    moved = 0
    for sh in measurements.get("shots") or []:
        lines = [t for t in (sh.get("texts") or []) if isinstance(t, dict) and isinstance(t.get("box"), list)] \
            if isinstance(sh, dict) and _num(sh.get("start")) and _num(sh.get("end")) else []
        if not lines:
            continue
        s0, s1 = float(sh["start"]), float(sh["end"])
        here = [c for c in clips if _times(c)[0] < s1 - _EDGE and s0 < _times(c)[1] - _EDGE]
        if not here and (sh.get("grid") or {}).get("continues_from_shot"):
            # the same wall carries on (turning to colour): its title stays on screen too
            here = [c for c in clips if abs(_times(c)[1] - s0) <= _EDGE]
            for c in here:
                c["length"] = round(s1 - _times(c)[0], 3)
                if isinstance(c.get("transition"), dict):
                    c["transition"].pop("out", None)
            moved += len(here)
            continue
        names = [c for c in here if "{{name}}" in c["asset"]["text"].replace(" ", "")]
        words = sorted((c for c in here if c not in names), key=lambda c: _clip_box(c)[1] + _clip_box(c)[3] / 2)
        if not words:
            continue
        for c, line in zip(words, sorted(lines, key=lambda t: t["box"][1])):
            bx, by, bw, bh = line["box"]
            _move_to(c, bx + bw / 2, by + bh / 2)
            if isinstance(c["asset"].get("font"), dict) and isinstance(line.get("color"), str):
                c["asset"]["font"]["color"] = line["color"]
            moved += 1
        last = max(lines, key=lambda t: t["box"][1] + t["box"][3])["box"]
        first_colour = sorted(lines, key=lambda t: t["box"][1])[0].get("color")
        for c in names:
            if isinstance(c["asset"].get("font"), dict) and isinstance(first_colour, str):
                c["asset"]["font"]["color"] = first_colour
            _, _, _, h = _clip_box(c)
            _move_to(c, CANVAS[0] / 2, last[1] + last[3] + 24 + h / 2)
            moved += 1
    return moved


def add_stickers(movie: dict[str, Any], measurements: dict[str, Any]) -> int:
    """A measured sticker overlay (a heart cut out of the reference) that Claude did not use is added as an image on the top
    track, and a stand-in shape Claude drew there (a white circle for the heart) is removed. Returns how many were added."""
    tracks = (movie.get("timeline") or {}).get("tracks")
    if not isinstance(tracks, list):
        return 0
    used = json.dumps(movie)
    added = 0
    for o in measurements.get("overlays") or []:
        url = o.get("sticker") if isinstance(o, dict) else None
        if not (isinstance(url, str) and url.startswith("https://") and isinstance(o.get("box"), list)
                and _num(o.get("start")) and _num(o.get("end"))) or url in used:
            continue
        o0, o1, ob = float(o["start"]), float(o["end"]), tuple(o["box"])

        def stand_in(c: Any) -> bool:
            if not (isinstance(c, dict) and (c.get("asset") or {}).get("type") == "shape"):
                return False
            cb = _clip_box(c)
            return (_times(c)[0] < o1 and o0 < _times(c)[1] and cb[2] * cb[3] <= 4 * ob[2] * ob[3]
                    and _overlap_area(cb, ob) >= 0.3 * min(cb[2] * cb[3], ob[2] * ob[3]))

        for tr in tracks:
            if isinstance(tr, dict):
                tr["clips"] = [c for c in tr.get("clips") or [] if not stand_in(c)]
        tracks.insert(0, {"clips": [{"asset": {"type": "image", "src": url}, "start": round(o0, 3),
                                     "length": round(o1 - o0, 3), "fit": "contain", **box(*o["box"])}]})
        added += 1
    tracks[:] = [t for t in tracks if not isinstance(t, dict) or t.get("clips")]
    return added


# ───────────────────────────────────────────────────────────── effects (overlay graphics) Claude asks for by name
FX_FRAMES = ("film_strip", "heart_frame", "polaroid")
MAX_EFFECTS = 30


def _first_picture_track(tracks: list) -> int:
    """Index of the first track with anything but text on it: frames go there, so texts stay on top of them."""
    for i, tr in enumerate(tracks):
        if isinstance(tr, dict) and any(isinstance(c, dict) and (c.get("asset") or {}).get("type") not in ("text", "title", "html")
                                        for c in tr.get("clips") or []):
            return i
    return len(tracks)


def _transition(fx: dict[str, Any], default: str | None) -> dict[str, str] | None:
    out = {k: fx[k] for k in ("in", "out") if isinstance(fx.get(k), str) and fx[k] in TRANSITIONS and fx[k] != "none"}
    if "in" not in out and default and "in" not in fx:
        out["in"] = default
    return out or None


def _photo_no(v: Any) -> int | None:
    n = int(v) if _num(v) else int(m.group(1)) if isinstance(v, str) and (m := re.search(r"(\d+)", v)) else None
    return n if n and 1 <= n <= st.MAX_PHOTO_NUMBER else None


def expand_effects(movie: dict[str, Any], effects: Any, *, end: float | None = None) -> int:
    """Claude's "effects" list -> clips. Frames ("film_strip", "heart_frame", "polaroid"): the graphic on one track and the
    user photo(s) boxed EXACTLY in its window(s) on the tracks under it, so the photo shows only through the window.
    "light_leak": a full-screen soft glow over everything. Returns how many effects were added."""
    tracks = (movie.get("timeline") or {}).get("tracks")
    if not isinstance(tracks, list) or not isinstance(effects, list):
        return 0
    end = end or st.timeline_length(movie) or 15.0
    added = 0
    for fx in effects[:MAX_EFFECTS]:
        if not isinstance(fx, dict) or not _num(fx.get("start")):
            continue
        kind = str(fx.get("fx") or fx.get("type") or "")
        s0 = round(max(0.0, min(float(fx["start"]), end - 0.1)), 3)
        length = round(max(0.1, min(float(fx["length"]) if _num(fx.get("length")) else end - s0, end - s0)), 3)
        if kind == "light_leak":
            side = fx.get("side") if fx.get("side") in overlays.LEAK_SIDES else "all"
            colour = fx["color"] if fx.get("color") in overlays.LEAK_COLOURS else overlays.nearest_colour(fx.get("color"))
            clip: dict[str, Any] = {
                "asset": {"type": "image", "src": overlays.url(overlays.name_of("light_leak", side=side, colour=colour))},
                "start": s0, "length": length, "fit": "cover",
                "opacity": round(min(1.0, max(0.15, float(fx["opacity"]) if _num(fx.get("opacity")) else 0.7)), 2)}
            if (tr := _transition(fx, "fade" if length >= 0.8 else None)):
                clip["transition"] = tr
            tracks.insert(0, {"clips": [clip]})
            added += 1
            continue
        b = fx.get("box")
        if kind not in FX_FRAMES or not (isinstance(b, list) and len(b) == 4 and all(_num(v) for v in b) and b[2] > 20):
            continue
        spec = overlays.FRAMES[kind]
        # the graphic keeps its own shape: same width and centre as the box Claude gave, height from the graphic
        x, y, w = float(b[0]), float(b[1]), float(b[2])
        h = w / spec["aspect"]
        y = y + float(b[3]) / 2 - h / 2 if _num(b[3]) and b[3] > 0 else y
        trans = _transition(fx, "fade")
        frame = {"asset": {"type": "image", "src": overlays.url(overlays.name_of(kind))}, "start": s0, "length": length,
                 "fit": "contain", **box(x, y, w, h)}
        if trans:
            frame["transition"] = trans
        windows = spec.get("windows") or [spec["window"]]
        if kind == "film_strip":
            wanted = [p for p in fx.get("photos") or [] if isinstance(p, dict)][:len(windows)]
        else:
            wanted = [{"photo": fx.get("photo"), "start": s0}]
        photo_tracks = []
        for (wx, wy, ww, wh), p in zip(windows, wanted):
            n = _photo_no(p.get("photo", p.get("n")))
            if not n:
                continue
            p0 = round(min(max(s0, float(p["start"]) if _num(p.get("start")) else s0), s0 + length - 0.1), 3)
            photo = {"asset": {"type": "image", "src": "{{photo_%d}}" % n}, "start": p0, "length": round(s0 + length - p0, 3),
                     "fit": "cover", **box(x + wx * w, y + wy * h, ww * w, wh * h)}
            pt = _transition(p, "fadeFast") if kind == "film_strip" else trans
            if pt:
                photo["transition"] = pt
            photo_tracks.append({"clips": [photo]})
        at = _first_picture_track(tracks)
        tracks[at:at] = [{"clips": [frame]}, *photo_tracks]  # the frame first = drawn above its photos
        added += 1
    return added


def _usable_end(movie: dict[str, Any], measurements: dict[str, Any]) -> float:
    u = measurements.get("usable_duration")
    return float(u) if _num(u) and u > 0 else (st.timeline_length(movie) or 15.0)


PULSE_MIN_OPACITY, PULSE_MAX_OPACITY = 0.35, 0.85


def add_pulses(movie: dict[str, Any], measurements: dict[str, Any]) -> int:
    """The measured beat flashes (a burst of light on every beat) as short light-leak clips on the top track, in the
    measured colour, side and strength. Skipped where the design already has a light leak at that time. Returns how many."""
    tracks = (movie.get("timeline") or {}).get("tracks")
    flashes = [f for f in measurements.get("beat_flashes") or [] if isinstance(f, dict) and _num(f.get("t"))]
    if not isinstance(tracks, list) or not flashes:
        return 0
    end = st.timeline_length(movie) or 15.0
    leaks = [_times(c) for tr in tracks if isinstance(tr, dict) for c in tr.get("clips") or []
             if isinstance(c, dict)
             and str(overlays.is_overlay_url((c.get("asset") or {}).get("src")) or "").startswith("leak_")]
    clips: list[dict[str, Any]] = []
    for f in sorted(flashes, key=lambda f: f["t"]):
        t0 = max(0.0, float(f["t"]) - 0.03)
        if t0 >= end - 0.1 or any(a - 0.1 <= t0 <= b for a, b in leaks):
            continue
        length = max(0.25, (float(f["length"]) if _num(f.get("length")) else 0.2) + 0.1)
        if clips and _times(clips[-1])[1] > t0:  # one track: no overlaps
            clips[-1]["length"] = round(max(0.1, t0 - clips[-1]["start"]), 3)
        strength = float(f["strength"]) if _num(f.get("strength")) else 0.4
        name = overlays.name_of("light_leak", side=f.get("side") or "all", colour=overlays.nearest_colour(f.get("color")))
        clips.append({"asset": {"type": "image", "src": overlays.url(name)}, "start": round(t0, 3),
                      "length": round(min(length, end - t0), 3), "fit": "cover",
                      # no fade: a fade takes longer than the flash itself
                      "opacity": round(min(PULSE_MAX_OPACITY, max(PULSE_MIN_OPACITY, 0.3 + 0.9 * strength)), 2)})
    if clips:
        tracks.insert(0, {"clips": clips})
    return len(clips)


def _clip_box(clip: dict[str, Any]) -> tuple[float, float, float, float]:
    """[left, top, width, height] in canvas px of a clip (centre position + offset; no size = the whole canvas)."""
    cw, ch = CANVAS
    a = clip.get("asset") if isinstance(clip.get("asset"), dict) else {}
    w = clip.get("width") if _num(clip.get("width")) else a.get("width")
    h = clip.get("height") if _num(clip.get("height")) else a.get("height")
    w, h = (float(w) if _num(w) else float(cw)), (float(h) if _num(h) else float(ch))
    off = clip.get("offset") if isinstance(clip.get("offset"), dict) else {}
    x = float(off["x"]) if _num(off.get("x")) else 0.0
    y = float(off["y"]) if _num(off.get("y")) else 0.0
    cx, cy = cw / 2 + x * cw, ch / 2 - y * ch
    return cx - w / 2, cy - h / 2, w, h


def _overlap_area(p: tuple[float, ...], q: tuple[float, ...]) -> float:
    w = min(p[0] + p[2], q[0] + q[2]) - max(p[0], q[0])
    h = min(p[1] + p[3], q[1] + q[3]) - max(p[1], q[1])
    return max(0.0, w) * max(0.0, h)


def _times(clip: dict[str, Any]) -> tuple[float, float]:
    s = float(clip["start"]) if _num(clip.get("start")) else 0.0
    return s, s + (float(clip["length"]) if _num(clip.get("length")) else 0.0)


def _is_photo(clip: dict[str, Any]) -> bool:
    a = clip.get("asset") if isinstance(clip.get("asset"), dict) else {}
    return a.get("type") == "image" and str(a.get("src", "")).replace(" ", "").startswith("{{photo_")


def keep_in_shots(movie: dict[str, Any], measurements: dict[str, Any]) -> int:
    """A text / shape that runs past the cut ending its shot is cut there, unless a measured overlay stays across that cut
    (a real title over several photos). Claude stretched a call-screen date over the photos that followed it. Lines with the
    person's name are left alone (the app adds those on purpose). Returns how many clips were shortened."""
    shots = [s for s in measurements.get("shots") or [] if isinstance(s, dict) and _num(s.get("end"))]
    # only real scene changes: a boundary into a shot marked "same_scene" is a blink on the same screen
    cuts = sorted(float(s["end"]) for s, nxt in zip(shots, shots[1:]) if not nxt.get("same_scene"))
    if not cuts:
        return 0
    overlays = [(float(o["start"]), float(o["end"])) for o in measurements.get("overlays") or []
                if isinstance(o, dict) and _num(o.get("start")) and _num(o.get("end"))]
    changed = 0
    for tr in (movie.get("timeline") or {}).get("tracks") or []:
        for c in (tr.get("clips") if isinstance(tr, dict) else None) or []:
            a = c.get("asset") if isinstance(c, dict) else None
            if not isinstance(a, dict) or a.get("type") not in ("text", "title", "html", "shape"):
                continue
            body = json.dumps(a).replace(" ", "")
            if "{{name}}" in body or "{{sender}}" in body:
                continue
            s0, s1 = _times(c)
            cut = next((t for t in cuts if s0 < t - _EDGE and s1 > t + _EDGE), None)
            if cut is None or any(o0 <= cut - _EDGE and o1 >= cut + _EDGE for o0, o1 in overlays):
                continue
            c["length"] = round(cut - s0, 3)
            if isinstance(c.get("transition"), dict):
                c["transition"].pop("out", None)
            changed += 1
    return changed


def shapes_under_photos(movie: dict[str, Any]) -> int:
    """A shape drawn over most of a user photo hides it (Claude put a yellow panel on the photo's own track, after it, which
    Shotstack draws on top). Such shapes move to their own track just BELOW the photo. Returns how many moved."""
    tracks = (movie.get("timeline") or {}).get("tracks")
    if not isinstance(tracks, list):
        return 0
    photos = [(i, c) for i, tr in enumerate(tracks) if isinstance(tr, dict)
              for c in tr.get("clips") or [] if isinstance(c, dict) and _is_photo(c)]
    moves: dict[int, list[dict]] = {}
    for i, tr in enumerate(tracks):
        if not isinstance(tr, dict):
            continue
        for c in list(tr.get("clips") or []):
            a = c.get("asset") if isinstance(c, dict) else None
            if not isinstance(a, dict) or a.get("type") != "shape":
                continue
            fill = a.get("fill") if isinstance(a.get("fill"), dict) else {}
            alpha = (float(fill["opacity"]) if _num(fill.get("opacity")) else 1.0) * \
                (float(c["opacity"]) if _num(c.get("opacity")) else 1.0)
            if alpha < 0.5:
                continue  # a see-through tint over a photo is a real design choice
            s0, s1 = _times(c)
            box = _clip_box(c)
            under = []
            for j, ph in photos:
                p0, p1 = _times(ph)
                pb = _clip_box(ph)
                if j >= i and p0 < s1 - 0.05 and s0 < p1 - 0.05 and _overlap_area(box, pb) >= 0.5 * pb[2] * pb[3]:
                    under.append(j)
            if under:
                tr["clips"].remove(c)
                moves.setdefault(max(under), []).append(c)
    for j in sorted(moves, reverse=True):
        tracks.insert(j + 1, {"clips": moves[j]})
    tracks[:] = [t for t in tracks if not isinstance(t, dict) or t.get("clips")]
    return sum(len(v) for v in moves.values())


_SAMPLES = {"name": "Priya", "sender": "Rahul", "fun_fact": "loves chai", "occasion": "Birthday",
            "birth_day": "1", "birth_month": "December", "birth_date": "1 December", "date_year": "2021"}
_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]")
FIT_MIN_CHANGE = 0.1   # sizes within 10% of the measured fit are left as Claude wrote them


def _layout_at(measurements: dict[str, Any], t: float) -> list[list[float]]:
    """Measured layout boxes of the shot on screen at time t (plain screens only)."""
    for sh in measurements.get("shots") or []:
        if isinstance(sh, dict) and _num(sh.get("start")) and _num(sh.get("end")) and sh["start"] - 0.05 <= t < sh["end"]:
            boxes = [*(sh.get("layout") or []), *(sh.get("texts") or [])]  # texts = measured lines over a photo wall
            return [b["box"] for b in boxes if isinstance(b, dict) and isinstance(b.get("box"), list) and "panel" not in b]
    return []


def fit_text(movie: dict[str, Any], measurements: dict[str, Any]) -> int:
    """Claude guesses font sizes (it set every size equal to the box height, so a 156 px tall word got a 156 px font and
    texts came out small). A text clip that sits on a measured layout box gets the size whose letters fill that box,
    measured with the real font file, and its asset box is centred on the measured one. Returns how many were resized."""
    changed = 0
    for tr in (movie.get("timeline") or {}).get("tracks") or []:
        for c in (tr.get("clips") if isinstance(tr, dict) else None) or []:
            a = c.get("asset") if isinstance(c, dict) else None
            font = a.get("font") if isinstance(a, dict) and a.get("type") in ("text", "title") else None
            if not isinstance(font, dict) or not isinstance(a.get("text"), str):
                continue
            boxes = _layout_at(measurements, _times(c)[0])
            if not boxes:
                continue
            cb = _clip_box(c)
            cx, cy = cb[0] + cb[2] / 2, cb[1] + cb[3] / 2
            near = [b for b in boxes if b[0] - 40 <= cx <= b[0] + b[2] + 40 and b[1] - 40 <= cy <= b[1] + b[3] + 40
                    and b[3] <= max(cb[3] * 2.5, 60)]  # a line about as tall as the text, not a bigger element around it
            if not near:
                continue
            target = max(near, key=lambda b: _overlap_area(cb, tuple(b)) - abs(b[1] + b[3] / 2 - cy))
            text = _EMOJI.sub("", st.MARKER.sub(lambda m: _SAMPLES.get(m.group(1), m.group(1)), a["text"])).strip()
            probe = fonts.measuring_font(str(font.get("family") or ""), 200)
            if not text or probe is None:
                continue
            x0, y0, x1, y1 = probe.getbbox(text)
            if x1 - x0 <= 0 or y1 - y0 <= 0:
                continue
            size = 200 * min(target[3] / (y1 - y0), target[2] / (x1 - x0))
            old = float(font["size"]) if _num(font.get("size")) else 0.0
            if old and abs(size - old) / old < FIT_MIN_CHANGE:
                continue
            font["size"] = round(size)
            ink_w = (x1 - x0) * size / 200
            w = min(CANVAS[0], round(max(target[2], ink_w) + 80))
            h = round(size * 1.45)
            a["width"], a["height"] = w, h
            fields = box(target[0] + target[2] / 2 - w / 2, target[1] + target[3] / 2 - h / 2, w, h)
            c["position"], c["offset"] = fields["position"], fields["offset"]
            changed += 1
    return changed


def add_flashes(movie: dict[str, Any], measurements: dict[str, Any]) -> int:
    """A measured flash (a burst of light at a cut) that Claude left out is added: a full-screen shape in the flash colour on the
    top track, fading in and out. Returns how many were added."""
    tracks = (movie.get("timeline") or {}).get("tracks")
    if not isinstance(tracks, list):
        return 0
    added = 0
    for sh in measurements.get("shots") or []:
        f = sh.get("flash_out") if isinstance(sh, dict) else None
        if not isinstance(f, dict) or not (_num(f.get("from")) and _num(f.get("to"))):
            continue
        f0, f1 = float(f["from"]), max(float(f["to"]), float(f["from"]) + 0.2)
        has = any(isinstance(c, dict) and (c.get("asset") or {}).get("type") == "shape"
                  and _clip_box(c)[2] >= 900 and _clip_box(c)[3] >= 1700
                  and _times(c)[0] < f1 and f0 < _times(c)[1] and _times(c)[1] - _times(c)[0] < 1.0
                  for tr in tracks if isinstance(tr, dict) for c in tr.get("clips") or [])
        if has:
            continue
        cw, ch = CANVAS
        tracks.insert(0, {"clips": [{
            "asset": {"type": "shape", "shape": "rectangle", "width": cw, "height": ch,
                      "fill": {"color": f.get("color") or "#FFFFFF", "opacity": 1},
                      "rectangle": {"width": cw, "height": ch, "cornerRadius": 0}},
            # no fade: a fade takes longer than the flash itself, so it would never be seen
            "start": round(f0, 3), "length": round(max(f1 - f0, 0.25), 3), "opacity": 0.9}]})
        added += 1
    return added


def text_room(movie: dict[str, Any]) -> int:
    """Shotstack SHRINKS a text to fit its box, so a 36 px word in a 140 px wide box came out tiny. Every text box is made
    at least as big as its letters (measured with the real font), keeping its centre. Returns how many boxes grew."""
    grown = 0
    for tr in (movie.get("timeline") or {}).get("tracks") or []:
        for c in (tr.get("clips") if isinstance(tr, dict) else None) or []:
            a = c.get("asset") if isinstance(c, dict) else None
            font = a.get("font") if isinstance(a, dict) and a.get("type") in ("text", "title") else None
            if not isinstance(font, dict) or not _num(font.get("size")) or not isinstance(a.get("text"), str):
                continue
            size = float(font["size"])
            text = _EMOJI.sub("", st.MARKER.sub(lambda m: _SAMPLES.get(m.group(1), m.group(1)), a["text"])).strip()
            probe = fonts.measuring_font(str(font.get("family") or ""), max(1, round(size)))
            if not text or probe is None:
                continue
            widest = max((probe.getbbox(line)[2] - probe.getbbox(line)[0]) for line in text.split("\n") if line) if text else 0
            lines = max(1, text.count("\n") + 1)
            need_w, need_h = min(CANVAS[0], round(widest * 1.1 + 30)), round(size * 1.35 * lines)
            w = float(a["width"]) if _num(a.get("width")) else 0.0
            h = float(a["height"]) if _num(a.get("height")) else 0.0
            if (w and w >= need_w) and (h and h >= need_h):
                continue
            cb = _clip_box(c)
            cx, cy = cb[0] + cb[2] / 2, cb[1] + cb[3] / 2
            nw, nh = max(w, need_w), max(h, need_h)
            a["width"], a["height"] = round(nw), round(nh)
            fields = box(min(max(0.0, cx - nw / 2), CANVAS[0] - nw), cy - nh / 2, nw, nh)
            c["position"], c["offset"] = fields["position"], fields["offset"]
            grown += 1
    return grown


def drop_duplicates(movie: dict[str, Any]) -> int:
    """Claude rebuilt the same screen twice for a "same scene" blink: the same text / shape at the same place and time, drawn
    twice (a doubled "slide to answer"). The shorter copy goes. Returns how many were removed."""
    tracks = (movie.get("timeline") or {}).get("tracks") or []
    items = [(tr, c) for tr in tracks if isinstance(tr, dict) for c in tr.get("clips") or []
             if isinstance(c, dict) and isinstance(c.get("asset"), dict) and c["asset"].get("type") in ("text", "title", "shape", "html")]

    def key(c):
        a = c["asset"]
        if a.get("type") == "shape":  # same colour and size too: a flash over a screen of the same size is not a copy
            fill = a.get("fill") if isinstance(a.get("fill"), dict) else {}
            w, h = _clip_box(c)[2:]
            return ("shape", a.get("shape"), str(fill.get("color")).upper(), round(w / 20), round(h / 20))
        return (a.get("type"), a.get("text") or a.get("html"))

    gone: set[int] = set()
    for i, (_, c) in enumerate(items):
        for j in range(i + 1, len(items)):
            d = items[j][1]
            if id(c) in gone or id(d) in gone or key(c) != key(d):
                continue
            (c0, c1), (d0, d1) = _times(c), _times(d)
            if not (c0 < d1 - 0.05 and d0 < c1 - 0.05):
                continue
            cb, db = _clip_box(c), _clip_box(d)
            if _overlap_area(cb, db) < 0.4 * min(cb[2] * cb[3], db[2] * db[3]):
                continue
            gone.add(id(d) if (d1 - d0) <= (c1 - c0) else id(c))
    for tr in tracks:
        if isinstance(tr, dict):
            tr["clips"] = [c for c in tr.get("clips") or [] if id(c) not in gone]
    tracks[:] = [t for t in tracks if not isinstance(t, dict) or t.get("clips")]
    return len(gone)


def gaps(movie: dict[str, Any], measurements: dict[str, Any]) -> list[str]:
    """What the design still leaves out, in words Claude can act on: measured layout elements with nothing of the design on
    them, and longer photo shots that have no text at all (the reference had many small texts over its photo)."""
    clips = [c for tr in (movie.get("timeline") or {}).get("tracks") or [] if isinstance(tr, dict)
             for c in tr.get("clips") or [] if isinstance(c, dict) and isinstance(c.get("asset"), dict)]
    out: list[str] = []
    for sh in measurements.get("shots") or []:
        if not isinstance(sh, dict) or sh.get("promo") or not (_num(sh.get("start")) and _num(sh.get("end"))):
            continue
        s0, s1 = float(sh["start"]), float(sh["end"])
        here = [c for c in clips if _times(c)[0] < s1 - 0.05 and s0 < _times(c)[1] - 0.05
                and c["asset"].get("type") != "audio" and not _is_photo(c)]
        for b in sh.get("layout") or []:
            box_ = b.get("box") if isinstance(b, dict) else None
            if not isinstance(box_, list) or box_[3] < 20 or box_[1] > 1780:  # tiny marks and the creator handle
                continue
            bx, by = box_[0] + box_[2] / 2, box_[1] + box_[3] / 2
            if not any(cb[0] - 20 <= bx <= cb[0] + cb[2] + 20 and cb[1] - 20 <= by <= cb[1] + cb[3] + 20
                       for cb in (_clip_box(c) for c in here if not (_clip_box(c)[2] >= 1000 and _clip_box(c)[3] >= 1800))):
                out.append(f"shot {sh['n']} ({s0:.2f}-{s1:.2f} s): the measured element at box {box_} (colour {b.get('color')}) "
                           f"has nothing on it. Look at frame_shot{sh['n']}.jpg and rebuild it (text, button, icon or pill).")
        texts = [c for c in here if c["asset"].get("type") in ("text", "title", "html")]
        # only in a video where text WAS measured somewhere (small texts over a photo are often not measured on their
        # own): a reference without any text must not be pushed to invent captions (2026-12-07)
        if not sh.get("layout") and s1 - s0 >= 2.0 and not texts and _video_has_text(measurements):
            out.append(f"shot {sh['n']} ({s0:.2f}-{s1:.2f} s) has no text at all. Look at frame_shot{sh['n']}.jpg: if it shows "
                       "text or stickers over the photo, copy every one (repeated words count: add each one where it is, "
                       "popping in at different times); if it shows none, leave the shot without text.")
    return out[:20]


def _video_has_text(measurements: dict[str, Any]) -> bool:
    shots = [sh for sh in measurements.get("shots") or [] if isinstance(sh, dict)]
    return any(sh.get("texts") or any(isinstance(b, dict) and "box" in b and "panel" not in b for b in sh.get("layout") or [])
               for sh in shots) or any(isinstance(o, dict) and not o.get("sticker") for o in measurements.get("overlays") or [])


def review_messages(first: list[dict[str, Any]], reply_text: str, missing: list[str]) -> list[dict[str, Any]]:
    """A second turn: Claude's own reply plus the list of what it left out, asking for the full corrected JSON."""
    ask = ("CHECK YOUR TEMPLATE AGAINST THE PICTURES. These parts of the reference are missing from your template:\n- "
           + "\n- ".join(missing)
           + "\n\nAdd them (same rules as before: boxes from the measurements, texts in their own shots, shapes below "
             "photos and texts). Keep everything that was right. Reply with the FULL JSON object again, same keys.")
    return [*first, {"role": "assistant", "content": reply_text}, {"role": "user", "content": ask}]


def build(reply_text: str, *, measurements: dict[str, Any], bpm: float | None) -> Design:
    """Claude's reply -> breakdown, form and a tidied, validated template."""
    data = parse(reply_text)
    movie = data.get("template")
    walls = stickers = 0
    effects = pulses = 0
    if isinstance(movie, dict):
        movie = expand_persistent(tidy(movie), data.get("persistent_clips", data.get("persistent_elements")))
        # before the form: the photo count follows the template (frames hold user photos too)
        effects = expand_effects(movie, data.get("effects"), end=_usable_end(movie, measurements))
        walls = build_grids(movie, measurements)
        stickers = add_stickers(movie, measurements)
        pulses = add_pulses(movie, measurements)
    breakdown = data.get("breakdown") if isinstance(data.get("breakdown"), dict) else {}
    form = normalise_form(data.get("form"), measurements=measurements, movie=movie, bpm=bpm)
    if not isinstance(movie, dict):
        return Design(breakdown=breakdown, form=form, movie=None, errors=["Claude did not return a template."])
    n = form["photos_max"]
    notes = breakdown["notes"] = breakdown.get("notes") if isinstance(breakdown.get("notes"), list) else []
    st.heal(movie)  # clip settings Claude wrote inside a media asset ("fit" in an image) -> on the clip, where Shotstack wants them
    if walls:
        notes.append(f"{walls} photo wall shot(s) were rebuilt tile by tile from the measurements (Claude had not laid them out).")
    if stickers:
        notes.append(f"{stickers} sticker(s) (e.g. a heart) cut out of the reference were added as images.")
    if effects:
        notes.append(f"{effects} effect(s) (film strip, photo frames, light leaks) were built from Geetzy's own graphics.")
    if pulses:
        notes.append(f"{pulses} measured beat flash(es) were added as short light leaks.")
    if (k := keep_in_shots(movie, measurements)):
        notes.append(f"{k} text/shape clip(s) ran past the end of their shot and were cut at that shot's end.")
    if (k := shapes_under_photos(movie)):
        notes.append(f"{k} shape(s) covered a photo and were moved behind it.")
    tl = movie.get("timeline") if isinstance(movie.get("timeline"), dict) else {}
    tl.pop("fonts", None)  # Claude's own font links are guesses (several were dead or made up): only our library is used
    fonts.normalise_families(movie)
    if (k := place_wall_texts(movie, measurements)):
        notes.append(f"{k} text(s) over the photo wall were moved to their measured place and colour.")
    if (k := fit_text(movie, measurements)):
        notes.append(f"{k} text(s) were resized to fill the measured boxes (measured with the real font).")
    if (k := add_flashes(movie, measurements)):
        notes.append(f"{k} measured flash(es) between shots were added as a quick full-screen light.")
    if (k := drop_duplicates(movie)):
        notes.append(f"{k} duplicate clip(s) (the same text / shape twice at the same place and time) were removed.")
    if (k := text_room(movie)):
        notes.append(f"{k} text box(es) were too small for their words (Shotstack would shrink the text) and were enlarged.")
    dates = replace_dates(movie)  # before the name line: a date is never "the greeting"
    notes += [f"Date found: {d}. It is now the user's own date ({{{{birth_day}}}} / {{{{birth_month}}}} / {{{{date_year}}}}); the app "
              "asks for it. Choose what the date is (birthday, anniversary, special day) in the template form." for d in dates]
    shots = [sh for sh in measurements.get("shots") or [] if isinstance(sh, dict) and not sh.get("promo") and _num(sh.get("start"))]
    if not has_name(movie) and add_name_line(movie, last_shot_start=float(shots[-1]["start"]) if shots else None):
        notes.append("Claude put no {{name}} text on screen, so a {{name}} line was added (near the main greeting, or over "
                     "the final shot when the video has no text). Move or delete it in the template form if you like.")
    fonts.add_links(movie)  # Claude writes only family names; the checked font files come from our library
    errors = st.validate(movie, photos_min=n, photos_max=n)
    return Design(breakdown=breakdown, form=form, movie=movie, errors=errors)
