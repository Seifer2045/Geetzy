"""Geetzy app screens recreated in HTML (dp units, same tokens / icons / copy as mobile/src) for the Play Store screenshots.
Every function returns an HTML string. W, H = the screen size in dp (phone 392x850, 7" tablet 600x960, 10" tablet 800x1280)."""

GRAD = "linear-gradient(90deg,#FF4D8D,#C04CF0 55%,#7C5CFF)"
GRAD_D = "linear-gradient(135deg,#FF4D8D,#C04CF0 50%,#7C5CFF)"
HERO = "linear-gradient(120deg,#FF4D8D,#B44CF0 55%,#6D4CFF)"

ICONS = {
    "back": '<path d="M15 18l-6-6 6-6"/>',
    "arrowRight": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "close": '<path d="M7 7l10 10M17 7L7 17"/>',
    "home": '<path d="M3 10.5L12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"/>',
    "explore": '<circle cx="12" cy="12" r="9"/><path d="M15.5 8.5l-2 5-5 2 2-5z"/>',
    "library": '<rect x="3" y="7" width="18" height="14" rx="3"/><path d="M7 3h10M10.5 11.5v5l4-2.5z"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>',
    "bell": '<path d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9M10.3 21a1.94 1.94 0 0 0 3.4 0"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>',
    "heart": '<path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/>',
    "share": '<path d="M4 12v7a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-7M16 6l-4-4-4 4M12 2v14"/>',
    "download": '<path d="M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2M7 10l5 5 5-5M12 15V3"/>',
    "music": '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "image": '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="10" r="2"/><path d="M21 16l-5-5-8 8"/>',
    "sparkle": '<path d="M12 3l1.8 4.7 4.7 1.8-4.7 1.8L12 16l-1.8-4.7-4.7-1.8 4.7-1.8z"/>',
    "star": '<path d="M12 3l2.6 5.6 6 .7-4.5 4.1 1.2 6L12 16.5 6.7 19.4l1.2-6L3.4 9.3l6-.7z"/>',
    "bolt": '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
    "flame": '<path d="M12 12c2-2.96 0-7-1-8 0 3.04-1.77 4.74-3 6-1.23 1.26-2 3.24-2 5a6 6 0 1 0 12 0c0-1.53-1.06-3.94-2-5-1.79 3-2.79 3-4 2z"/>',
    "cake": '<path d="M4 21h16M5 21v-7a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v7M5 16c2 1.5 4 1.5 7 0s5-1.5 7 0M12 12V8M12 5.5c.8-.8.8-1.7 0-2.5-.8.8-.8 1.7 0 2.5z"/>',
    "film": '<rect x="2" y="6" width="20" height="12" rx="2"/><path d="M7 10v4M17 10v4M10 12h4"/>',
    "smile": '<circle cx="12" cy="12" r="9"/><path d="M8 14s1.5 2 4 2 4-2 4-2M9 9h.01M15 9h.01"/>',
    "volume": '<path d="M11 5L6 9H2v6h4l5 4zM19 9a5 5 0 0 1 0 6"/>',
    "edit": '<path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>',
    "copy": '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/>',
    "more": '<circle cx="5" cy="12" r="1.6" fill="currentColor"/><circle cx="12" cy="12" r="1.6" fill="currentColor"/><circle cx="19" cy="12" r="1.6" fill="currentColor"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
    "lock": '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0"/>',
}


def ic(name, size=22, color="#fff", sw=1.9, style=""):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" color="{color}" '
            f'stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round" style="flex:none;{style}">{ICONS[name]}</svg>')


def play(size=16, color="#fff"):
    return f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" style="flex:none"><path d="M7 4v16l13-8z" fill="{color}"/></svg>'


# --- brand marks (mobile/src/components/SocialGlyph.tsx look) -----------------------------------------------------------
def wa_glyph(size):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 48 48"><circle cx="24" cy="24" r="24" fill="#25D366"/>'
            '<path d="M24 11.5c-6.9 0-12.5 5.5-12.5 12.3 0 2.4.7 4.6 1.9 6.5L11.6 37l6.9-1.8c1.7.9 3.6 1.4 5.6 1.4 6.9 0 12.5-5.5 12.5-12.3S31 11.5 24 11.5z" fill="#fff"/>'
            '<path d="M24 13.6c-5.8 0-10.4 4.6-10.4 10.2 0 2.2.7 4.2 1.9 5.9l-1.2 4.2 4.4-1.1c1.6 1 3.4 1.5 5.3 1.5 5.8 0 10.4-4.6 10.4-10.3S29.8 13.6 24 13.6z" fill="#25D366"/>'
            '<path d="M19.6 18.6c-.3-.6-.6-.6-.8-.6h-.7c-.2 0-.6.1-.9.4-.3.3-1.2 1.2-1.2 2.9s1.2 3.4 1.4 3.6c.2.2 2.4 3.8 5.9 5.2 2.9 1.1 3.5.9 4.1.9.6-.1 2-.8 2.3-1.6.3-.8.3-1.5.2-1.6-.1-.1-.3-.2-.7-.4l-2.3-1.1c-.3-.1-.5-.2-.8.2-.2.3-.9 1.1-1.1 1.3-.2.2-.4.2-.7.1-.3-.2-1.4-.5-2.7-1.7-1-.9-1.7-2-1.9-2.3-.2-.3 0-.5.1-.7l.5-.6c.2-.2.2-.4.3-.6.1-.2 0-.4 0-.6l-1-2.6z" fill="#fff"/></svg>')


def ig_glyph(size, uid="ig"):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 48 48"><defs><radialGradient id="{uid}" cx="0.3" cy="1.07" r="1.3">'
            '<stop offset="0" stop-color="#FFDD55"/><stop offset=".1" stop-color="#FFDD55"/><stop offset=".5" stop-color="#FF543E"/>'
            '<stop offset="1" stop-color="#C837AB"/></radialGradient></defs><rect width="48" height="48" rx="13" fill="url(#' + uid + ')"/>'
            '<rect x="11" y="11" width="26" height="26" rx="8" fill="none" stroke="#fff" stroke-width="3"/>'
            '<circle cx="24" cy="24" r="6.2" fill="none" stroke="#fff" stroke-width="3"/><circle cx="31.6" cy="16.4" r="1.9" fill="#fff"/></svg>')


