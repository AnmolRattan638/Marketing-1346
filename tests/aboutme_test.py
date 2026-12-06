"""The reel writer reads what we build and why choose us from config/about_me.json, with no price and no result."""
import os, sys, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from src import aboutme

b = aboutme.block("website")
assert b.startswith("WHAT WE BUILD AND WHY CHOOSE US") and "booking engine" in b and "enquiry form" in b, b
assert aboutme.block("chatbot") == "" and aboutme.block("") == ""                    # no points for a service = no block
assert not re.search(r"₹|\brs\b|\$|\bprice|\bfree\b|\bguarantee|\brank", " ".join(aboutme.points("website")), re.I), b      # nothing the writer could turn into a price or a promise
import json
d = json.load(open(aboutme.PATH, encoding="utf-8"))
w = d["built"]["websites"]
assert w["different"] and all(x.get("say") for x in w["different"]) and d["offer"]
blob = json.dumps([{k: v for k, v in w.items() if k != "never_imply"}, d["offer"], d["reel_why_us"]["website"]], ensure_ascii=False)      # never_imply lists the banned words on purpose
assert not re.search(r"₹|\$|\brs\.? ?\d|\bprice|\bfree\b|\bguarantee|\brank|\bconverted\b", blob, re.I), re.findall(r"₹|\$|price|free|guarantee|rank|converted", blob, re.I)   # no price, no result, no ranking promise anywhere in the websites facts
assert any(x.get("check_me") for x in w["different"]) and w["never_imply"]                # the unproven booking-engine points stay flagged, with their limits
assert "I connect the site to a real booking engine" not in blob                           # never worded as a client capability already proven
print("aboutme ok")
