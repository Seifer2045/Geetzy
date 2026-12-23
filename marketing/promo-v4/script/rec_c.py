"""Take C: AI song steps (About / Sound / Feel / Idea) -> Make my song (real ElevenLabs song) -> song ready."""
import time, phone

def tap_text(t, wait=0.8):
    for _ in range(4):
        try:
            hits = [n for n in phone.nodes() if n[0] == t and n[1] > 0]
            if hits: _, x, y = hits[0]; phone.tap(f"{x},{y}"); time.sleep(wait); return
        except SystemExit: pass
        time.sleep(0.6)
    raise SystemExit(f"not found: {t}")

def step2_choices():
    labels = [n[0] for n in phone.nodes()]
    print("step 2:", labels)

with phone.Record("c_song"):
    time.sleep(1.2)
    tap_text("Friend"); tap_text("Funny", 0.5); tap_text("Loves dancing", 0.9)
    tap_text("Next", 1.6)
    labels = [n[0] for n in phone.nodes()]
    for want in ("Bollywood pop", "Bollywood", "Party"):
        if want in labels: tap_text(want, 1.0); break
    tap_text("Next", 1.6)
    tap_text("Next", 1.6)
    hits = [n for n in phone.nodes() if "idea" in n[0].lower() or "e.g." in n[0].lower()]
    print("step 4:", [n[0] for n in phone.nodes()])
    phone.shot("c_step4")
time.sleep(0.5)
