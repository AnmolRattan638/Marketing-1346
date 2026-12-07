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
# the hook is the one place the writer may invent words, ideas and numbers: finish() never rewrites or rejects it
hi_beats = {"style": "counted-list", "hook": hi, "beats": [{"beat": "pain", "line": "Cafe owners lose 14 guests every night.", "screen": "", "facts": []}]}
r = sw.finish(hi_beats, {"facts": []}, {"name": "x"})
assert r["beats"][0]["line"] == "Cafe owners lose 14 guests every night." and not any(n.startswith("hook: not") for n in r["notes"]), r      # an invented number is only a note, as before
assert not hasattr(sw, "rewrite_hook")
assert sw.hook_fits("Cafe owners lose 40% of enquiries after 9 pm because nobody replies fast.") and sw.hook_fits("Gym owners who reply on WhatsApp in 5 minutes win twice as many trial sign ups.")
print("hook pick ok")
