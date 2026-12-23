"""Take C2: type an idea -> Make my song (real ElevenLabs song, one per flow) -> wait until the song is ready."""
import time, phone
with phone.Record("c2_make"):
    time.sleep(1.2)
    phone.tap("540,1400"); time.sleep(1.0)
    for w in "make it a fun dance party song".split(): phone.text(w + " "); time.sleep(0.12)
    time.sleep(0.8); phone.back(); time.sleep(1.0)
    phone.tap("632,2128")                                  # Make my song
    t0 = time.time()
    for i in range(30):
        time.sleep(4); phone.shot(f"c2_wait{i:02d}")
        try:
            labels = [n[0] for n in phone.nodes()]
        except SystemExit:
            continue
        if "Use this song" in labels:
            print("ready after", round(time.time() - t0), "s"); time.sleep(2.5); break
phone.shot("c2_end")
