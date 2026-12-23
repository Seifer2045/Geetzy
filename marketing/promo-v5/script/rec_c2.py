"""Take C2: the making screen from where take C stopped -> 100% -> the preview screen."""
import time, phone
with phone.Record("c2_making"):
    t0 = time.time()
    while time.time() - t0 < 170:
        time.sleep(4)
        try: txt = " ".join(t for t, _, _ in phone.nodes())
        except BaseException: continue
        if "Pay" in txt or "Here’s" in txt or "Here's" in txt: break
    time.sleep(6.0)
phone.shot("c2_end")
