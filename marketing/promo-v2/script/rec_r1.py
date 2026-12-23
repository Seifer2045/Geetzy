"""Take R1: Explore -> Birthday Pop Collage -> preview plays -> Continue -> Someone else."""
import time, phone
for _ in range(4): phone.swipe(540, 700, 540, 1800, 300); time.sleep(0.4)   # back to the top (not recorded)
time.sleep(1.5)
with phone.Record("r1_template"):
    time.sleep(1.5)
    for _ in range(4): phone.swipe(540, 1750, 540, 750, 900); time.sleep(0.7)
    time.sleep(1.0)
    phone.tap("790,1150"); time.sleep(3.0)       # template screen
    phone.tap("540,750"); time.sleep(6.0)        # full-screen preview plays
    phone.tap("112,168"); time.sleep(1.5)        # close
    phone.tap("540,2128"); time.sleep(2.2)       # Continue -> who-for sheet
    phone.tap("794,1950"); time.sleep(2.5)       # Someone else
phone.shot("r1_end")