def gmark(size, white_bars=True):
    bar = "#FFFFFF" if white_bars else "#1A1030"
    return (f'<svg width="{size}" height="{size}" viewBox="100 100 312 312"><defs><linearGradient id="gm{size}" x1="150" y1="128" x2="372" y2="392" '
            'gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#FF4D8D"/><stop offset="0.5" stop-color="#C04CF0"/><stop offset="1" stop-color="#7C5CFF"/></linearGradient></defs>'
            f'<path d="M343.69 177.04 A118 118 0 1 0 374 256 L 330 256" fill="none" stroke="url(#gm{size})" stroke-width="60" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<rect x="262" y="210" width="24" height="92" rx="12" fill="{bar}"/><rect x="224" y="226" width="24" height="60" rx="12" fill="{bar}"/>'
            f'<rect x="186" y="238" width="24" height="36" rx="12" fill="{bar}"/>'
            '<path d="M392 190 C393.68 198.96 397.04 202.32 406 204 C397.04 205.68 393.68 209.04 392 218 C390.32 209.04 386.96 205.68 378 204 C386.96 202.32 390.32 198.96 392 190 Z" fill="#FFC857"/></svg>')


# --- template posters (what the real template previews look like) ------------------------------------------------------
_uid = [0]


def _id():
    _uid[0] += 1
    return f"u{_uid[0]}"


def P(name):
    return f"../photos/{name}.jpg"


def poster(kind, ph, l1="", l2="", pos="50% 30%"):
    """ph = photo name or list. Sizes are in cqw (the poster is a size container), so a poster looks the same at any size."""
    ph = ph if isinstance(ph, list) else [ph]
    img = lambda n, p=pos, extra="": f'<img src="{P(n)}" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:{p};{extra}">'
    if kind == "glow":
        return (img(ph[0]) + '<div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(10,5,20,0) 38%,rgba(14,6,24,.92) 88%)"></div>'
                f'<div class="pt-script" style="bottom:37cqw;font-size:19cqw">{l1}</div>'
                f'<div class="pt-serif" style="bottom:24cqw;font-size:11cqw">{l2}</div>'
                '<div class="pt-small" style="bottom:17cqw">wish you all the best</div>')
    if kind == "collage":
        cells = "".join(f'<div style="position:relative;overflow:hidden">{img(n, "50% 25%")}</div>' for n in ph[:4])
        return (f'<div style="position:absolute;inset:0;display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;gap:1.6cqw;background:#fff">{cells}</div>'
                '<div style="position:absolute;left:12cqw;right:12cqw;top:50%;transform:translateY(-50%) rotate(-4deg);background:linear-gradient(90deg,#FF4D8D,#C04CF0);'
                'border-radius:4cqw;padding:3.5cqw 0 2.5cqw;text-align:center;box-shadow:0 2cqw 6cqw rgba(0,0,0,.35)">'
                f'<div style="font:800 9cqw/1 Baloo;letter-spacing:.6cqw;color:#fff">{l1}</div>'
                f'<div style="font:400 13cqw/1 GreatVibes;color:#FFC857;margin-top:.5cqw">{l2}</div></div>')
    if kind == "polaroid":
        pol = lambda n, x, y, r, w: (f'<div style="position:absolute;left:{x}cqw;top:{y}cqw;width:{w}cqw;background:#fff;padding:3cqw 3cqw 11cqw;'
                                     f'transform:rotate({r}deg);box-shadow:0 3cqw 8cqw rgba(60,0,40,.35)"><div style="position:relative;aspect-ratio:1/1.1;overflow:hidden">{img(n, "50% 30%")}</div></div>')
        return ('<div style="position:absolute;inset:0;background:radial-gradient(circle at 30% 20%,#FFD6E6,#FF9CC2 55%,#E86AA5)"></div>'
                + _confetti() + pol(ph[1], 34, 14, 8, 56) + pol(ph[0], 8, 40, -7, 62)
                + f'<div class="pt-script" style="bottom:9cqw;font-size:16cqw;color:#4A1236;text-shadow:none">{l1}</div>')
    if kind == "heart":
        u = _id()
        return ('<div style="position:absolute;inset:0;background:radial-gradient(circle at 50% 35%,#FF5C8A,#C0164E 60%,#6A0828)"></div>' + _confetti(gold=True)
                + f'<svg width="0" height="0" style="position:absolute"><clipPath id="{u}" clipPathUnits="objectBoundingBox"><path d="M0.5,0.95 C0.2,0.72 0,0.55 0,0.3 C0,0.13 0.13,0 0.28,0 C0.38,0 0.46,0.06 0.5,0.14 C0.54,0.06 0.62,0 0.72,0 C0.87,0 1,0.13 1,0.3 C1,0.55 0.8,0.72 0.5,0.95 Z"/></clipPath></svg>'
                f'<div style="position:absolute;left:9cqw;top:22cqw;width:82cqw;height:76cqw;filter:drop-shadow(0 0 1.2cqw #fff) drop-shadow(0 3cqw 6cqw rgba(0,0,0,.4))">'
                f'<div style="position:absolute;inset:0;clip-path:url(#{u})">{img(ph[0], "50% 30%")}</div></div>'
                f'<div class="pt-script" style="bottom:36cqw;font-size:15cqw">{l1}</div>'
                f'<div class="pt-serif" style="bottom:22cqw;font-size:12cqw;color:#fff">{l2}</div>')
    if kind == "film":
        frames = "".join(f'<div style="position:relative;height:30%;overflow:hidden;border-radius:1cqw">{img(n, "50% 30%")}</div>' for n in ph[:3])
        holes = "repeating-linear-gradient(180deg,#f2eee6 0 3.2cqw,transparent 3.2cqw 6.4cqw)"
        return ('<div style="position:absolute;inset:0;background:radial-gradient(circle at 50% 0%,#3a2a20,#120c0a 70%)"></div>'
                f'<div style="position:absolute;left:15cqw;right:15cqw;top:24cqw;bottom:8cqw;background:#0b0908;padding:0 9cqw;display:flex;flex-direction:column;justify-content:space-between;padding-top:3cqw;padding-bottom:3cqw;transform:rotate(3deg);box-shadow:0 3cqw 10cqw rgba(0,0,0,.6)">'
                f'<div style="position:absolute;left:2.5cqw;top:2cqw;bottom:2cqw;width:3.2cqw;background:{holes}"></div>'
                f'<div style="position:absolute;right:2.5cqw;top:2cqw;bottom:2cqw;width:3.2cqw;background:{holes}"></div>{frames}</div>'
                f'<div class="pt-serif" style="top:6cqw;bottom:auto;font-size:13cqw;color:#F6E7C8">{l1}</div>')
    if kind == "neon":
        return (img(ph[0]) + '<div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(8,4,20,.15),rgba(8,4,20,.55) 45%,rgba(8,4,20,.9))"></div>'
                f'<div style="position:absolute;left:0;right:0;bottom:30cqw;text-align:center;font:800 13cqw/0.95 Baloo;color:#fff;'
                f'text-shadow:0 0 1cqw #fff,0 0 3cqw #FF4D8D,0 0 7cqw #FF4D8D,0 0 12cqw #C04CF0">{l1}</div>'
                f'<div class="pt-script" style="bottom:12cqw;font-size:15cqw;color:#FFC857">{l2}</div>')
    if kind == "frame":  # gold frame, photo inside
        return ('<div style="position:absolute;inset:0;background:radial-gradient(circle at 50% 30%,#2c1d47,#120a22 70%)"></div>' + _confetti(gold=True)
                + f'<div style="position:absolute;left:10cqw;right:10cqw;top:12cqw;height:100cqw;border:1.6cqw solid #E8C36A;border-radius:50cqw 50cqw 3cqw 3cqw;overflow:hidden;box-shadow:0 0 6cqw rgba(232,195,106,.45)">{img(ph[0], "50% 25%")}</div>'
                f'<div class="pt-serif" style="bottom:30cqw;font-size:10cqw;color:#E8C36A;font-style:normal;letter-spacing:.8cqw">{l1}</div>'
                f'<div class="pt-script" style="bottom:12cqw;font-size:17cqw">{l2}</div>')
    raise ValueError(kind)


