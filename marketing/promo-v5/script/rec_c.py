"""Take C: Continue -> song screen (Template song: Camera Love Story's own song) -> play it -> Use this song -> uploading photos
-> the real making screen -> preview of the finished video. Stops a few seconds after the preview screen appears."""
import time, phone
with phone.Record("c_making"):
    time.sleep(1.0)
    phone.tap("540,2110"); time.sleep(2.6)                   # Continue -> the song screen
    phone.tap("160,768"); time.sleep(4.0)                    # play the template song
    phone.tap("160,768"); time.sleep(0.8)                    # pause
    phone.tap("540,2110"); t0 = time.time()                  # Use this song
    while time.time() - t0 < 160:
        time.sleep(4)
        try: txt = " ".join(t for t, _, _ in phone.nodes())
        except Exception: continue
        if "Pay" in txt or "Here’s" in txt or "Here's" in txt: break
    time.sleep(6.0)
phone.shot("c_end")
