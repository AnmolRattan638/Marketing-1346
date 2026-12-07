"""Groq limits are per organization and per model: a resting key is skipped, keys rotate least-recently-used, calls are paced."""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "video-agent"))
import tempfile
_TMP = tempfile.mkdtemp()
os.environ["GROQ_STATE_FILE"] = os.path.join(_TMP, "state.json")
from src import llm
from agent import groqkeys
def _reset():
    for f in os.listdir(_TMP):
        os.remove(os.path.join(_TMP, f))


def test_llm_daily_limit_rests_key_for_that_model_only():
    _reset(); llm._GSTATE.clear(); llm.groq_keys = lambda: ["a", "b"]
    llm.groq_cool("a", "m1", "Rate limit reached ... requests per day (RPD): Limit 100")
    assert llm.groq_pick("m1") == ["b"]
    assert sorted(llm.groq_pick("m2")) == ["a", "b"]          # other model = other bucket


def test_llm_least_recently_used_first():
    _reset(); llm._GSTATE.clear(); llm.groq_keys = lambda: ["a", "b"]
    llm._GSTATE[("a", "m")] = {"last": time.time()}
    llm._GSTATE[("b", "m")] = {"last": time.time() - 100}
    assert llm.groq_pick("m")[0] == "b"


def test_llm_all_daily_dead_raises_without_waiting():
    _reset(); llm._GSTATE.clear(); llm.groq_keys = lambda: ["a"]
    llm.groq_cool("a", "m", "tokens per day (TPD)")
    t = time.time()
    try:
        llm.groq_pick("m"); assert False
    except llm.RateLimited:
        pass
    assert time.time() - t < 1


def test_llm_minute_limit_is_short():
    _reset(); llm._GSTATE.clear(); llm.groq_cool("a", "m", "requests per minute")
    assert llm._GSTATE[("a", "m")]["until"] - time.time() < 70


def test_llm_pacer_spaces_calls():
    _reset(); llm._GSTATE.clear(); old = llm.GROQ_PACE; llm.GROQ_PACE = 0.3
    llm.groq_pace("a", "m"); t = time.time(); llm.groq_pace("a", "m")
    llm.GROQ_PACE = old
    assert time.time() - t >= 0.25


def test_agent_side_same_rules():
    _reset(); groqkeys._STATE.clear(); groqkeys.keys = lambda: ["a", "b"]
    groqkeys.cool("a", "m", "per day")
    assert groqkeys.pick("m") == ["b"] and sorted(groqkeys.pick("x")) == ["a", "b"]
    groqkeys.cool("b", "m", "per day")
    assert groqkeys.pick("m") == []


def test_llm_mixed_rest_never_reuses_the_daily_dead_key():
    _reset(); llm._GSTATE.clear(); llm.groq_keys = lambda: ["a", "b"]
    llm.groq_cool("a", "m", "tokens per day (TPD)")
    llm._GSTATE[("b", "m")] = {"until": time.time() + 0.2}          # b only rests a moment
    assert llm.groq_pick("m") == ["b"]                              # after the wait only b is used (a stayed dead)


def test_agent_mixed_rest_never_reuses_the_daily_dead_key():
    _reset(); groqkeys._STATE.clear(); groqkeys.keys = lambda: ["a", "b"]
    groqkeys.cool("a", "m", "per day")
    groqkeys._STATE[("b", "m")] = {"until": time.time() + 0.2}
    assert groqkeys.pick("m") == ["b"]


def test_groq_call_rests_the_key_and_does_not_repeat_it():
    _reset(); llm._GSTATE.clear(); llm.groq_keys = lambda: ["a", "b"]
    old_pace, llm.GROQ_PACE = llm.GROQ_PACE, 0
    calls = []

    def fake(url, key, prompt, system, model, temperature, tries=3):
        calls.append((key, tries))
        if key == "a":
            raise llm.RateLimited("HTTP 429: Limit 100, requests per day (RPD)")
        return "ok"
    old = llm._chat; llm._chat = fake
    try:
        for _ in range(3):
            assert llm._groq("p", model="m") == "ok"
    finally:
        llm._chat, llm.GROQ_PACE = old, old_pace
    assert [k for k, _ in calls].count("a") <= 1, calls            # a is tried at most once: its daily limit rests it
    assert all(t == 1 for _, t in calls), calls                      # one call per key, no repeat on a 429


def test_llm_no_wait_when_out_of_time_or_another_provider():
    _reset(); llm._GSTATE.clear(); llm.groq_keys = lambda: ["a"]
    llm._GSTATE[("a", "m")] = {"until": time.time() + 40}
    os.environ["GEMINI_API_KEY"] = "x"
    t = time.time()
    try:
        llm.groq_pick("m"); assert False
    except llm.RateLimited:
        pass
    finally:
        os.environ.pop("GEMINI_API_KEY", None)
    assert time.time() - t < 2                                      # with Gemini configured it hands over instead of sleeping 40 s


def test_state_is_shared_between_the_two_processes_files():
    """The script writer (llm) and the video agent (groqkeys) share the rate state through the file: a daily limit one learns, the other respects; paces are reserved, not doubled."""
    _reset(); llm._GSTATE.clear(); groqkeys._STATE.clear()
    llm.groq_keys = lambda: ["a", "b"]; groqkeys.keys = lambda: ["a", "b"]
    llm.groq_cool("a", "m", "requests per day (RPD)")
    assert groqkeys.pick("m") == ["b"]                              # the video agent knows a is dead for m without ever calling it
    assert not open(os.environ["GROQ_STATE_FILE"]).read().count("\"a\"")      # keys are stored as a hash only
    old = groqkeys.PACE; groqkeys.PACE = 0.4; llm.GROQ_PACE = 0.4
    groqkeys.pace("b", "m"); t = time.time(); llm.groq_pace("b", "m")
    groqkeys.PACE = old; llm.GROQ_PACE = 6.2
    assert time.time() - t >= 0.3, "the second process must wait for the first one's slot"


def test_foreign_state_file_and_hourly_cap():
    _reset(); llm._GSTATE.clear(); groqkeys._STATE.clear(); llm.groq_keys = lambda: ["a"]; groqkeys.keys = lambda: ["a"]
    for bad in ('{"x|m": "str"}', '{"%s|m": {"until": "x", "last": null}}' % llm._sig("a", "m")[:12], "[1,2]", "", "not json"):
        open(os.environ["GROQ_STATE_FILE"], "w").write(bad)
        assert llm.groq_pick("m") == ["a"] and groqkeys.pick("m") == ["a"]       # a hand-edited or foreign file never crashes a call
    open(os.environ["GROQ_STATE_FILE"], "w").write('{"%s": {"until": 0, "last": Infinity}}' % llm._sig("a", "m"))
    llm.GROQ_PACE = 0; groqkeys.PACE = 0
    llm.groq_pace("a", "m"); groqkeys.pace("a", "m")                              # an Infinity in a foreign file never reaches time.sleep
    llm.GROQ_PACE = 6.2; groqkeys.PACE = 6.2; _reset(); llm._GSTATE.clear()
    llm.groq_cool("a", "m", "Limit 7200, audio seconds per hour (ASH)")
    assert llm._GSTATE[("a", "m")]["until"] - time.time() > 3600                  # an hourly cap rests the key long, not 65 s


if __name__ == "__main__":
    keep = llm.groq_keys, groqkeys.keys
    try:
        for name, fn in list(globals().items()):
            if name.startswith("test_"):
                fn()
    finally:
        llm.groq_keys, groqkeys.keys = keep
    print("groq rotation ok")
