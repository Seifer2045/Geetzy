"""Take R3: song steps 1-4 -> Make my song (real, approved) -> song ready."""
import time, phone
with phone.Record("r3_song"):
    time.sleep(1.5)
    phone.tap("201,1366"); time.sleep(0.9)                 # Friend
    phone.tap("200,1833"); time.sleep(0.6)                 # Funny
    phone.tap("646,1833"); time.sleep(1.0)                 # Foodie
    phone.tap("540,2128"); time.sleep(1.6)                 # Next
    phone.tap("277,1662"); time.sleep(1.2)                 # Bollywood pop
    phone.tap("632,2128"); time.sleep(1.6)                 # Next
    phone.tap("429,1355"); time.sleep(0.8)                 # Filmy mood
    phone.tap("205,1355"); time.sleep(0.8)                 # back to Happy
    phone.tap("632,2128"); time.sleep(1.6)                 # Next
    phone.tap("540,1400"); time.sleep(1.2)                 # idea box
    for w in "make it fun and mention her love for chai".split(): phone.text(w + " "); time.sleep(0.12)
    time.sleep(0.8); phone.back(); time.sleep(1.0)
    phone.tap("632,2128")                                  # Make my song
    for i in range(14):
        time.sleep(5); phone.shot(f"r3_wait{i:02d}")
    time.sleep(2)
phone.shot("r3_end")
