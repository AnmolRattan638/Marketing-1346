import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "video-agent"))
from src import marketingskills as m
from src import contentskills as cs

SV = {s["id"]: s for s in json.load(open(ROOT / "config/services.json"))["services"]}
CHATBOT, WEBSITE, LG = SV["chatbot"], SV["website"], SV["lead_gen"]


def script(cta="Comment CHATBOT likho. Main aapko setup kaise chalega, step by step bhejunga.", hook="Raat 11 baje customer ne WhatsApp kiya, reply nahi mila", extra=""):
    return {"beats": [{"beat": "pain", "line": hook + extra, "screen": "Raat 11 baje reply?"}, {"beat": "fix", "line": "Chatbot turant reply deta hai.", "screen": "x"}, {"beat": "cta", "line": cta, "screen": "DM CHATBOT"}]}


def test_brief_matches_services():
    for sid, c in m.brief()["ctas"].items():
        assert c["keyword"] == SV[sid]["dm_keyword"], sid
        assert c["terms"] and c["gets"]
    assert abs(sum(p["share"] for k, p in m.brief()["pillars"].items() if k != "note") - 100) < 1e-9


def test_pack_vendored_and_clean():
    for s in ("product-marketing", "social", "offers", "copy-editing", "lead-magnets"):
        t = m.load(s)
        assert t and not t.startswith("---") and "Magister" not in t
    assert "Publishing From Your Agent" not in m.load("social") and "tools/REGISTRY" not in m.load("social")
    assert (ROOT / "marketing-skills" / "LICENSE").exists()


def test_block_has_precedence_and_ask():
    b = m.block("script", CHATBOT, "2026-11-17")
    assert "MARKETING BRIEF" in b and "Comment CHATBOT" in b and "the brief wins" in b and "AUDIENCE" in b
    assert "ONE story" in m.block("caption", CHATBOT)
    assert m.pillar("2026-11-17") in ("educate", "how_it_works", "offer")


def test_good_script_passes_and_each_break_is_caught():
    assert m.script_problems(script(), CHATBOT) == []
    assert any("offer" in p for p in m.script_problems(script(cta="Comment CHATBOT likho, free demo bhejunga."), CHATBOT))
    assert any("claim" in p for p in m.script_problems(script(extra=", guaranteed"), CHATBOT))
    assert any("keyword" in p for p in m.script_problems(script(cta="Comment WEBSITE likho."), CHATBOT))
    assert any("cta" in p for p in m.script_problems(script(cta="Message kijiye, hum batayenge."), CHATBOT))
    assert any("em dash" in p for p in m.script_problems(script(extra=" — ye dikkat hai"), CHATBOT))
    assert any("contrast" in p for p in m.script_problems(script(extra=". It is not a cost, it is a loss"), CHATBOT))
    off = {"beats": [{"beat": "pain", "line": "Raat 11 baje dukaan band hai", "screen": "x y z"}, {"beat": "cta", "line": "Comment CHATBOT likho.", "screen": "x"}]}
    assert any("never names" in p for p in m.script_problems(off, {**SV["lead_gen"], "dm_keyword": "LEADS", "id": "website"} if False else {**CHATBOT, "id": "reel_scripts", "dm_keyword": "CHATBOT"}))


def test_hook_is_clean_of_selling():
    assert any("hook" in p for p in m.script_problems(script(hook="AR Designs ka chatbot sirf INR 2999 mein"), CHATBOT))
    assert any("hook" in p or "keyword" in p for p in m.script_problems(script(hook="Comment CHATBOT aur raat 11 baje reply pao"), CHATBOT))
    assert any("ask belongs" in p for p in m.script_problems({"beats": [{"beat": "pain", "line": "Raat 11 baje customer aaya", "screen": "x y z"}, {"beat": "fix", "line": "Comment CHATBOT likho abhi", "screen": "x"}, {"beat": "cta", "line": "Comment CHATBOT likho.", "screen": "x"}]}, CHATBOT))


def test_price_and_audience_rules():
    assert m.text_problems("Chatbot INR 2,999 se shuru", CHATBOT) == []
    assert any("price" in p for p in m.text_problems("Chatbot INR 1,999 mein", CHATBOT))
    assert any("no price" in p for p in m.text_problems("Sheet INR 999 mein", LG))
    assert any("developer" in p for p in m.text_problems("Developers ke liye sheet", LG))
    assert any("freelancers" in p for p in m.text_problems("Freelancers, ye chatbot lo", CHATBOT))


def test_caption_rules():
    ok = "Raat 11 baje message aaya aur reply nahi gaya?\n\nChatbot turant jawab deta hai. DM **CHATBOT** likho.\n#SmallBusinessIndia"
    assert m.caption_problems(ok, CHATBOT) == ""
    assert "CHATBOT" in m.caption_problems("Raat 11 baje message?\nChatbot jawab deta hai.\n#a", CHATBOT)
    assert "keyword" in m.caption_problems("Chatbot jawab deta hai. DM WEBSITE likho.\n#a", CHATBOT)
    assert "em dash" in m.caption_problems("Chatbot — jawab deta hai. DM CHATBOT.\n#a", CHATBOT)


