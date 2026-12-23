"""Geetzy Play Store screenshots: phone (1080x1920), 7" tablet (1350x2400), 10" tablet (1620x2880), all 9:16,
plus the feature graphic (1024x500) and the 512 px icon.
usage: python build.py [phone|tablet-7|tablet-10|feature|icon ...]   (no args = everything)
Writes build/*.html and renders them with headless Chrome into final/."""
import math, pathlib, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import app as A

ROOT = pathlib.Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"; BUILD.mkdir(exist_ok=True)
FINAL = ROOT / "final"
CHROME = r"C:/Program Files/Google/Chrome/Application/chrome.exe"

DEV = {
    "phone": dict(cw=360, ch=640, W=392, H=850, kind="phone", fwr=0.60, cols=2),
    "tablet-7": dict(cw=450, ch=800, W=520, H=832, kind="tablet", fwr=0.80, cols=3),
    "tablet-10": dict(cw=540, ch=960, W=600, H=960, kind="tablet", fwr=0.80, cols=3),
}
DSF = 3
N = 6

FONTS = """
@font-face{font-family:Inter;font-weight:400;src:url(../fonts/Inter_400Regular.ttf)}
@font-face{font-family:Inter;font-weight:500;src:url(../fonts/Inter_500Medium.ttf)}
@font-face{font-family:Inter;font-weight:600;src:url(../fonts/Inter_600SemiBold.ttf)}
@font-face{font-family:Inter;font-weight:700;src:url(../fonts/Inter_700Bold.ttf)}
@font-face{font-family:Inter;font-weight:800;src:url(../fonts/Inter_800ExtraBold.ttf)}
@font-face{font-family:Baloo;font-weight:700;src:url(../fonts/Baloo2_700Bold.ttf)}
@font-face{font-family:Baloo;font-weight:800;src:url(../fonts/Baloo2_800ExtraBold.ttf)}
@font-face{font-family:GreatVibes;src:url(../fonts/GreatVibes-Regular.ttf)}
@font-face{font-family:Playfair;font-style:italic;src:url(../fonts/PlayfairDisplay-Italic.ttf)}
"""

import base64
NOISE = "data:image/svg+xml;base64," + base64.b64encode(("<svg xmlns='http://www.w3.org/2000/svg' width='240' height='240'><filter id='n'>"
         "<feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 .55 0'/></filter>"
         "<rect width='100%' height='100%' filter='url(#n)'/></svg>").encode()).decode()

CSS = FONTS + A.APP_CSS + """
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:#0A0A0F;overflow:hidden}
.canvas{position:relative;overflow:hidden;background:#0A0A0F;font-family:Inter;color:#fff}
.pano{position:absolute;top:0;height:100%}
.head{position:absolute;left:0;right:0;text-align:center;z-index:5}
.kick{display:inline-flex;align-items:center;gap:.55em;font-weight:700;letter-spacing:.16em;color:#FFC857;text-transform:uppercase}
.kick .num{display:inline-flex;align-items:center;justify-content:center;border-radius:99px;background:rgba(255,200,87,.14);border:1px solid rgba(255,200,87,.4);color:#FFC857;letter-spacing:0}
.head h1{font-family:Baloo;font-weight:800;line-height:1.0;letter-spacing:-.01em;text-shadow:0 4px 30px rgba(0,0,0,.4)}
.head h1 em{font-style:normal;background:linear-gradient(90deg,#FF6FA3,#D57BFF 55%,#A08CFF);-webkit-background-clip:text;background-clip:text;color:transparent}
.head p{font-weight:500;color:#C9C3DA;line-height:1.4}
.dev{position:absolute;background:linear-gradient(150deg,#4a4658,#16141c 30%,#0d0c12 65%,#34303f);box-shadow:inset 0 0 0 1px rgba(255,255,255,.14)}
.scr{position:relative;overflow:hidden;background:#0A0A0F}
.float{position:absolute;z-index:6}
.fchip{display:inline-flex;align-items:center;white-space:nowrap;border-radius:999px;background:rgba(34,26,52,.86);border:1px solid rgba(255,255,255,.16);font-weight:600;color:#fff;box-shadow:0 14px 34px rgba(0,0,0,.5),0 0 0 1px rgba(0,0,0,.2)}
.fchip .dot{display:flex;align-items:center;justify-content:center;border-radius:50%;flex:none}
.pol{position:absolute;background:#fff;box-shadow:0 18px 40px rgba(0,0,0,.55)}
.pol .im{position:relative;overflow:hidden;width:100%}
.pol .im img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
"""