def _confetti(gold=False):
    cols = ["#FFC857", "#fff", "#FFE29A"] if gold else ["#fff", "#FF4D8D", "#FFC857", "#7C5CFF"]
    pts = [(8, 6), (22, 12), (70, 5), (86, 16), (52, 9), (12, 70), (90, 62), (80, 88), (6, 92), (40, 4), (94, 40), (4, 40)]
    return "".join(f'<i style="position:absolute;left:{x}cqw;top:{y}%;width:{1.6 + (i % 3) * .6}cqw;height:{1.6 + (i % 3) * .6}cqw;border-radius:50%;'
                   f'background:{cols[i % len(cols)]};opacity:.85"></i>' for i, (x, y) in enumerate(pts))


# --- shared pieces -----------------------------------------------------------------------------------------------------
def status_bar():
    return ('<div class="sb"><span>9:41</span><span style="display:flex;gap:6px;align-items:center">'
            '<svg width="17" height="13" viewBox="0 0 17 13"><path d="M8.5 12.5L.6 4.3a11.2 11.2 0 0 1 15.8 0z" fill="#fff"/></svg>'
            '<svg width="10" height="16" viewBox="0 0 10 16"><rect x="0" y="1.5" width="10" height="14.5" rx="2" fill="#fff"/><rect x="3" y="0" width="4" height="2" rx="1" fill="#fff"/></svg>'
            '</span></div>')


def gesture():
    return '<div class="gest"></div>'


def pills(active, total=4):
    out = []
    for i in range(total):
        if i < active:
            out.append('<i style="width:6px;height:6px;border-radius:3px;background:#C04CF0"></i>')
        elif i == active:
            out.append(f'<i style="width:22px;height:6px;border-radius:3px;background:{GRAD}"></i>')
        else:
            out.append('<i style="width:6px;height:6px;border-radius:3px;background:rgba(255,255,255,.22)"></i>')
    return f'<div style="display:flex;gap:5px;align-items:center">{"".join(out)}</div>'


def topbar(title, step=None, right=""):
    p = pills(step) if step is not None else right
    return (f'<div class="tb"><div class="sq">{ic("back", 20)}</div><div class="tbt">{title}</div><div style="flex:1"></div>{p}</div>')


def chip(text, active=False, icon=None, tick=False):
    cls = "chip on" if active else "chip"
    i = ic(icon, 15, "#fff" if active else "#C9C3DA", 2) if icon else ""
    t = ic("check", 14, "#fff", 2.4) if tick and active else ""
    return f'<span class="{cls}">{t}{i}{text}</span>'


def btn(text, icon=None, kind="primary", style=""):
    i = ic(icon, 18, "#fff" if kind != "light" else "#1A1030", 2.2) if icon else ""
    return f'<div class="btn {kind}" style="{style}">{text}{i}</div>'


def waveform(n=34, played=0.45, h=30, seed=3):
    import math
    bars = []
    for i in range(n):
        v = 0.25 + 0.75 * abs(math.sin(i * 0.55 + seed) * math.cos(i * 0.21 + seed * .3))
        c = GRAD_D if i / n < played else "rgba(255,255,255,.22)"
        bars.append(f'<i style="flex:1;height:{max(4, v * h):.0f}px;border-radius:2px;background:{c}"></i>')
    return f'<div style="display:flex;gap:2.5px;align-items:center;height:{h}px">{"".join(bars)}</div>'


def vinyl(size):
    return (f'<div style="width:{size}px;height:{size}px;border-radius:50%;flex:none;box-shadow:0 8px 24px rgba(0,0,0,.45);'
            'background:radial-gradient(circle,#FF4D8D 0 7%,#C04CF0 7.5% 9%,#14101c 9.5% 22%,transparent 22.5%),'
            'repeating-radial-gradient(circle,#17131f 0 2px,#262033 2.5px 3.5px),#17131f;border:2px solid rgba(255,255,255,.08)"></div>')


def tpl_card(c, w):
    """c = dict(kind, ph, l1, l2, name, photos, dur, badge)."""
    badge = ""
    if c.get("badge") == "new":
        badge = f'<span class="badge" style="background:#2BD97C;color:#06210F">{ic("sparkle", 11, "#06210F", 2.4)}NEW</span>'
    elif c.get("badge") == "trending":
        badge = f'<span class="badge" style="background:#FFC857;color:#2A1A00">{ic("flame", 11, "#2A1A00", 2.4)}TRENDING</span>'
    elif c.get("badge") == "amazing":
        badge = f'<span class="badge" style="background:#FF7AA8;color:#3a0418">{ic("star", 11, "#3a0418", 2.4)}AMAZING</span>'
    return (f'<div style="width:{w}px;flex:none"><div class="poster" style="border-radius:16px">{poster(c["kind"], c["ph"], c.get("l1", ""), c.get("l2", ""))}'
            f'<div style="position:absolute;left:10px;top:10px">{badge}</div>'
            f'<div class="pplay">{play(16)}</div>'
            f'<span class="dur">{ic("clock", 11, "#fff", 2.2)}{c["dur"]}</span></div>'
            f'<div style="font:600 15px/20px Inter;margin-top:9px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{c["name"]}</div>'
            f'<div style="font:500 12px/16px Inter;color:#9A93B0">{c["photos"]} photos</div></div>')


