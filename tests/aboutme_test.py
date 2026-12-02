"""The reel writer reads what we build and why choose us from config/about_me.json, with no price and no result."""
import os, sys, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from src import aboutme

b = aboutme.block("website")
assert b.startswith("WHAT WE BUILD AND WHY CHOOSE US") and "booking engine" in b and "enquiry form" in b, b
assert aboutme.block("chatbot") == "" and aboutme.block("") == ""                    # no points for a service = no block
assert not re.search(r"₹|\brs\b|\$|\bprice|\bfree\b|\bguarantee|\brank", " ".join(aboutme.points("website")), re.I), b      # nothing the writer could turn into a price or a promise
print("aboutme ok")
