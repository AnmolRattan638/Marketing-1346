"""Post the finished reel straight to every video channel that is connected in Zernio, instead of only sending it to Telegram.

  config.json -> "reel_posting": {"enabled": true, "platforms": ["instagram", "youtube", "facebook", "threads", "bluesky"]}

One upload to Zernio (presign, then PUT), then one post per platform, so a refusal on one never stops the others. Platforms that are not connected in Zernio are skipped, not failed.
Only a reel the viewer bots passed (worth_posting) goes out; a weak one stays on Telegram for you to look at. A reel is never posted twice (state/posted_reels.json).
TikTok (banned in India) and LinkedIn (its posts are the written showcase stories; a reel through Zernio fails there) are left out on purpose, even if listed. REEL_POST=dry prints what would be posted and sends nothing.
"""
from __future__ import annotations

import json
import os
import re
from datetime import date
from pathlib import Path

BASE = "https://zernio.com/api/v1"
STATE = Path(__file__).resolve().parents[1] / "state" / "posted_reels.json"
DEFAULT = ("instagram", "youtube", "facebook", "threads", "bluesky")
NEVER = ("tiktok", "linkedin")      # TikTok is banned in India; LinkedIn is a text-story channel here (src/linkedin_story.py), a reel posted there through Zernio fails
LIMITS = {"bluesky": 300, "threads": 500}


def _json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def settings(cfg: dict) -> dict | None:
    c = (cfg or {}).get("reel_posting") or {}
    if not c.get("enabled") or os.getenv("REEL_POST") == "off":
        return None
    return {"platforms": [p for p in (c.get("platforms") or DEFAULT) if p not in NEVER], "ai_label": c.get("ai_label", True)}


def clip(text: str, n: int) -> str:
    text = text.strip()
    if len(text) <= n:
        return text
    cut = text[: n - 1].rsplit(" ", 1)[0].rstrip(",;:-– ")
    return cut + "…"


def text_for(platform: str, caption: str, hook: str, ask: str) -> dict:
    """The caption each platform can hold: Bluesky and Threads are short (hook + the ask), YouTube gets a title and the caption as description."""
    if platform in LIMITS:
        short = f"{hook}\n\n{ask}".strip() if ask else hook
        return {"content": clip(short, LIMITS[platform])}
    if platform == "youtube":
        return {"content": (caption + "\n\n#Shorts").strip(), "title": clip(re.sub(r"\s+", " ", hook) or "Reel", 100)}
    return {"content": caption}


def already(state: Path, key: str) -> bool:
    return any(r.get("key") == key for r in _json(state))