def tab_bar(w):
    item = lambda i, t, on=False: (f'<div style="display:flex;flex-direction:column;align-items:center;gap:3px;width:62px">'
                                   f'{ic(i, 22, "#fff" if on else "#9A93B0", 1.9)}<span style="font:{"700" if on else "500"} 11px Inter;color:{"#fff" if on else "#9A93B0"}">{t}</span></div>')
    bw = min(w - 32, 520)
    return (f'<div class="tabbar" style="width:{bw}px">{item("home", "Home", True)}{item("explore", "Explore")}'
            f'<div style="width:52px;height:52px;border-radius:50%;background:{GRAD_D};display:flex;align-items:center;justify-content:center;box-shadow:0 8px 22px rgba(224,71,158,.55)">{ic("plus", 26, "#fff", 2.4)}</div>'
            f'{item("library", "Library")}{item("user", "Profile")}</div>')


def screen(W, H, body, bg_extra=""):
    return (f'<div class="app" style="width:{W}px;height:{H}px">'
            f'<div style="position:absolute;inset:0;background:radial-gradient(110% 45% at 90% -4%,rgba(124,92,255,.30),transparent 62%),'
            f'radial-gradient(80% 40% at -10% 0%,rgba(255,77,141,.14),transparent 60%),radial-gradient(90% 40% at 50% 110%,rgba(192,76,240,.16),transparent 60%),#0A0A0F;{bg_extra}"></div>'
            f'<div style="position:relative;height:100%">{status_bar()}{body}</div>{gesture()}</div>')


def col(W, maxw=640):
    """Content column: phones use the full width, tablets a centred column (MAX_CONTENT_W)."""
    cw = min(W, maxw)
    return cw, (W - cw) // 2


# --- the gift + catalogue (shared by several screens) ---------------------------------------------------------------------
GIFT = dict(kind="glow", ph="p1", l1="Happy Birthday", l2="Priya", pos="50% 20%")
CARDS = [
    dict(kind="glow", ph="b1", l1="Happy Birthday", l2="Priya", name="Elegant Birthday Glow", photos="3-5", dur="0:15", badge="new"),
    dict(kind="collage", ph=["b2", "b3", "b6", "b5"], l1="HAPPY BIRTHDAY", l2="Ananya", name="Birthday Pop Collage", photos="4", dur="0:15", badge="trending"),
    dict(kind="heart", ph="c2", l1="Forever us,", l2="Riya", name="Heartbeat Love", photos="3", dur="0:15", badge="amazing"),
    dict(kind="neon", ph="a1", l1="HAPPY<br>ANNIVERSARY", l2="Mom &amp; Dad", name="Neon Anniversary Night", photos="3-5", dur="0:15"),
    dict(kind="polaroid", ph=["b4", "b6"], l1="Best Day Ever", name="Polaroid Party", photos="3", dur="0:15"),
    dict(kind="film", ph=["c3", "c5", "c6"], l1="Our Story", name="Our Film Story", photos="3", dur="0:15"),
    dict(kind="frame", ph="a4", l1="25 YEARS", l2="Together", name="Golden Anniversary", photos="3-5", dur="0:15"),
    dict(kind="glow", ph="c1", l1="Forever us", l2="Arjun", name="Shaadi Lights", photos="4", dur="0:15"),
]


# --- screens -------------------------------------------------------------------------------------------------------------
def home(W, H, cols=2):
    cw, x0 = col(W, 1000)
    pad = 20
    inner = cw - 2 * pad
    gap = 14
    cardw = (inner - gap * (cols - 1)) / cols
    hero_h = 168 if W < 500 else 188
    occ = [("Birthday", "cake", "linear-gradient(135deg,#FF5C8A,#E8344F)"), ("Anniversary", "heart", "linear-gradient(135deg,#FF8A5C,#FF4D8D)"),
           ("Couple", "heart", "linear-gradient(135deg,#FF4D8D,#C04CF0)")]
    occ_html = "".join(f'<div class="occ"><div style="width:40px;height:40px;border-radius:12px;background:{g};display:flex;align-items:center;justify-content:center;'
                       f'box-shadow:0 6px 14px rgba(255,77,141,.35)">{ic(i, 21, "#fff", 2)}</div><span>{t}</span></div>' for t, i, g in occ)
    cards = "".join(tpl_card(c, cardw) for c in CARDS[:cols * 2])
    notes = (f'<div style="position:absolute;right:22px;top:16px;display:flex;gap:2px">{ic("music", 18, "#FFC857", 2.2)}{ic("music", 15, "#FF7AA8", 2.2, "margin-top:8px")}'
             f'{ic("music", 13, "#fff", 2.2, "margin-top:2px")}</div>')
    body = (f'<div style="position:absolute;left:{x0 + pad}px;width:{inner}px;top:36px">'
            '<div style="display:flex;align-items:center;gap:12px;height:48px">'
            f'<div style="width:42px;height:42px;border-radius:50%;background:{GRAD_D};display:flex;align-items:center;justify-content:center;font:700 18px Inter">A</div>'
            '<div><div style="font:500 12.5px Inter;color:#C9C3DA">Good evening</div><div style="font:700 18px/22px Inter">Aman</div></div><div style="flex:1"></div>'
            f'<div class="sq" style="position:relative">{ic("bell", 20)}<i style="position:absolute;right:9px;top:9px;width:8px;height:8px;border-radius:50%;background:#FF4D8D;border:2px solid #1a1626"></i></div></div>'
            # hero card
            f'<div style="position:relative;margin-top:18px;height:{hero_h}px;border-radius:24px;background:{HERO};overflow:hidden;box-shadow:0 14px 30px rgba(224,71,158,.35)">'
            f'<div style="position:absolute;right:-60px;top:-70px;width:{hero_h * 1.45}px;height:{hero_h * 1.45}px;border-radius:50%;background:rgba(255,255,255,.13)"></div>'
            f'<div style="position:absolute;right:{22 if W < 500 else 48}px;top:50%;transform:translateY(-44%)">{vinyl(int(hero_h * .55))}</div>{notes}'
            '<div style="position:absolute;left:20px;top:20px"><span style="font:700 10.5px Inter;letter-spacing:.7px;background:rgba(255,255,255,.22);padding:4px 8px;border-radius:6px">NEW</span>'
            f'<div style="font:700 {23 if W < 500 else 27}px/1.15 Inter;letter-spacing:-.6px;margin-top:12px">Make their day<br>with a video song</div>'
            f'<div style="display:inline-flex;align-items:center;gap:8px;background:#fff;color:#1A1030;font:600 14px Inter;padding:9px 14px;border-radius:12px;margin-top:14px">Create now{ic("arrowRight", 16, "#1A1030", 2.2)}</div></div></div>'
            # occasions
            '<div class="sec"><span>Occasions</span><b>See all</b></div>'
            f'<div style="display:flex;gap:12px">{occ_html}</div>'
            '<div class="sec"><span>Top templates</span><b>See all</b></div>'
            f'<div style="display:flex;flex-wrap:wrap;gap:18px {gap}px">{cards}</div></div>'
            f'<div style="position:absolute;left:0;right:0;bottom:22px;display:flex;justify-content:center">{tab_bar(W)}</div>')
    return screen(W, H, body)