def pano(cw, ch, k, i):
    """One wide background for the whole set: slide i shows its own slice, so the screenshots flow into each other in the store."""
    blobs = [(0.15, .18, .75, "255,77,141", .34), (0.95, .78, .8, "124,92,255", .36), (1.75, .2, .7, "192,76,240", .34),
             (2.55, .75, .8, "255,77,141", .30), (3.4, .22, .75, "124,92,255", .36), (4.2, .8, .8, "192,76,240", .32),
             (5.05, .2, .8, "255,77,141", .33), (5.8, .7, .7, "124,92,255", .3), (2.0, .95, .5, "255,200,87", .10), (4.6, .05, .5, "255,200,87", .08)]
    bg = ",".join(f"radial-gradient({r * cw}px {r * cw}px at {x * cw}px {y * ch}px,rgba({c},{a}),rgba({c},0))" for x, y, r, c, a in blobs)
    W = N * cw
    waves = ""
    for j in range(5):
        pts = []
        for s in range(0, 241):
            x = W * s / 240
            y = ch * (0.5 + 0.035 * j) + ch * 0.13 * math.sin(x / cw * 1.9 + j * 0.45) + ch * 0.05 * math.sin(x / cw * 4.3 + j)
            pts.append(f"{x:.1f},{y:.1f}")
        waves += f'<polyline points="{" ".join(pts)}" fill="none" stroke="url(#wg)" stroke-width="{0.9 * k:.2f}" opacity="{0.34 - j * 0.05:.2f}"/>'
    sparks = ""
    for n, (x, y, s) in enumerate([(.08, .06, 9), (.9, .12, 6), (1.12, .05, 7), (1.86, .09, 10), (2.1, .55, 5), (2.95, .07, 7), (3.15, .5, 5),
                                   (3.9, .1, 9), (4.08, .62, 6), (4.94, .05, 7), (5.2, .5, 5), (5.9, .1, 9), (.5, .97, 6), (2.5, .98, 6), (4.5, .97, 6)]):
        sz = s * k
        sparks += (f'<svg style="position:absolute;left:{x * cw}px;top:{y * ch}px" width="{sz}" height="{sz}" viewBox="0 0 24 24">'
                   f'<path d="M12 0C13 8 16 11 24 12C16 13 13 16 12 24C11 16 8 13 0 12C8 11 11 8 12 0Z" fill="{"#FFC857" if n % 3 else "#fff"}" opacity=".85"/></svg>')
    return (f'<div class="pano" style="left:{-i * cw}px;width:{W}px;background:{bg}">'
            f'<svg style="position:absolute;inset:0" width="{W}" height="{ch}"><defs><linearGradient id="wg" x1="0" x2="1">'
            '<stop offset="0" stop-color="#FF4D8D"/><stop offset=".33" stop-color="#C04CF0"/><stop offset=".66" stop-color="#7C5CFF"/><stop offset="1" stop-color="#FF4D8D"/></linearGradient></defs>'
            f'{waves}</svg>{sparks}</div>'
            f'<div style="position:absolute;inset:0;background-image:url("{NOISE}");background-size:{240 / DSF}px;opacity:.05;mix-blend-mode:overlay"></div>')


