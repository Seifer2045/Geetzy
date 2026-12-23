"""Take R5: replay preview, unlock HD (free on this test account) -> making HD -> share screen. Nothing is sent."""
import time, phone
with phone.Record("r5_share"):
    time.sleep(1.5)
    phone.tap("540,740"); time.sleep(6.0)        # tap the preview card (replay)
    phone.tap("540,1970")                         # get HD
    for i in range(24):
        time.sleep(5); phone.shot(f"r5_wait{i:02d}")
phone.shot("r5_end")
