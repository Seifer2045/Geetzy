"""Take R6a: song screen of a shared-song template -> tap My song (upload panel)."""
import time, phone
with phone.Record("r6_mysong"):
    time.sleep(1.5)
    phone.tap("775,362"); time.sleep(3.0)
phone.shot("r6_upload")
