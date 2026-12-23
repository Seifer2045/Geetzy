"""Take D: play the real song, Use this song -> making screen -> preview (real Shotstack render)."""
import time, phone
with phone.Record("d_making"):
    time.sleep(1.2)
    phone.tap("1240,570" if False else "247,577"); time.sleep(5.0)   # play (waveform moves)
    phone.tap("247,577"); time.sleep(1.0)                             # pause
    phone.tap("540,2128")                                             # Use this song
    t0 = time.time()
    for i in range(40):
        time.sleep(4); phone.shot(f"d_wait{i:02d}")
        try: labels = [n[0] for n in phone.nodes()]
        except SystemExit: continue
        if any("HD" in l or "Replay" in l for l in labels) and time.time() - t0 > 10:
            print("preview after", round(time.time() - t0), "s"); time.sleep(4); break
phone.shot("d_end")
