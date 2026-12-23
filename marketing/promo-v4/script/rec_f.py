"""Take F: own song. F1 = song screen, tap "My song" -> upload panel (recording stops before the picker opens).
F2 (after the file is picked, unrecorded) = song card with title + waveform -> "I own this song" -> Next: trim song -> trim screen."""
import sys, time, phone
if sys.argv[1] == "f1":
    with phone.Record("f1_mysong"):
        time.sleep(1.5)
        phone.tap("775,361"); time.sleep(2.8)
    phone.shot("f1_end")
else:
    with phone.Record("f2_trim"):
        time.sleep(2.0)
        n = {t: (x, y) for t, x, y in phone.nodes()}
        k = next(t for t in n if t.startswith("I own this song"))
        x, y = n[k]; phone.tap(f"{x},{y}"); time.sleep(1.3)
        phone.tap("540,2110"); time.sleep(5.0)
    phone.shot("f2_end")
