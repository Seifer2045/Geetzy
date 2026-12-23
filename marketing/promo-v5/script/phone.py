"""Drive the Geetzy app on the USB phone for the promo captures (adb): screenshots, taps by visible text, screen recording.
   python phone.py demo on|off        clean status bar (9:41, full battery, Wi-Fi) / back to normal
   python phone.py shot <name>        screenshot -> device/<name>.png
   python phone.py texts              list visible texts with their centre (from uiautomator)
   python phone.py tap <text|x,y>     tap a visible text (first match) or a point
"""
import pathlib, re, subprocess, sys, time

ADB = r"C:\Android\Sdk\platform-tools\adb.exe"
OUT = pathlib.Path(__file__).resolve().parents[1] / "device"

def adb(*a, binary=False, check=True):
    r = subprocess.run([ADB, *a], capture_output=True, check=check)
    return r.stdout if binary else r.stdout.decode("utf-8", "replace")

def sh(cmd): return adb("shell", cmd)

def demo(on=True):
    b = lambda c: sh(f"am broadcast -a com.android.systemui.demo -e command {c}")
    if not on: b("exit"); return
    sh("settings put global sysui_demo_allowed 1")
    b("enter"); b("clock -e hhmm 0941"); b("battery -e level 100 -e plugged false")
    b("network -e wifi show -e level 4 -e mobile hide"); b("notifications -e visible false")

def guard():
    """Never touch or capture another app: stop unless Geetzy is in front."""
    top = sh("dumpsys activity activities | grep mResumedActivity")
    allowed = ("com.geetzy.app", "documentsui", "providers.media", "photopicker")   # the app + system file/photo pickers it opens
    if not any(a in top for a in allowed):
        raise SystemExit("Geetzy is not in front on the phone; stopping (nothing tapped or captured).")

def shot(name):
    guard()
    p = OUT / f"{name}.png"; p.write_bytes(adb("exec-out", "screencap", "-p", binary=True)); return p

def nodes():
    guard()
    sh("rm -f /sdcard/ui.xml")                      # never read a stale dump
    if "dumped to" not in sh("uiautomator dump /sdcard/ui.xml"):
        raise SystemExit("uiautomator dump failed (app not idle); use coordinates")
    xml = adb("exec-out", "cat", "/sdcard/ui.xml"); sh("rm -f /sdcard/ui.xml")
    out = []
    for m in re.finditer(r'<node [^>]*?text="([^"]*)"[^>]*?content-desc="([^"]*)"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', xml):
        t, d, x0, y0, x1, y1 = m.groups()
        label = t or d
        if label: out.append((label, (int(x0) + int(x1)) // 2, (int(y0) + int(y1)) // 2))
    return out

def tap(target, nth=0):
    guard()
    if re.fullmatch(r"\d+,\d+", target):
        x, y = map(int, target.split(",")); sh(f"input tap {x} {y}"); return x, y
    hits = [n for n in nodes() if n[0].strip() == target] or [n for n in nodes() if target.lower() in n[0].lower()]
    if not hits: raise SystemExit(f"text not found: {target}")
    _, x, y = hits[min(nth, len(hits) - 1)]; sh(f"input tap {x} {y}"); return x, y

def swipe(x0, y0, x1, y1, ms=400): guard(); sh(f"input swipe {x0} {y0} {x1} {y1} {ms}")
def text(s): guard(); sh("input text " + s.replace(" ", "%s"))
def back(): sh("input keyevent 4")

class Record:
    """Screen recording on the phone (max 180 s), pulled to device/<name>.mp4 on stop."""
    def __init__(self, name): self.name = name
    def __enter__(self):
        sh("rm -f /sdcard/rec.mp4")
        self.p = subprocess.Popen([ADB, "shell", "screenrecord", "--bit-rate", "24000000", "/sdcard/rec.mp4"])
        time.sleep(1.2); return self
    def __exit__(self, *a):
        time.sleep(0.8)
        subprocess.run([ADB, "shell", "pkill", "-INT", "screenrecord"])
        self.p.wait(timeout=20); time.sleep(1.5)
        adb("pull", "/sdcard/rec.mp4", str(OUT / f"{self.name}.mp4"))

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1]
    if cmd == "demo": demo(sys.argv[2] == "on")
    elif cmd == "shot": print(shot(sys.argv[2]))
    elif cmd == "texts":
        for n in nodes(): print(n)
    elif cmd == "tap": print(tap(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 0))

TOUCH = "/dev/input/event2"   # synaptics touchscreen (1080x2280, same as the screen): real finger events, for the system picker

def ftap(x, y, hold=0.06):
    """A real finger tap (the picker ignores `input tap`, which has no finger tool type)."""
    guard()
    d = f"sendevent {TOUCH}"
    down = f"{d} 3 57 4242; {d} 3 53 {x}; {d} 3 54 {y}; {d} 3 48 6; {d} 1 330 1; {d} 0 0 0"
    up = f"{d} 3 57 -1; {d} 1 330 0; {d} 0 0 0"
    sh(f"{down}; sleep {hold}; {up}")
