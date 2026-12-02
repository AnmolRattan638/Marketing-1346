"""Groq limits are per organization and per model: a resting key is skipped, keys rotate least-recently-used, calls are paced."""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "video-agent"))
from src import llm
from agent import groqkeys
def test_llm_daily_limit_rests_key_for_that_model_only():
    llm._GSTATE.clear(); llm.groq_keys = lambda: ["a", "b"]
    llm.groq_cool("a", "m1", "Rate limit reached ... requests per day (RPD): Limit 100")
    assert llm.groq_pick("m1") == ["b"]
    assert sorted(llm.groq_pick("m2")) == ["a", "b"]          # other model = other bucket


def test_llm_least_recently_used_first():
    llm._GSTATE.clear(); llm.groq_keys = lambda: ["a", "b"]
    llm._GSTATE[("a", "m")] = {"last": time.time()}
    llm._GSTATE[("b", "m")] = {"last": time.time() - 100}
    assert llm.groq_pick("m")[0] == "b"


def test_llm_all_daily_dead_raises_without_waiting():
    llm._GSTATE.clear(); llm.groq_keys = lambda: ["a"]
    llm.groq_cool("a", "m", "tokens per day (TPD)")
    t = time.time()
    try:
        llm.groq_pick("m"); assert False
    except llm.RateLimited:
        pass
    assert time.time() - t < 1


def test_llm_minute_limit_is_short():
    llm._GSTATE.clear(); llm.groq_cool("a", "m", "requests per minute")
    assert llm._GSTATE[("a", "m")]["until"] - time.time() < 70


def test_llm_pacer_spaces_calls():
    llm._GSTATE.clear(); old = llm.GROQ_PACE; llm.GROQ_PACE = 0.3
    llm.groq_pace("a", "m"); t = time.time(); llm.groq_pace("a", "m")
    llm.GROQ_PACE = old
    assert time.time() - t >= 0.25


def test_agent_side_same_rules():
    groqkeys._STATE.clear(); groqkeys.keys = lambda: ["a", "b"]
    groqkeys.cool("a", "m", "per day")
    assert groqkeys.pick("m") == ["b"] and sorted(groqkeys.pick("x")) == ["a", "b"]
    groqkeys.cool("b", "m", "per day")
    assert groqkeys.pick("m") == []


if __name__ == "__main__":
    keep = llm.groq_keys, groqkeys.keys
    try:
        for name, fn in list(globals().items()):
            if name.startswith("test_"):
                fn()
    finally:
        llm.groq_keys, groqkeys.keys = keep
    print("groq rotation ok")
