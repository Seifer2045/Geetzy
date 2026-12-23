"""Take R6b: pick Our Song.mp3 (search result only) -> song card with waveform -> trim screen."""
import time, phone
with phone.Record("r6_upload"):
    time.sleep(1.0)
    phone.sh("input keyevent 66"); time.sleep(4.0)    # pick the focused file
    phone.shot("r6_after_pick")
    time.sleep(2.0)
phone.shot("r6_after2")