def test_alignment_across_outputs():
    cap = "Chatbot jawab deta hai. DM CHATBOT likho."
    slides = [{"role": "hook", "headline": "Raat 11 baje?", "body": "Customer ka message"}, {"role": "cta", "headline": "DM CHATBOT", "body": "Chatbot reply"}]
    assert m.alignment_problems(CHATBOT, script(), cap, slides, {"scenes": [{"narration": "Chatbot reply. DM CHATBOT."}]}) == []
    bad = m.alignment_problems(CHATBOT, script(), "Chatbot jawab. DM WEBSITE likho.", slides)
    assert any("WEBSITE" in p for p in bad) and any("shared ask" in p for p in bad)
    assert any("price" in p for p in m.alignment_problems(CHATBOT, script(), cap + " INR 1,999", slides))
    assert any("off-service" in p for p in m.alignment_problems(CHATBOT, script(), "DM CHATBOT. Kal cricket match dekhte hain", slides))


def test_carousel_rules():
    ok = [{"role": "hook", "headline": "Raat 11 baje?", "body": "Customer ne chatbot se poocha"}, {"role": "cta", "headline": "DM CHATBOT", "body": "Setup kaise hota hai"}]
    assert m.carousel_problems(ok, CHATBOT) == []
    ok[0]["body"] = "Free discount demo"
    assert m.carousel_problems(ok, CHATBOT)


def test_content_and_marketing_agree_on_the_same_script():
    s = script()
    assert cs.problems(s) == [] and m.script_problems(s, CHATBOT) == []
    assert "demo" not in (ROOT / "src/agents/scriptwriter.py").read_text().split("def repair_missing")[1].split("def run")[0].replace("never a demo or sample", "")


def test_prompt_wiring():
    from agent import master_script as ms
    master = {"beats": [{"beat": "pain", "line": "x y z", "screen": "a b c", "visual": "v"}], "style": "s", "marketing": {"keyword": "CHATBOT", "gets": "advice", "pillar": "educate"}}
    pb = ms.prompt_block(master)
    assert "MARKETING (hardcoded" in pb and "Comment CHATBOT" in pb
    src = (ROOT / "src/agents/scriptwriter.py").read_text()
    assert "marketingskills.block('script'" in src and "marketingskills.script_problems" in src and "marketingskills.audit" in src
    assert "marketingskills.block('caption'" in (ROOT / "src/agents/writer.py").read_text()
    assert "marketingskills.carousel_problems" in (ROOT / "src/agents/carousel.py").read_text()
    assert "marketingskills.alignment_problems" in (ROOT / "src/run_daily.py").read_text()


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_"):
            v()
    print("ok")

# an off-service script is a ONE-BEAT fix (the fix beat names the service), so the targeted repair handles it instead of failing the day
from src.agents import scriptwriter as _sw
_off = {"beats": [{"beat": "pain", "line": "Raat 11 baje dukaan band hai aur customer wapas gaya", "screen": "x y z"}, {"beat": "fix", "line": "Ek page banao jo sab dikhaye", "screen": "x"}, {"beat": "cta", "line": "Comment WEBSITE likho.", "screen": "x"}]}
_web = {**SV["website"]}
_pr = m.script_problems({"beats": [{"beat": "pain", "line": "Raat 11 baje chai thandi ho gayi", "screen": "x y z"}, {"beat": "fix", "line": "Ek pizza banao jo sabko pasand aaye", "screen": "x"}, {"beat": "cta", "line": "Comment WEBSITE likho.", "screen": "x"}]}, _web)
assert any(p.startswith("fix: the script never names") for p in _pr), _pr
_per, _glob = _sw.by_beat(_pr, _off["beats"])
assert "fix" in _per and not _glob
assert m.script_problems({"beats": [{"beat": "pain", "line": "Raat 11 baje customer ne online dhundha", "screen": "x y z"}, {"beat": "cta", "line": "Comment WEBSITE likho.", "screen": "x"}]}, _web) == []
print("off-service per-beat ok")

# ---- the 1000+ related words cover every service
_t = json.load(open(ROOT / "config/service_terms.json"))["terms"]
assert set(_t) == set(SV), "a word list for every service in services.json"
assert sum(len(v) for v in _t.values()) >= 1000 and all(len(v) >= 150 for v in _t.values()), {k: len(v) for k, v in _t.items()}
MUST = {"website": "website google mobile hosting domain contact form maps landing seo loading", "chatbot": "chatbot whatsapp reply faq enquiry bot automatic instant answer message", "animated_ads": "animated ad ads reel story promo festival video motion creative", "lead_gen": "lead prospect sheet outreach niche verified contacts email whatsapp", "reel_scripts": "script hook camera caption reel voiceover scene", "seo_blogs": "seo blog keyword ranking google article search"}
for sid, words in MUST.items():
    miss = [w for w in words.split() if not m.has_term(w, m.cta_for(SV[sid])["terms"])]
    assert not miss, (sid, miss)
# correct scripts about each service pass whatever words they pick; truly off-topic text still fails
ok = {"website": "Customer ne Google pe dhundha, par aapka page nahi mila", "chatbot": "Raat ko message aaya aur reply nahi gaya", "animated_ads": "Ek chhota animated promo festival ke liye", "lead_gen": "Roz subah prospect ki fresh sheet milti hai", "reel_scripts": "Camera pe kya bolna hai, pehle hook likho", "seo_blogs": "Blog post Google ranking mein upar laata hai"}
for sid, txt in ok.items():
    assert m.has_term(txt, m.cta_for(SV[sid])["terms"]), sid
assert not m.has_term("Kal cricket match dekhte hain", m.cta_for(CHATBOT)["terms"])
assert not m.has_term("yeh hain aise log", ["ai"]) and m.has_term("ek ai tool", ["ai"])
print("vocabulary coverage ok")
