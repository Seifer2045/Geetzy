"""Use the system file picker WITHOUT capturing it: no screenshots, and from its text dump only our own file names
(priya_*, song file) and the picker's own buttons are ever printed or used."""
import re, sys, time, phone
UI = {"Search", "Select", "SELECT", "Open", "OPEN", "Done", "DONE", "More options", "Show roots", "Grid view", "List view"}
def safe_nodes():
    return [n for n in phone.nodes() if n[0] in UI or re.match(r"(priya_|Priya Birthday|Our Song)", n[0])]
if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for n in safe_nodes(): print(n)
