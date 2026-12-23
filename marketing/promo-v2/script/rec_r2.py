"""Take R2a: make the group photo the cover, type the name Priya letter by letter."""
import time, phone
with phone.Record("r2_details"):
    time.sleep(1.5)
    phone.tap("656,1022"); time.sleep(2.0)          # group photo -> cover
    phone.tap("540,1671"); time.sleep(1.5)          # nickname field
    for ch in "Priya": phone.text(ch); time.sleep(0.28)
    time.sleep(1.2); phone.back(); time.sleep(1.5)
phone.shot("r2_end")
