"""Take A: Home (header scrolled away) -> Birthday occasion -> scroll -> long-press Birthday Pop Collage (its preview plays)
-> open it -> full-screen preview -> close -> Continue."""
import time, phone
with phone.Record("a_browse"):
    time.sleep(1.2)
    phone.tap("162,735"); time.sleep(2.4)                    # Birthday occasion
    phone.swipe(540, 1700, 540, 900, 900); time.sleep(1.4)    # scroll the birthday templates
    phone.swipe(291, 1750, 291, 1750, 3200); time.sleep(0.6) # long-press: the card's preview plays
    phone.tap("291,1750"); time.sleep(3.0)                   # open Birthday Pop Collage
    phone.tap("540,750"); time.sleep(4.5)                    # its preview, full screen
    phone.tap("112,168"); time.sleep(1.5)                    # close
    phone.tap("540,2128"); time.sleep(2.0)                   # Continue
phone.shot("a_end")
