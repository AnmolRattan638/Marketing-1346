"""Counted-list hook: the score alone picked a Hindi question ("Kya aapki website raat gyarah baje kaam karti hai?") over an English statement; the beats never answered it."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from src.agents import scriptwriter as sw

M = json.load(open(os.path.join(os.path.dirname(__file__), "..", "data", "master", "2026-12-05-2.json")))["master_script"]
fits = [h["text"] for h in M["hooks"] if sw.hook_fits(h["text"])]
assert fits == ["A cafe owner with no booking button can lose guests every night."], fits          # the real candidates of that day: only the English statement passes
assert not sw.hook_fits("Kya aapki website raat gyarah baje kaam karti hai?")
assert not sw.hook_fits("Does your hotel website take bookings while you sleep tonight?")      # a question
assert not sw.hook_fits("Hotel owners lose guests.")                                            # too short to carry a stake
assert sw.hook_fits("Hotel owners: your website's enquiry form is not a booking engine, and every enquiry still waits on you.")

seen = []
sw.llm.ask_json = lambda ask, prompt, system: (seen.append(prompt), {"issues": []})[1]
sw.sense_check({"beats": [{"beat": "pain", "line": "x"}]}, None)
assert "HOOK THREAD" in seen[0] and "already knows" in seen[0]
assert "HOOK TEST" in sw.COUNTED and "never questions, never Hindi" in sw.COUNTED
# the choice: the model's own opening stays when it fits; a failing opening is swapped for the best FITTING candidate; a failing candidate is never swapped in
own_ok = "Hotel owners: your website's enquiry form is not a booking engine, and every enquiry still waits on you."
hi = "Kya aapki website raat gyarah baje kaam karti hai?"
en = "A cafe owner with no booking button can lose guests every night."
sc = lambda *t: [{"text": x, "score": 20 - i, "formula": ""} for i, x in enumerate(t)]
assert sw.choose_hook(sc(hi, own_ok, en), own_ok)[0]["text"] == own_ok                 # own fits: the higher-scored Hindi question must NOT win
assert sw.choose_hook(sc(hi, en), hi)[0]["text"] == en                                 # own is Hindi: the fitting English one
assert sw.choose_hook(sc(hi), hi)[0]["text"] == hi                                     # nothing fits: own stays (the repair rounds fix it), nothing worse is swapped in
assert not sw.hook_fits("Cafe owners apni website par booking button rakhte, and a guest goes to the next site with one tap.")
# the last gate (finish): a counted-list script whose hook is still not a plain English statement gets ONE dedicated rewrite; if that fails too it ships with a note
good = "Cafe owners lose guests every night because their website has only an enquiry form."
def mk(): return {"style": "counted-list", "hook": hi, "beats": [{"beat": "pain", "line": hi, "screen": "", "facts": []}, {"beat": "poke", "line": "Maine ek cafe ko message kiya.", "facts": []}]}
sw.llm.ask_json = lambda ask, prompt, system: {"hook": good}
r = sw.finish(mk(), {"facts": []}, {"name": "x"}, ask=object())
assert r["beats"][0]["line"] == good and r["hook"] == good and not any("hook:" in n for n in r["notes"]), r
sw.llm.ask_json = lambda ask, prompt, system: {"hook": hi}                          # the model cannot fix it: shipped with a note, never a worse hook
r = sw.finish(mk(), {"facts": []}, {"name": "x"}, ask=object())
assert r["beats"][0]["line"] == hi and any(n.startswith("hook:") for n in r["notes"]), r
r = sw.finish({**mk(), "style": "other"}, {"facts": []}, {"name": "x"}, ask=object())     # other styles are untouched
assert r["beats"][0]["line"] == hi and not any(n.startswith("hook:") for n in r["notes"])
# the rewrite may not invent a number; it cannot leave the old hook_formula behind
sw.llm.ask_json = lambda ask, prompt, system: {"hook": "Cafe owners lose 14 guests every night because their website has only an enquiry form."}
r = sw.finish(mk(), {"facts": []}, {"name": "x"}, ask=object())
assert r["beats"][0]["line"] == hi and any(n.startswith("hook:") for n in r["notes"]), r
sw.llm.ask_json = lambda ask, prompt, system: {"hook": good}
r = sw.finish({**mk(), "hook_formula": "old"}, {"facts": []}, {"name": "x"}, ask=object())
assert r["hook_formula"] != "old" and r["hooks"][0]["text"] == good
assert sw.hook_fits("Close the tab on your old website and a guest still has nowhere to book tonight.")      # English words that look Hindi ("tab") are not rejected
assert sw.hook_fits("Cafe owners lose 40% of enquiries after 9 pm because nobody replies fast.") and sw.hook_fits("Gym owners who reply on WhatsApp in 5 minutes win twice as many trial sign ups.")
print("hook pick ok")