def template_detail(W, H):
    cw, x0 = col(W, 600)
    pad = 20
    inner = cw - 2 * pad
    vh = min(inner * 0.6 * 16 / 9, H * 0.44)
    vw = vh * 9 / 16
    stat = lambda i, a, b: (f'<div style="flex:1;display:flex;flex-direction:column;align-items:center;gap:3px">{ic(i, 18, "#FF7AA8", 2)}'
                            f'<div style="font:600 14px Inter;margin-top:3px">{a}</div><div style="font:500 11px Inter;color:#9A93B0">{b}</div></div>')
    body = (f'<div style="position:absolute;left:{x0 + pad}px;width:{inner}px;top:36px">'
            f'<div style="display:flex;align-items:center;height:48px"><div class="sq">{ic("back", 20)}</div><div style="flex:1"></div>'
            f'<div class="sq" style="margin-right:10px">{ic("heart", 19, "#FF7AA8", 2)}</div><div class="sq">{ic("share", 19)}</div></div>'
            f'<div class="poster" style="width:{vw}px;margin:14px auto 0;border-radius:22px;box-shadow:0 20px 50px rgba(192,76,240,.35),0 0 0 1px rgba(255,255,255,.1)">'
            f'{poster(GIFT["kind"], GIFT["ph"], GIFT["l1"], GIFT["l2"], GIFT["pos"])}'
            '<div style="position:absolute;left:12px;right:12px;bottom:10px;display:flex;justify-content:space-between;font:600 11px Inter;color:#fff">'
            f'<span style="display:flex;gap:5px;align-items:center">{ic("volume", 13, "#fff", 2)}Tap for sound</span><span>0:09</span></div>'
            '<div style="position:absolute;left:0;right:0;bottom:0;height:3px;background:rgba(255,255,255,.2)"><i style="display:block;width:60%;height:100%;background:#fff"></i></div></div>'
            '<div style="text-align:center;font:700 26px/32px Inter;letter-spacing:-.8px;margin-top:20px">Elegant Birthday Glow</div>'
            f'<div style="display:flex;justify-content:center;margin-top:10px"><span style="display:flex;align-items:center;gap:8px;padding:6px 12px;border-radius:10px;'
            f'background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.09);font:500 11px Inter;color:#9A93B0">ID <b style="color:#fff;font-weight:600;letter-spacing:.5px">TPL-BI-6853</b>{ic("copy", 13, "#9A93B0")}</span></div>'
            f'<div class="card" style="display:flex;padding:14px 4px;margin-top:16px">{stat("clock", "15 sec", "Length")}{stat("image", "3-5", "Photos")}'
            f'{stat("music", "AI song", "Music")}{stat("film", "1080p", "Quality")}</div>'
            '<div style="text-align:center;font:400 13.5px/20px Inter;color:#C9C3DA;margin-top:14px;padding:0 10px">Glowing birthday wishes over your photos, with a brand-new song made for them.</div></div>'
            f'<div style="position:absolute;left:{x0 + pad}px;width:{inner}px;bottom:30px">{btn("Continue")}</div>')
    return screen(W, H, body)