def headline(k, top, num, kick, h1, sub, size=31):
    return (f'<div class="head" style="top:{top}px;padding:0 {22 * k}px">'
            f'<div class="kick" style="font-size:{9.5 * k}px"><span class="num" style="width:{22 * k}px;height:{22 * k}px;font-size:{9.5 * k}px">{num}</span>{kick}</div>'
            f'<h1 style="font-size:{size * k}px;margin-top:{10 * k}px">{h1}</h1>'
            f'<p style="font-size:{12.5 * k}px;margin-top:{8 * k}px">{sub}</p></div>')


def device(d, fx, fy, fw, inner_html, rot=0):
    W, H = d["W"], d["H"]
    phone = d["kind"] == "phone"
    b = fw * (0.03 if phone else 0.032)
    sw = fw - 2 * b
    s = sw / W
    sh = H * s
    fh = sh + 2 * b
    R = fw * (0.135 if phone else 0.05)
    cam = (f'<div style="position:absolute;left:50%;top:{10 * s}px;width:{11 * s}px;height:{11 * s}px;margin-left:{-5.5 * s}px;border-radius:50%;background:#050507;'
           f'box-shadow:0 0 0 {1.2 * s}px #1d1b24;z-index:9"></div>' if phone else
           f'<div style="position:absolute;left:50%;top:{-b * .62}px;width:{b * .38}px;height:{b * .38}px;margin-left:{-b * .19}px;border-radius:50%;background:#050507;box-shadow:0 0 0 1px #2a2733"></div>')
    btns = (f'<i style="position:absolute;right:{-b * .45}px;top:{fh * .2}px;width:{b * .5}px;height:{fh * .08}px;border-radius:2px;background:#2e2b38"></i>'
            f'<i style="position:absolute;right:{-b * .45}px;top:{fh * .31}px;width:{b * .5}px;height:{fh * .12}px;border-radius:2px;background:#2e2b38"></i>') if phone else ""
    glow = fw * 0.35
    return (f'<div class="dev" style="left:{fx}px;top:{fy}px;width:{fw}px;height:{fh}px;border-radius:{R}px;padding:{b}px;z-index:4;transform:rotate({rot}deg);'
            f'box-shadow:inset 0 0 0 1px rgba(255,255,255,.16),0 {fw * .1}px {fw * .2}px rgba(0,0,0,.6),0 0 {glow}px rgba(192,76,240,.32)">{btns}'
            f'<div class="scr" style="width:{sw}px;height:{sh}px;border-radius:{R - b}px">{cam if phone else ""}'
            f'<div style="position:absolute;left:0;top:0;transform:scale({s});transform-origin:0 0">{inner_html}</div></div>'
            f'{"" if phone else cam}</div>'), (fx, fy, fw, fh, s)


def fchip(k, icon_html, text, bg="linear-gradient(135deg,#FF4D8D,#C04CF0)", size=1.0):
    z = k * size
    return (f'<div class="fchip" style="gap:{8 * z}px;padding:{6 * z}px {14 * z}px {6 * z}px {6 * z}px;font-size:{11.5 * z}px">'
            f'<span class="dot" style="width:{26 * z}px;height:{26 * z}px;background:{bg}">{icon_html}</span>{text}</div>')


def polaroid(x, y, w, photo, rot, k, cap="", pos="50% 30%", z=6):
    p = w * 0.055
    return (f'<div class="pol" style="left:{x}px;top:{y}px;width:{w}px;padding:{p}px {p}px {p * (3.4 if cap else 1)}px;transform:rotate({rot}deg);z-index:{z}">'
            f'<div class="im" style="aspect-ratio:1/1.12"><img src="{A.P(photo)}" style="object-position:{pos}"></div>'
            + (f'<div style="position:absolute;left:0;right:0;bottom:{p * .55}px;text-align:center;font:{w * .12}px GreatVibes;color:#3a1030">{cap}</div>' if cap else "")
            + '</div>')


