"""Take B: the system picker, already searched for "love_" in grid view (only our 10 photos are on screen) -> select all 10
(real finger taps, phone.ftap) -> Select -> the photos fill the details mosaic."""
import time, phone
XS, YS = (216, 540, 861), (684, 1005, 1326, 1650)
CELLS = [(XS[i % 3], YS[i // 3]) for i in range(10)]
with phone.Record("b_photos"):
    time.sleep(1.0)
    phone.ftap(*CELLS[0], hold=0.9); time.sleep(0.6)
    for x, y in CELLS[1:]: phone.ftap(x, y); time.sleep(0.32)
    time.sleep(0.8)
    phone.ftap(843, 147); time.sleep(7.0)                    # Select -> back in Geetzy, photos load into the mosaic
phone.shot("b_end")