def details(W, H):
    cw, x0 = col(W, 600)
    pad = 20
    inner = cw - 2 * pad
    mos_w = inner - 32
    cell = (mos_w - 3 * 8) / 4
    tile = lambda n, x, y, s, cover=False: (
        f'<div style="position:absolute;left:{x}px;top:{y}px;width:{s}px;height:{s}px;border-radius:12px;overflow:hidden">'
        f'<img src="{P(n)}" style="width:100%;height:100%;object-fit:cover;object-position:50% 25%">'
        + ('<span style="position:absolute;left:8px;bottom:8px;font:700 10px Inter;letter-spacing:.6px;padding:4px 7px;border-radius:6px;background:rgba(0,0,0,.55)">COVER</span>' if cover else
           f'<span style="position:absolute;right:6px;top:6px;width:20px;height:20px;border-radius:50%;background:rgba(0,0,0,.55);display:flex;align-items:center;justify-content:center">{ic("close", 12, "#fff", 2.4)}</span>')
        + '</div>')
    big = 2 * cell + 8
    mos = (tile("p1", 0, 0, big, True) + tile("p2", big + 8, 0, cell) + tile("p3", big + cell + 16, 0, cell)
           + tile("p4", big + 8, cell + 8, cell) + tile("p5", big + cell + 16, cell + 8, cell))
    segs = "".join(f'<i style="flex:1;height:3px;border-radius:2px;background:{GRAD}"></i>' for _ in range(5))
    inp = lambda label, val, focus=False, ph=False, count="": (
        f'<div style="display:flex;justify-content:space-between;font:600 11px Inter;letter-spacing:.6px;color:#9A93B0;margin:14px 0 7px">{label}<span>{count}</span></div>'
        f'<div style="height:46px;border-radius:12px;background:rgba(255,255,255,.05);border:1px solid {"#FF4D8D" if focus else "rgba(255,255,255,.09)"};'
        f'display:flex;align-items:center;padding:0 16px;font:500 15px Inter;color:{"#7D7790" if ph else "#fff"}">{val}'
        + ('<i style="width:2px;height:20px;background:#FF4D8D;margin-left:2px"></i>' if focus else "") + '</div>')
    body = (f'<div style="position:absolute;left:{x0 + pad}px;width:{inner}px;top:36px">'
            + topbar("Photos &amp; details", 1) +
            f'<div style="display:flex;padding:4px;border-radius:14px;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.08);margin-top:14px">'
            f'<div style="flex:1;height:36px;display:flex;align-items:center;justify-content:center;gap:6px;font:600 13.5px Inter;color:#C9C3DA">{ic("smile", 15, "#C9C3DA")}For me</div>'
            f'<div style="flex:1;height:36px;display:flex;align-items:center;justify-content:center;gap:6px;font:600 13.5px Inter;border-radius:11px;background:{GRAD}">{ic("heart", 15, "#fff", 2.2)}Someone else</div></div>'
            '<div style="font:700 22px/28px Inter;letter-spacing:-.6px;margin-top:16px">Who\'s it for?</div>'
            '<div style="font:400 13px Inter;color:#9A93B0;margin-top:3px">Add their photos and a few words about them.</div>'
            f'<div class="card" style="padding:16px;margin-top:14px"><div style="display:flex;align-items:center;gap:10px;font:600 15px Inter">'
            f'<span class="icbox">{ic("image", 15, "#FF7AA8", 2)}</span>Photos<span style="flex:1"></span><span style="font:500 12px Inter;color:#9A93B0">5 of 5</span></div>'
            f'<div style="position:relative;height:{big}px;margin-top:14px">{mos}</div>'
            f'<div style="display:flex;gap:5px;margin-top:14px">{segs}</div>'
            f'<div style="display:flex;align-items:center;gap:6px;font:500 12px Inter;color:#2BD97C;margin-top:10px">{ic("check", 14, "#2BD97C", 2.6)}All set'
            '<span style="color:#7D7790;margin-left:8px">Tap a photo to make it the cover</span></div></div>'
            f'<div class="card" style="padding:16px;margin-top:14px"><div style="display:flex;align-items:center;gap:10px;font:600 15px Inter"><span class="icbox">{ic("user", 15, "#FF7AA8", 2)}</span>About them</div>'
            + inp("THEIR NICKNAME OR FUNNY NAME", "Priya") + inp("FROM", "Aman", focus=True) + inp("SOMETHING FUN ABOUT THEM", "Loves chai, always late", count="23/40") +
            f'<div style="display:flex;gap:8px;margin-top:10px;overflow:hidden">{chip("Loves chai", icon="plus")}{chip("Always late", icon="plus")}{chip("Foodie", icon="plus")}{chip("Dancer", icon="plus")}</div>'
            f'<div style="display:flex;align-items:center;gap:7px;font:500 12px Inter;color:#C9C3DA;margin-top:12px">{ic("sparkle", 14, "#FFC857", 2)}We use these words in the lyrics</div></div></div>'
            f'<div style="position:absolute;left:0;right:0;bottom:0;padding:16px {x0 + pad}px 30px;background:linear-gradient(180deg,rgba(10,10,15,0),#0A0A0F 30%)">{btn("Continue")}</div>')
    return screen(W, H, body)


def player_card(name="Priya&#8217;s Birthday Song", sub="Hinglish &middot; Bollywood pop &middot; Happy &middot; 0:15", w=None, played=.42):
    ws = f"width:{w}px;" if w else ""
    return (f'<div style="{ws}border-radius:22px;padding:16px;background:linear-gradient(160deg,#2A1240,#1A1530);border:1px solid rgba(255,255,255,.10)">'
            f'<div style="display:flex;align-items:center;gap:12px"><div style="width:46px;height:46px;border-radius:14px;background:{GRAD_D};display:flex;align-items:center;justify-content:center">{ic("music", 22, "#fff", 2)}</div>'
            f'<div style="min-width:0"><div style="font:600 16.5px/21px Inter">{name}</div><div style="font:500 12px Inter;color:#C9C3DA;margin-top:2px">{sub}</div></div></div>'
            f'<div style="display:flex;align-items:center;gap:12px;margin-top:14px"><div style="width:40px;height:40px;border-radius:50%;background:#fff;display:flex;align-items:center;justify-content:center;flex:none">'
            f'<svg width="16" height="16" viewBox="0 0 24 24"><rect x="6" y="4" width="4" height="16" rx="1.5" fill="#1A1030"/><rect x="14" y="4" width="4" height="16" rx="1.5" fill="#1A1030"/></svg></div>'
            f'<div style="flex:1">{waveform(played=played)}</div><span style="font:600 11.5px Inter;color:#C9C3DA">0:06</span></div></div>')


def song(W, H):
    cw, x0 = col(W, 600)
    pad = 20
    inner = cw - 2 * pad
    rail = ""
    for i, (t, done) in enumerate([("About", True), ("Sound", "now"), ("Feel", False), ("Idea", False)]):
        bar = GRAD if done else "rgba(255,255,255,.16)"
        lab = (ic("check", 12, "#fff", 2.6) if done is True else "") + t
        col_ = "#fff" if done else "#7D7790"
        rail += (f'<div style="flex:1"><i style="display:block;height:4px;border-radius:2px;background:{bar}"></i>'
                 f'<div style="display:flex;gap:4px;align-items:center;font:600 12px Inter;color:{col_};margin-top:7px">{lab}</div></div>')
    grp = lambda title, chips: (f'<div style="display:flex;align-items:center;justify-content:space-between;margin-top:18px">'
                                f'<span style="font:700 17px Baloo;line-height:1">{title}</span>'
                                f'<span style="width:20px;height:20px;border-radius:50%;background:#2BD97C;display:flex;align-items:center;justify-content:center">{ic("check", 12, "#06210F", 3)}</span></div>'
                                f'<div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:10px">{chips}</div>')
    langs = "".join(chip(t, t == "Hinglish") for t in ["Hinglish", "Hindi", "English", "Punjabi", "Tamil", "Telugu"])
    styles = "".join(chip(t, t == "Bollywood pop") for t in ["Bollywood pop", "Punjabi bhangra", "Acoustic", "Lo-fi chill", "EDM party", "Sufi / Qawwali", "Slow ballad"])
    body = (f'<div style="position:absolute;left:{x0 + pad}px;width:{inner}px;top:36px">' + topbar("The song", 2) +
            f'<div style="margin-top:14px">{player_card()}</div>'
            '<div style="display:flex;justify-content:space-between;font:500 13px Inter;color:#C9C3DA;margin-top:16px">For Priya, from Aman<b style="color:#FF7AA8;font-weight:600">Edit</b></div>'
            f'<div style="display:flex;gap:8px;margin-top:12px">{rail}</div>'
            '<div class="card" style="padding:18px;margin-top:16px;box-shadow:0 18px 40px rgba(0,0,0,.35)">'
            '<div style="font:500 12px Inter;color:#9A93B0">Step 2 of 4</div>'
            '<div style="font:800 27px/1.1 Baloo;margin-top:6px">Language &amp; style</div>'
            '<div style="font:400 13.5px Inter;color:#C9C3DA;margin-top:4px">How should the song sound?</div>'
            + grp("Language", langs) + grp("Music style", styles) + '</div></div>'
            f'<div style="position:absolute;left:{x0 + pad}px;width:{inner}px;bottom:30px;display:flex;gap:12px">'
            f'<div style="width:56px;height:56px;border-radius:50%;flex:none;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.12);display:flex;align-items:center;justify-content:center">{ic("back", 22)}</div>'
            f'{btn("Next", "arrowRight", style="flex:1")}</div>')
    return screen(W, H, body)