def card_float(x, y, w, c, rot, z=3):
    return (f'<div style="position:absolute;left:{x}px;top:{y}px;width:{w}px;transform:rotate({rot}deg);z-index:{z};filter:drop-shadow(0 {w * .08}px {w * .12}px rgba(0,0,0,.6))">'
            f'<div class="poster" style="border-radius:{w * .07}px;box-shadow:0 0 0 1px rgba(255,255,255,.14)">{A.poster(c["kind"], c["ph"], c.get("l1", ""), c.get("l2", ""))}</div></div>')


def ic_k(name, k, size=14, color="#fff", sw=2.3):
    return A.ic(name, size * k, color, sw)


def slide(dname, i):
    d = DEV[dname]
    cw, ch, W, H = d["cw"], d["ch"], d["W"], d["H"]
    k = cw / 360
    fw = d["fwr"] * cw
    top = 30 * k
    fy = 178 * k if d["kind"] == "phone" else 176 * k
    fx = (cw - fw) / 2
    tab = d["kind"] == "tablet"
    floats = ""
    behind = ""

    T = lambda ph, tb: tb if tab else ph          # phone value, tablet value
    F = lambda x, y, html, z=6: f'<div class="float" style="left:{x}px;top:{y}px;z-index:{z}">{html}</div>'
    cs = T(0.9, 0.9)                              # floating chip size
    if i == 0:
        scr = A.template_detail(W, H)
        head = headline(k, top, "01", "Personal song videos", "Their photos.<br><em>Their own song.</em>", "A 15-second video with a brand-new AI song, made just for them.")
        dev, (fx_, fy_, fw_, fh_, s) = device(d, fx, fy, fw, scr)
        L, R = fx, fx + fw
        pw = fw * T(0.36, 0.25)
        floats += polaroid(L - pw * T(0.6, 0.4), fy + fh_ * 0.12, pw, "p2", -10, k, "best day!", "50% 20%")
        floats += polaroid(R - pw * T(0.4, 0.45), fy + fh_ * T(0.25, 0.3), pw * 0.95, "p3", 9, k, "Priya", "50% 25%")
        floats += F(L - fw * T(0.2, 0.12), fy + fh_ * T(0.78, 0.8), fchip(k, ic_k("music", k), "AI song for Priya", size=cs))
    elif i == 1:
        scr = A.home(W, H, d["cols"])
        head = headline(k, top, "02", "Pick a template", "A template for<br><em>every occasion</em>", "Birthday, anniversary and couple videos, ready to make your own.")
        dev, (fx_, fy_, fw_, fh_, s) = device(d, fx, fy, fw, scr)
        L, R = fx, fx + fw
        cwid = fw * T(0.5, 0.32)
        behind += card_float(L - cwid * 0.62, fy + fh_ * 0.2, cwid, A.CARDS[4], -11)
        behind += card_float(R - cwid * 0.38, fy + fh_ * 0.27, cwid, A.CARDS[6], 10)
        floats += F(L - fw * T(0.3, 0.16), fy + fh_ * 0.68, fchip(k, ic_k("cake", k), "Birthday", bg="linear-gradient(135deg,#FF5C8A,#E8344F)", size=cs))
        floats += F(R - fw * T(0.22, 0.14), fy + fh_ * 0.6, fchip(k, ic_k("heart", k), "Couple", size=cs))
    elif i == 2:
        scr = A.details(W, H)
        head = headline(k, top, "03", "Add your photos", "Add photos &amp;<br><em>a few sweet words</em>", "Their best photos, their name and something fun about them.")
        fx = fx + cw * T(0.07, 0.04)
        dev, (fx_, fy_, fw_, fh_, s) = device(d, fx, fy, fw, scr)
        L, R = fx, fx + fw
        pw = fw * T(0.34, 0.22)
        floats += polaroid(L - pw * 0.78, fy + fh_ * 0.12, pw, "p4", -12, k, "", "50% 20%")
        floats += polaroid(L - pw * 0.62, fy + fh_ * 0.40, pw * 0.9, "p5", 7, k, "", "50% 50%")
        floats += polaroid(L - pw * 0.7, fy + fh_ * 0.66, pw * 0.82, "p2", -6, k, "", "50% 20%")
        floats += F(R - fw * T(0.45, 0.34), fy + fh_ * T(0.555, 0.71 if dname == "tablet-7" else 0.655), fchip(k, ic_k("check", k, 14, "#06210F", 3), "Photos ready", bg="#2BD97C", size=cs))
    elif i == 3:
        scr = A.song(W, H)
        head = headline(k, top, "04", "Make the song", "An <em>AI song</em><br>made only for them", "Pick the language, music style, mood and singer.")
        dev, (fx_, fy_, fw_, fh_, s) = device(d, fx, fy, fw, scr)
        L, R = fx, fx + fw
        b = (fw - W * s) / 2
        cwd, x0 = A.col(W, 600)
        inner = cwd - 40
        sc = s * T(1.28, 1.14)
        cx = fx + b + (x0 + 20 + inner / 2) * s
        cy = fy + b + (98 + 66) * s
        floats += (f'<div class="float" style="left:{cx - inner / 2 * sc}px;top:{cy - 66 * sc}px;transform:scale({sc});transform-origin:0 0;'
                   f'filter:drop-shadow(0 18px 30px rgba(0,0,0,.65)) drop-shadow(0 0 24px rgba(192,76,240,.45))">{A.player_card(w=inner, played=.62)}</div>')
        for j, (xx, yy, sz, c) in enumerate([(-.13, .42, 34, "#FF4D8D"), (-.09, .62, 26, "#7C5CFF"), (-.15, .8, 30, "#FFC857")]):
            g = sz * k
            floats += (f'<div class="float" style="left:{L + fw * xx * T(1, .7)}px;top:{fy + fh_ * yy}px;width:{g}px;height:{g}px;border-radius:50%;background:{c};'
                       f'display:flex;align-items:center;justify-content:center;box-shadow:0 10px 24px rgba(0,0,0,.45);transform:rotate({-12 + j * 12}deg)">'
                       f'{A.ic("music", g * .52, "#2A1A00" if c == "#FFC857" else "#fff", 2.4)}</div>')
    elif i == 4:
        scr = A.making(W, H)
        head = headline(k, top, "05", "We make it for you", "Sit back,<br><em>we make the video</em>", "Your photos, synced to the beat of your song.")
        dev, (fx_, fy_, fw_, fh_, s) = device(d, fx, fy, fw, scr)
        L, R = fx, fx + fw
        floats += F(L - fw * T(0.25, 0.12), fy + fh_ * T(0.12, 0.1), fchip(k, ic_k("check", k, 14, "#06210F", 3), "Song added", bg="#2BD97C", size=cs))
        floats += F(R - fw * T(0.3, 0.26), fy + fh_ * T(0.4, 0.36), fchip(k, ic_k("music", k), "On the beat", size=cs))
    else:
        scr = A.share(W, H)
        head = headline(k, top, "06", "Share the love", "Share it in <em>HD</em><br>in one tap", "Send it on WhatsApp, Instagram and more. No watermark.")
        dev, (fx_, fy_, fw_, fh_, s) = device(d, fx, fy, fw, scr)
        L, R = fx, fx + fw
        g = 58 * k
        floats += (f'<div class="float" style="left:{R - g * 0.55}px;top:{fy + fh_ * 0.1}px;width:{g}px;height:{g}px;border-radius:50%;'
                   f'background:linear-gradient(140deg,#FFE29A,#FFC857 50%,#E8A23A);display:flex;flex-direction:column;align-items:center;justify-content:center;'
                   f'color:#2A1A00;box-shadow:0 14px 30px rgba(0,0,0,.5),0 0 30px rgba(255,200,87,.45);transform:rotate(10deg)">'
                   f'<b style="font:800 {19 * k}px/1 Baloo">HD</b><span style="font:700 {7.5 * k}px Inter;letter-spacing:.06em">1080p</span></div>')
        floats += F(L - fw * T(0.25, 0.12), fy + fh_ * T(0.2, 0.2), fchip(k, ic_k("check", k, 14, "#06210F", 3), "No watermark", bg="#2BD97C", size=cs))
        floats += F(R - fw * T(0.27, 0.3), fy + fh_ * T(0.36, 0.34), fchip(k, ic_k("download", k), "Save to gallery", size=T(.85, .9)))
    body = (f'<div class="canvas" style="width:{cw}px;height:{ch}px">{pano(cw, ch, k, i)}{head}{behind}{dev}{floats}</div>')
    return page(body), (cw, ch)


