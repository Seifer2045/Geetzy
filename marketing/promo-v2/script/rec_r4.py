"""Take R4: play the song, Use this song -> making screen -> preview (real render)."""
import time, phone
with phone.Record("r4_making"):
    time.sleep(1.2)
    phone.tap("160,577"); time.sleep(5.0)       # play the real song (waveform moves)
    phone.tap("160,577"); time.sleep(1.0)       # pause
    phone.tap("540,2128")                        # Use this song
    for i in range(30):
        time.sleep(5); phone.shot(f"r4_wait{i:02d}")
phone.shot("r4_end")