def ring(size, pct=0.64):
    r = 46
    c = 2 * 3.14159 * r
    import math
    a = -math.pi / 2 + 2 * math.pi * pct
    kx, ky = 50 + r * math.cos(a), 50 + r * math.sin(a)
    return (f'<div style="position:relative;width:{size}px;height:{size}px">'
            f'<svg width="{size}" height="{size}" viewBox="0 0 100 100" style="position:absolute;inset:0"><defs><linearGradient id="rg" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0" stop-color="#FF4D8D"/><stop offset=".5" stop-color="#C04CF0"/><stop offset="1" stop-color="#7C5CFF"/></linearGradient></defs>'
            f'<circle cx="50" cy="50" r="{r}" fill="none" stroke="rgba(255,255,255,.08)" stroke-width="3.2"/>'
            f'<circle cx="50" cy="50" r="{r}" fill="none" stroke="url(#rg)" stroke-width="3.2" stroke-linecap="round" stroke-dasharray="{c * pct:.1f} {c}" transform="rotate(-90 50 50)"/>'
            f'<circle cx="{kx:.1f}" cy="{ky:.1f}" r="3.2" fill="#fff" stroke="#C04CF0" stroke-width="1.6"/></svg>'
            f'<div style="position:absolute;inset:{size * .2}px;display:flex;align-items:center;justify-content:center">{vinyl(int(size * .58))}</div>'
            f'<div style="position:absolute;right:{size * .02}px;top:{size * .02}px;display:flex;gap:2px">{ic("music", size * .11, "#FF7AA8", 2.2)}{ic("music", size * .09, "#fff", 2.2, "margin-top:6px")}{ic("music", size * .12, "#FFC857", 2.2)}</div></div>')


def making(W, H):
    cw, x0 = col(W, 600)
    pad = 20
    inner = cw - 2 * pad
    rs = min(230, H * 0.27)
    row = lambda t, state, last=False: (
        f'<div style="display:flex;gap:12px;position:relative;padding-bottom:{0 if last else 18}px">'
        + (f'<span style="width:24px;height:24px;border-radius:50%;background:#2BD97C;display:flex;align-items:center;justify-content:center;flex:none">{ic("check", 14, "#06210F", 3)}</span>' if state == "done" else
           f'<span style="width:24px;height:24px;border-radius:50%;border:2px solid #FF4D8D;display:flex;align-items:center;justify-content:center;flex:none;box-shadow:0 0 12px rgba(255,77,141,.6)"><i style="width:10px;height:10px;border-radius:50%;background:#FF4D8D"></i></span>' if state == "now" else
           '<span style="width:24px;height:24px;border-radius:50%;border:1.5px solid rgba(255,255,255,.25);display:flex;align-items:center;justify-content:center;flex:none;font:600 11px Inter;color:#9A93B0">4</span>')
        + ('' if last else f'<i style="position:absolute;left:11px;top:26px;bottom:0;width:2px;background:{"#2BD97C" if state == "done" else "rgba(255,255,255,.12)"}"></i>')
        + f'<div style="flex:1;padding-top:3px"><div style="display:flex;justify-content:space-between;font:{"600" if state != "todo" else "500"} 14.5px Inter;color:{"#fff" if state != "todo" else "#9A93B0"}">{t}'
        + {"done": '<span style="font:500 12px Inter;color:#9A93B0">Done</span>', "now": '<span style="font:600 12px Inter;color:#FF4D8D">In progress</span>', "todo": ""}[state] + '</div>'
        + (f'<div style="height:4px;border-radius:2px;background:rgba(255,255,255,.1);margin-top:10px"><i style="display:block;width:58%;height:100%;border-radius:2px;background:{GRAD}"></i></div>' if state == "now" else "")
        + '</div></div>')
    body = (f'<div style="position:absolute;left:{x0 + pad}px;width:{inner}px;top:{H * .085}px;display:flex;flex-direction:column;align-items:center">'
            f'{ring(rs)}'
            '<div style="font:800 64px/1 Baloo;margin-top:22px;letter-spacing:-1px">64<span style="font-size:30px;background:' + GRAD + ';-webkit-background-clip:text;color:transparent">%</span></div>'
            '<div style="font:700 24px Baloo;margin-top:6px">Making Priya&#8217;s video</div>'
            '<div style="font:500 13px Inter;color:#9A93B0;margin-top:2px">Syncing your photos to the beat</div>'
            f'<div class="card" style="width:100%;padding:18px 18px;margin-top:22px">{row("Getting everything ready", "done")}{row("Adding your song", "done")}'
            f'{row("Syncing photos to the beat", "now")}{row("Final touches", "todo", True)}</div></div>'
            f'<div style="position:absolute;left:{x0 + pad}px;width:{inner}px;bottom:30px;text-align:center">'
            '<div style="font:400 12.5px/18px Inter;color:#9A93B0;margin-bottom:14px">You can close the app. We&#8217;ll send you a notification when it&#8217;s ready.</div>'
            f'{btn("Notify me when it&#8217;s ready", kind="glass")}</div>')
    return screen(W, H, body)