def remember(state: Path, key: str, results: dict) -> None:
    try:
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text(json.dumps((_json(state) + [{"key": key, "date": date.today().isoformat(), "results": results}])[-100:], indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def upload(http, key: str, path: Path) -> str:
    h = {"Authorization": f"Bearer {key}"}
    r = http.post(f"{BASE}/media/presign", headers=h, json={"filename": path.name, "contentType": "video/mp4", "size": path.stat().st_size}, timeout=60)
    r.raise_for_status()
    j = r.json()
    with open(path, "rb") as fh:
        put = http.put(j["uploadUrl"], data=fh, headers={"Content-Type": "video/mp4"}, timeout=600)
    put.raise_for_status()
    return j["publicUrl"]


def connected(http, key: str) -> dict[str, str]:
    r = http.get(f"{BASE}/accounts", headers={"Authorization": f"Bearer {key}"}, timeout=60)
    r.raise_for_status()
    acc: dict[str, str] = {}
    for a in r.json().get("accounts", []):
        if a.get("isActive", True):
            acc.setdefault(a["platform"], a["_id"])
    return acc


def post_all(http, key: str, video: Path, caption: str, hook: str, ask: str, platforms, run_key: str, state: Path = STATE, dry: bool = False, ai_label: bool = True) -> dict:
    """-> {platform: "posted <id>" | "skipped: ..." | "failed: ..."}"""
    if already(state, run_key):
        return {"all": "skipped: this reel was already posted"}
    acc = connected(http, key)
    todo = [p for p in platforms if p in acc]
    out = {p: "skipped: not connected in Zernio" for p in platforms if p not in acc}
    if not todo:
        return out
    if dry:
        return {**out, **{p: "dry run: would post " + json.dumps(text_for(p, caption, hook, ask), ensure_ascii=False)[:120] for p in todo}}
    url = upload(http, key, video)
    for p in todo:
        body = {"publishNow": True, "mediaItems": [{"url": url, "type": "video"}], "platforms": [{"platform": p, "accountId": acc[p]}]}
        t = text_for(p, caption, hook, ask)
        body["content"] = t["content"]
        if p == "youtube":
            body["platforms"][0]["platformSpecificData"] = {"title": t["title"], "visibility": "public", **({"containsSyntheticMedia": True} if ai_label else {})}
        elif p == "instagram":
            body["platforms"][0]["platformSpecificData"] = {"shareToFeed": True, **({"isAiGenerated": True} if ai_label else {})}      # the voice is AI: Instagram stops recommending unlabelled realistic AI media
        try:
            r = http.post(f"{BASE}/posts", headers={"Authorization": f"Bearer {key}"}, json=body, timeout=180)
            if r.ok:
                out[p] = f"posted {(r.json().get('post') or {}).get('_id', '')}".strip()
            else:
                out[p] = f"failed: {r.status_code} {r.text[:150]}"
        except Exception as e:                       # one platform failing never stops the next
            out[p] = f"failed: {str(e)[:150]}"
    if any(v.startswith("posted") for v in out.values()):
        remember(state, run_key, out)
    return out


def needs_manual(res: dict | None) -> bool:
    """True when the reel must still come to Telegram for you to post: posting is off, nothing was posted, the bots held it, it was a dry run, or any platform failed.
    False when every connected platform took it (or it had already gone out earlier)."""
    if not res:
        return True
    if res.get("all", "").startswith("skipped: this reel was already posted"):
        return False
    vals = list(res.values())
    return not any(v.startswith("posted") for v in vals) or any(v.startswith("failed") for v in vals)


def run(cfg: dict, video: Path, plan: dict, master: dict | None, service: str, worth: bool, send, log, http=None, state: Path = STATE) -> dict | None:
    s = settings(cfg)
    key = os.getenv("ZERNIO_API_KEY")
    if not s or not key:
        return None
    from . import reel_text
    rows = reel_text._lines(plan, master)
    hook = re.sub(r"\s*(\.\.\.|…)\s*$", "", rows[0][1]).strip() if rows else ""
    caption = reel_text.caption_text(plan, master, service)
    mk = (master or {}).get("marketing") or {}
    ask = f"Comment {mk['keyword']} and I'll send it." if mk.get("keyword") else ""
    if not worth:
        send("Reel NOT posted to the channels: the viewer bots did not pass it. Sending it here so you can look at it and post it yourself if you want.")
        return {"all": "held: not worth posting"}
    if http is None:
        import requests as http
    run_key = f"{date.today().isoformat()}|{os.environ.get('REEL_SLOT', '1')}"
    try:
        res = post_all(http, key, video, caption, hook, ask, s["platforms"], run_key, state, dry=os.getenv("REEL_POST") == "dry", ai_label=s["ai_label"])
    except Exception as e:
        log(f"reel posting failed: {e}")
        send(f"Reel posting failed before anything went out: {str(e)[:200]}. Sending the reel here to post yourself.")
        return None
    log(f"reel posting: {res}")
    send("Reel posting:\n" + "\n".join(f"- {p}: {v}" for p, v in res.items()) + ("\nSome did not go out: the reel, script and caption follow here to post yourself." if needs_manual(res) else "\nAll posted. Nothing to do."))
    return res