def page(body):
    return f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>{body}</body></html>'


def feature():
    cw, ch = 1024, 500
    k = 2.2
    d = dict(W=392, H=850, kind="phone")
    dev, _ = device(d, 690, 70, 230, A.template_detail(392, 850), rot=6)
    behind = card_float(575, 125, 145, A.CARDS[2], -9) + card_float(880, 150, 140, A.CARDS[3], 12)
    floats = polaroid(905, 20, 92, "p2", 10, 1.4, "", "50% 20%")
    floats += (f'<div class="float" style="left:600px;top:380px">' + fchip(1.5, A.ic("music", 20, "#fff", 2.3), "AI song for Priya") + '</div>')
    left = (f'<div style="position:absolute;left:64px;top:70px;z-index:5">'
            f'<div style="display:flex;align-items:center;gap:12px">{A.gmark(58)}<span style="font:800 40px Inter;letter-spacing:-1.5px">geetzy</span></div>'
            f'<div class="head" style="position:static;text-align:left;margin-top:34px"><h1 style="font-size:54px">Song videos made<br><em>just for them</em></h1>'
            f'<p style="font-size:21px;margin-top:16px">Photos + names + a brand-new AI song.<br>Birthday &middot; Anniversary &middot; Couple</p></div></div>')
    body = f'<div class="canvas" style="width:{cw}px;height:{ch}px">{pano(cw * 1.0, ch, k * .9, 0)}{left}{behind}{dev}{floats}</div>'
    return page(body), (cw, ch)


