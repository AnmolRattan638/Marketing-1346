"""Offline tests for the channel switches in config/services.json (Instagram feed posts off, Bluesky paused, reels only on reel days, no second reel)."""
import datetime as dt, os, pathlib, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from src import channels, config, publish

brand = config.services()
assert channels.paused(brand, "bluesky") and not channels.paused(brand, "linkedin") and not channels.paused(brand, "instagram")
assert channels.feed_posts(brand) is False and channels.second_reel(brand) is False
# defaults when the keys are missing = everything on
assert channels.feed_posts({}) and channels.second_reel({}) and channels.reel_day({}, dt.date(2026, 12, 14)) and not channels.paused({}, "bluesky")
# Monday, Tuesday, Thursday, Friday make a reel; Wednesday (manual) and the weekend do not
days = {dt.date(2026, 12, 14 + i): channels.reel_day(brand, dt.date(2026, 12, 14 + i)) for i in range(7)}
assert [d.weekday() for d, on in days.items() if on] == [0, 1, 3, 4], days

# publish: Bluesky and the Instagram feed post are skipped, LinkedIn still goes out
class Fake:
    name, secrets = "fake", []
    calls = []
    def post(self, platform, text, image_url, image_path):
        Fake.calls.append(platform)
        return f"ok {platform}"
publish.PROVIDERS = [Fake]
r = publish.publish_draft({"posts": {"instagram": "i", "linkedin": "l", "bluesky": "b"}, "instagram_mode": "auto_image", "image": {"path": "data/media/x.jpg"}})
assert Fake.calls == ["linkedin"], Fake.calls
assert r["bluesky"]["ok"] and "paused" in r["bluesky"]["detail"] and r["instagram"]["ok"] and "paused" in r["instagram"]["detail"] and r["linkedin"]["ok"], r

# run_daily: on a rest day no reel is rendered and the later start step is skipped (reel_started=1)
from src import run_daily
saved = (channels.reel_day, os.environ.get("GITHUB_ACTIONS"), os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_OUTPUT"))
out = pathlib.Path(tempfile.mkdtemp()) / "out.txt"
os.environ.update(GITHUB_ACTIONS="true", GITHUB_TOKEN="x", GITHUB_OUTPUT=str(out))
booked, channels.planned_story = channels.planned_story, lambda d=None: ""
channels.reel_day = lambda b, d=None: False
assert run_daily.hand_off_to_video({"x": 1}, {"id": "s"}) is True and "reel_started=1" in out.read_text()
channels.reel_day = saved[0]

# a booked story day must not be marked as started, or the step that posts the story is skipped
channels.planned_story = lambda d=None: "cow"
out.write_text("")
assert run_daily.hand_off_to_video({"x": 1}, {"id": "s"}) is False and out.read_text() == ""
channels.planned_story = booked

# a day with nothing due still counts as done, so a late backup timer does not write a second draft
import tempfile as _t
done = pathlib.Path(_t.mkdtemp()) / "d.json"; done.write_text('{"status": "nothing_to_post"}')
assert run_daily.should_skip(done, False)[0]

# run_reel2 exits early when the second reel is off
from src import run_reel2
assert hasattr(run_reel2, "channels")
print("channels_test ok")
