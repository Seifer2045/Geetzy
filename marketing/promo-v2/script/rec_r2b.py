"""Take R2b: fun-fact chip, Continue -> song screen opens."""
import time, phone
with phone.Record("r2b_chip"):
    time.sleep(1.2)
    phone.tap("262,1797"); time.sleep(1.8)
    phone.tap("540,2128"); time.sleep(3.0)
phone.shot("song0")