def share(W, H):
    cw, x0 = col(W, 600)
    pad = 20
    inner = cw - 2 * pad
    vh = min(H * 0.33, 300) if W < 500 else min(H * 0.37, 360)
    vw = vh * 9 / 16
    tile = lambda g, t, s: (f'<div class="card" style="flex:1;padding:14px;display:flex;align-items:center;gap:11px;border-radius:18px">{g}'
                            f'<div style="min-width:0"><div style="font:600 14px Inter">{t}</div><div style="font:500 11px/15px Inter;color:#9A93B0;margin-top:2px">{s}</div></div></div>')
    rnd = lambda g, t: (f'<div style="display:flex;flex-direction:column;align-items:center;gap:7px;font:500 12px Inter;color:#C9C3DA">'
                        f'<div style="width:56px;height:56px;border-radius:50%;display:flex;align-items:center;justify-content:center;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.10)">{g}</div>{t}</div>')
    spark = lambda x, y, s, c: f'<div style="position:absolute;left:{x}px;top:{y}px">{ic("sparkle", s, c, 0, "fill:" + c)}</div>'
    body = (f'<div style="position:absolute;left:{x0 + pad}px;width:{inner}px;top:36px">' + topbar("Your gift is ready", 4) +
            f'<div style="position:relative;width:{vw}px;margin:16px auto 0">'
            f'<div class="poster" style="border-radius:20px;box-shadow:0 0 0 1px rgba(255,255,255,.12),0 20px 50px rgba(192,76,240,.45)">{poster(GIFT["kind"], GIFT["ph"], GIFT["l1"], GIFT["l2"], GIFT["pos"])}'
            '<span style="position:absolute;right:10px;top:10px;font:800 10.5px Inter;padding:3px 7px;border-radius:6px;background:#2BD97C;color:#06210F">HD</span></div>'
            + spark(-26, 20, 18, "#FFC857") + spark(vw + 8, 60, 14, "#FF7AA8") + spark(-16, vh * .7, 12, "#fff") + spark(vw + 4, vh * .8, 20, "#FFC857") + '</div>'
            '<div style="text-align:center;font:700 24px Inter;letter-spacing:-.6px;margin-top:16px">Send it to Priya</div>'
            '<div style="text-align:center;font:400 13px Inter;color:#C9C3DA;margin-top:4px">HD video, no watermark. Pick where it goes.</div>'
            f'<div style="display:flex;gap:10px;margin-top:16px">{tile(ig_glyph(34, "igA"), "Instagram story", "Pick &#8220;Story&#8221; in Instagram")}'
            f'{tile(wa_glyph(34), "WhatsApp status", "Pick &#8220;My status&#8221; to post")}</div>'
            '<div style="font:600 11px Inter;letter-spacing:.6px;color:#9A93B0;margin:16px 0 10px;text-align:center">OR SEND IT</div>'
            f'<div style="display:flex;justify-content:center;gap:{22 if W < 500 else 34}px">{rnd(wa_glyph(30), "WhatsApp")}{rnd(ig_glyph(28, "igB"), "Instagram")}'
            f'{rnd(ic("download", 22, "#fff", 2), "Save")}{rnd(ic("more", 22, "#fff", 2), "More")}</div></div>'
            f'<div style="position:absolute;left:{x0 + pad}px;width:{inner}px;bottom:30px">{btn("Done", kind="glass")}</div>')
    return screen(W, H, body)


APP_CSS = """
.app{position:absolute;left:0;top:0;overflow:hidden;font-family:Inter;color:#fff;transform-origin:0 0;background:#0A0A0F}
.sb{height:30px;padding:0 24px;display:flex;justify-content:space-between;align-items:center;font:600 14px Inter;position:relative;z-index:2}
.gest{position:absolute;left:50%;bottom:8px;width:120px;height:4px;margin-left:-60px;border-radius:2px;background:rgba(255,255,255,.55)}
.tb{display:flex;align-items:center;height:48px;gap:12px}
.tbt{font:600 18px Inter;letter-spacing:-.2px}
.sq{width:40px;height:40px;border-radius:12px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.10);display:flex;align-items:center;justify-content:center;flex:none}
.card{background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.09);border-radius:20px}
.icbox{width:28px;height:28px;border-radius:9px;background:rgba(255,77,141,.14);display:flex;align-items:center;justify-content:center}
.chip{display:inline-flex;align-items:center;gap:6px;height:36px;padding:0 14px;border-radius:999px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.10);font:500 13.5px Inter;color:#E6E1F2;white-space:nowrap;flex:none}
.chip.on{background:linear-gradient(90deg,#FF4D8D,#C04CF0 60%,#7C5CFF);border-color:transparent;color:#fff;font-weight:600;box-shadow:0 6px 16px rgba(224,71,158,.35)}
.btn{height:56px;border-radius:16px;display:flex;align-items:center;justify-content:center;gap:8px;font:600 17px Inter}
.btn.primary{background:linear-gradient(90deg,#FF4D8D,#C04CF0 55%,#7C5CFF);box-shadow:0 10px 24px rgba(224,71,158,.40)}
.btn.glass{background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.12)}
.sec{display:flex;justify-content:space-between;align-items:baseline;margin:24px 0 12px;font:600 19px Inter;letter-spacing:-.3px}
.sec b{font:600 13px Inter;color:#FF7AA8}
.occ{width:84px;height:92px;border-radius:18px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.09);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:9px;font:500 12px Inter}
.poster{position:relative;aspect-ratio:9/16;overflow:hidden;container-type:inline-size;background:#222}
.pt-script{position:absolute;left:0;right:0;text-align:center;font-family:GreatVibes;color:#fff;line-height:1;text-shadow:0 0 3cqw rgba(255,200,87,.7),0 1cqw 3cqw rgba(0,0,0,.5)}
.pt-serif{position:absolute;left:0;right:0;text-align:center;font-family:Playfair;font-style:italic;color:#FFC857;line-height:1;text-shadow:0 1cqw 3cqw rgba(0,0,0,.5)}
.pt-small{position:absolute;left:0;right:0;text-align:center;font:italic 4.6cqw Playfair;color:rgba(255,255,255,.85)}
.pplay{position:absolute;left:50%;top:50%;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;background:rgba(0,0,0,.40);border:1px solid rgba(255,255,255,.25);display:flex;align-items:center;justify-content:center;padding-left:2px;box-sizing:border-box}
.dur{position:absolute;left:10px;bottom:10px;display:flex;gap:4px;align-items:center;font:600 11px Inter;padding:4px 8px;border-radius:8px;background:rgba(0,0,0,.55)}
.badge{display:inline-flex;align-items:center;gap:4px;font:800 10px Inter;letter-spacing:.5px;padding:4px 7px;border-radius:7px}
.tabbar{height:68px;border-radius:24px;background:rgba(26,22,38,.92);border:1px solid rgba(255,255,255,.10);display:flex;align-items:center;justify-content:space-around;box-shadow:0 16px 40px rgba(0,0,0,.6)}
"""
