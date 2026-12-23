"""Promo v5 ("Camera Love Story") voice-over script, unchanged from the brief.
LINES = (tts text, caption text): Hindi words in Devanagari for a natural accent, English words in Latin, "Geetzy" stays Latin."""
LINES = [
    ("Party के best moments... बस gallery में पड़े रहने के लिए हैं?",
     "Party ke best moments... bas gallery mein pade rehne ke liye hain?"),
    ("उन्हें एक beautiful story बना दो, जो बार-बार देखने का मन करे।",
     "Unhe ek beautiful story bana do, jo baar-baar dekhne ka mann kare."),
    ("Meet Geetzy!", "Meet Geetzy!"),
    ("Geetzy पर Couple templates में जाओ, Camera Love Story चुनो, और अपनी favourite photos add करो।",
     "Geetzy par Couple templates mein jao, Camera Love Story chuno, aur apni favourite photos add karo."),
    ("वो candid smiles, crazy dance moments, और साथ बिताए हर special पल...",
     "Woh candid smiles, crazy dance moments, aur saath bitaye har special pal..."),
    ("Editing का कोई झंझट नहीं। बस कुछ taps, और video ready!", "Editing ka koi jhanjhat nahi. Bas kuch taps, aur video ready!"),
    ("और देखो... तुम्हारी photos अब एक beautiful Camera Love Story बन गई!",
     "Aur dekho... tumhari photos ab ek beautiful Camera Love Story ban gayi!"),
    ("Preview करो, और अपनी story share कर दो!", "Preview karo, aur apni story share kar do!"),
    ("Geetzy. हर moment की अपनी एक story!", "Geetzy. Har moment ki apni ek story!"),
]
for t, c in LINES:
    assert len(t.split()) == len(c.split()), (t, c)
