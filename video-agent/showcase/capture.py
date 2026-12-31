"""Photograph the sample websites on the portfolio exactly as they are live, for the showcase reel.

    python -m showcase.capture          # writes showcase/shots/<kind>_phone.jpg, <kind>_desk.jpg and <kind>.json

Only Anmol's own samples are listed: the two third-party theme previews on the portfolio are left out on purpose.
"""
from __future__ import annotations

import json
from pathlib import Path

from playwright.sync_api import sync_playwright

SITES = {
    "cafe": "https://cozycafe-anmolrattan.netlify.app/",
    "gym": "https://ironforge-gym-anmolrattan.netlify.app/",
    "homestay": "https://princerest-heaven-anmolrattan.netlify.app/",
    "resort": "https://luxuryresort-anmolrattan.netlify.app/",
}
SHOTS = Path(__file__).resolve().parent / "shots"
SCREENS = {"phone": dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True),
           "desk": dict(viewport={"width": 1280, "height": 800}, device_scale_factor=1.5)}
LIMIT = {"phone": 7800, "desk": 4800}          # CSS pixels; Chromium cannot photograph much taller pages cleanly
REVEAL = "[data-aos],.reveal,.fade-in,.fade-up,.animate-on-scroll{opacity:1!important;transform:none!important;visibility:visible!important}html{scroll-behavior:auto!important}"
OUTLINE = """() => [...document.querySelectorAll('h1,h2,h3')].filter(e => e.offsetParent).map(e =>
  ({tag: e.tagName, text: e.innerText.trim().replace(/\\s+/g, ' ').slice(0, 90), top: Math.round(e.getBoundingClientRect().top + scrollY)}))"""


def shoot(browser, url: str, screen: str, out: Path) -> dict:
    page = browser.new_page(**SCREENS[screen])
    page.goto(url, wait_until="load", timeout=60000)
    page.add_style_tag(content=REVEAL)
    page.evaluate("document.querySelectorAll('img[loading=lazy]').forEach(i => i.loading = 'eager')")
    height = page.evaluate("document.documentElement.scrollHeight")
    for y in range(0, min(height, LIMIT[screen]) + 600, 400):     # walk down so scroll-triggered sections and lazy images appear
        page.evaluate(f"scrollTo(0, {y})")
        page.wait_for_timeout(180)
    page.evaluate("scrollTo(0, 0)")
    page.wait_for_timeout(2500)
    height = page.evaluate("document.documentElement.scrollHeight")
    width = SCREENS[screen]["viewport"]["width"]
    page.screenshot(path=str(out), type="jpeg", quality=86, full_page=True, clip={"x": 0, "y": 0, "width": width, "height": min(height, LIMIT[screen])})
    if not page.inner_text("body").strip():          # nothing readable: say how the page is built
        print("empty page:", url, "frames:", [f.url for f in page.frames], "html:", page.content()[:1500].replace("\n", " "))
    broken = page.evaluate("[...document.images].filter(i => !i.currentSrc.startsWith('data:') && i.complete && !i.naturalWidth).map(i => i.src)")
    print(screen, url, "images:", page.evaluate("[...document.images].map(i => i.getAttribute('src').slice(0, 120))")[:8], "broken:", broken[:5])
    info = {"height": height, "shot_height": min(height, LIMIT[screen]), "headings": page.evaluate(OUTLINE), "text": page.inner_text("body")[:6000]}
    page.close()
    return info


def main() -> None:
    SHOTS.mkdir(exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for kind, url in SITES.items():
            info = {"url": url, **{s: shoot(browser, url, s, SHOTS / f"{kind}_{s}.jpg") for s in SCREENS}}
            (SHOTS / f"{kind}.json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(f"{kind}: phone {info['phone']['shot_height']}px, desktop {info['desk']['shot_height']}px")
        browser.close()


if __name__ == "__main__":
    main()
