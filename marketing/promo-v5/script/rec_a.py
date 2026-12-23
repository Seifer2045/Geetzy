"""Take A: Home (header scrolled away) -> Couple occasion -> scroll -> long-press Camera Love Story (its preview plays on the card)
-> open it -> full-screen preview -> close -> Continue (who-for sheet)."""
import time, phone
with phone.Record("a_browse"):
    time.sleep(1.2)
    phone.tap("657,720"); time.sleep(2.6)                    # Couple occasion
    phone.swipe(540, 1700, 540, 1100, 900); time.sleep(1.4)   # scroll the couple templates
    phone.swipe(789, 1230, 789, 1230, 3000); time.sleep(0.6) # long-press: the card's preview plays
    phone.tap("789,1230"); time.sleep(3.0)                   # open Camera Love Story
    phone.tap("540,750"); time.sleep(6.0)                    # its preview, full screen
    phone.tap("112,168"); time.sleep(1.5)                    # close
    phone.tap("540,2110"); time.sleep(2.0)                   # Continue
phone.shot("a_end")
