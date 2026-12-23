"""Promo v4 ("The gift nobody else is giving") voice-over script, unchanged from the brief.
LINES = (tts text, caption text): Hindi words in Devanagari for a natural accent, English words in Latin, "Geetzy" stays Latin."""
LINES = [
    ("Birthday party आ रही है... पर gift क्या देना है, अभी तक decide नहीं हुआ?",
     "Birthday party aa rahi hai... par gift kya dena hai, abhi tak decide nahi hua?"),
    ("रुको! इस बार कुछ ऐसा दो, जो सिर्फ़ तुम्हारी तरफ़ से हो।", "Ruko! Is baar kuch aisa do, jo sirf tumhari taraf se ho."),
    ("Create करो Geetzy के साथ!", "Create karo Geetzy ke saath!"),
    ("बस अपना favourite birthday template चुनो, photos add करो और नाम personalise करो।",
     "Bas apna favourite birthday template chuno, photos add karo aur naam personalise karo."),
    ("AI से एक personalised birthday song बनाओ, या फिर अपना favourite गाना add करो!",
     "AI se ek personalised birthday song banao, ya phir apna favourite gaana add karo!"),
    ("ना editing का tension, ना complicated software. बस कुछ clicks!", "Na editing ka tension, na complicated software. Bas kuch clicks!"),
    ("और बस! तुम्हारा personalised birthday video-song gift बिल्कुल ready!", "Aur bas! Tumhara personalised birthday video-song gift bilkul ready!"),
    ("Preview करो, और share कर दो!", "Preview karo, aur share kar do!"),
    ("Geetzy. Gift करो एक memory!", "Geetzy. Gift karo ek memory!"),
]
for t, c in LINES:
    assert len(t.split()) == len(c.split()), (t, c)
