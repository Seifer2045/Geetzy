"""Take E: replay the preview, get HD (no real payment: test account) -> making HD -> share screen. Nothing is sent."""
import time, phone
with phone.Record("e_share"):
    time.sleep(1.5)
    phone.tap("540,740"); time.sleep(7.0)        # tap the preview card (replay)
    phone.tap("540,1970")                         # get HD
    t0 = time.time()
    for i in range(30):
        time.sleep(4); phone.shot(f"e_wait{i:02d}")
        try: labels = [n[0] for n in phone.nodes()]
        except SystemExit: continue
        if "Save" in labels or "More" in labels:
            print("share after", round(time.time() - t0), "s"); time.sleep(5); break
phone.shot("e_end")
