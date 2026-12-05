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
print("hook pick ok")
