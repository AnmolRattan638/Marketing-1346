"""Offline: the reel-script gates added after the 11 Dec review: no repeated beats, no dangling 'pehla/teesra', a real product walkthrough, no fact that argues against
the service, and one fixed CTA for every service."""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.agents import scriptwriter as S

SV = {x["id"]: x for x in json.loads((ROOT / "config" / "services.json").read_text(encoding="utf-8"))["services"]}
LEAD = SV["lead_gen"]
SHEET = {"facts": [{"id": "f1", "claim": "82% professionals delete cold messages"}]}

BAD = [{"beat": "pain", "line": "Maine 5 businesses ko WhatsApp kiya. 4 ne reply nahi diya. Kya aapke saath hota hai?"},
       {"beat": "poke", "line": "Maine gym ko message kiya. 23 November tak reply nahi aaya."},
       {"beat": "rehook", "line": "Pehla simple hai. Teesra sabse zyada miss hota hai?"},
       {"beat": "fix", "line": "LocalSignal se roz Excel sheet milti hai. Ismein business contact hota hai."},
       {"beat": "payoff", "line": "82% professionals cold message delete kar dete hain. Outreach kaam nahi karega.", "facts": ["f1"]},
       {"beat": "recap", "line": "Yahi wajah hai. Gym har roz lead lose karta hai."},
       {"beat": "cta", "line": "Comment LEADS likho. Main checklist DM karunga."}]
assert [p for p in S.repeat_problems(BAD) if p.startswith("poke")], "mistake 1: the problem beat repeats the hook"
assert [p for p in S.dangling_problems(BAD) if "Pehla" in p], "mistake 2: 'Pehla simple hai, Teesra...' points at nothing"
assert [p for p in S.walkthrough_problems(BAD, LEAD)], "mistake 3: no walkthrough"
assert [p for p in S.never_say_problems(BAD, SHEET, LEAD) if p.startswith("payoff")], "mistake 5: the payoff argues against lead generation"

GOOD = [{"beat": "pain", "line": "A gym owner I messaged on WhatsApp never replied."},
        {"beat": "poke", "line": "Message delivered on 29 June, still no reply by 23 November, so that lead is simply gone."},
        {"beat": "rehook", "line": "Kya ho agar aapko har din nayi leads ki sheet mile? Kaise? Step by step batata hoon."},
        {"beat": "fix", "line": "LocalSignal mera personal software hai, jo maine freelancers aur agencies ke liye design kiya hai."},
        {"beat": "payoff", "line": "Aapko bas website par jana hai, signup karna hai, aur apni profession aur client type likhna hai."},
        {"beat": "recap", "line": "Sheet mein business ka naam, address, phone, website, pitch angle aur Instagram, LinkedIn, Facebook links milte hain."},
        {"beat": "cta", "line": "Comment LEADS and I'll set you up personally."}]
for f in (S.repeat_problems(GOOD), S.dangling_problems(GOOD), S.never_say_problems(GOOD, {"facts": []}, LEAD), S.walkthrough_problems(GOOD, LEAD)):
    assert f == [], f

# a named list is fine; a count word with the noun is fine
assert S.dangling_problems([{"beat": "rehook", "line": "Teen galtiyan hain. Teesri galti sabse zyada log karte hain."}]) == []
# the fixed ask, for every service, written by code
for sid, kw in (("lead_gen", "LEADS"), ("website", "WEBSITE"), ("chatbot", "CHATBOT"), ("animated_ads", "ADS")):
    assert SV[sid]["dm_keyword"] == kw, (sid, SV[sid]["dm_keyword"])
    sc = {"beats": [{"beat": "pain", "line": "x"}, {"beat": "cta", "line": "Comment LEADS likho. The full breakdown is in today's carousel."}]}
    S.set_cta(sc, SV[sid])
    assert sc["cta"] == sc["beats"][-1]["line"] == f"Comment {kw} and I'll set you up personally.", sc
assert S.tease_carousel({"beats": [{"beat": "cta", "line": "Comment LEADS and I'll set you up personally."}]}) is False
# a product service is always written with the walkthrough style; the walkthrough steps live on the payoff, not the fix
assert S.BY_ID["product-walkthrough"]["beats"] == ["pain", "poke", "rehook", "fix", "payoff", "recap", "cta"]
print("script clarity test OK")