def render(html, size, out, dsf):
    out.parent.mkdir(parents=True, exist_ok=True)
    f = BUILD / (out.parent.name + "_" + out.stem + ".html")
    f.write_text(html, encoding="utf-8")
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files",
                    f"--force-device-scale-factor={dsf}", f"--window-size={size[0]},{size[1]}", "--virtual-time-budget=6000",
                    f"--screenshot={out}", f.as_uri()], check=True, capture_output=True, timeout=180)
    return out


if __name__ == "__main__":
    want = sys.argv[1:] or ["phone", "tablet-7", "tablet-10", "feature", "icon"]
    names = ["01-their-own-song", "02-every-occasion", "03-photos-and-words", "04-ai-song", "05-we-make-it", "06-share-in-hd"]
    jobs = []
    for dn in want:
        if dn in DEV:
            for i in range(N):
                html, size = slide(dn, i)
                jobs.append((html, size, FINAL / dn / f"{names[i]}.png", DSF))
        elif dn == "feature":
            html, size = feature()
            jobs.append((html, size, FINAL / "feature-graphic" / "feature-graphic-1024x500.png", 1))
    with ThreadPoolExecutor(4) as ex:
        for o in ex.map(lambda j: render(*j), jobs):
            print("ok", o.relative_to(ROOT))
    if "icon" in want:
        from PIL import Image
        src = ROOT.parents[1] / "mobile/assets/images/icon.png"
        (FINAL / "icon").mkdir(parents=True, exist_ok=True)
        Image.open(src).convert("RGBA").resize((512, 512), Image.LANCZOS).save(FINAL / "icon" / "icon-512.png", optimize=True)
        print("ok final/icon/icon-512.png")
