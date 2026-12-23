"""Take B: details screen with Priya's 8 photos -> make photo 2 the cover -> type the name Priya -> fun fact chip."""
import time, phone
with phone.Record("b_details"):
    time.sleep(1.2)
    phone.tap("654,870"); time.sleep(1.8)                  # photo 2 -> cover
    phone.swipe(540, 1500, 540, 950, 700); time.sleep(1.2)
    n = {t: (x, y) for t, x, y in phone.nodes()}
    x, y = n["Chotu, Pari, Golu"]; phone.tap(f"{x},{y}"); time.sleep(1.0)
    for ch in "Priya": phone.text(ch); time.sleep(0.22)
    time.sleep(0.8); phone.back(); time.sleep(1.0)
    n = {t: (x, y) for t, x, y in phone.nodes()}
    x, y = n["Loves chai"]; phone.tap(f"{x},{y}"); time.sleep(1.5)
phone.shot("b_end")
