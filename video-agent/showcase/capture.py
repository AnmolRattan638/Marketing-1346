"""Photograph the sample websites on the portfolio exactly as they are live, for the showcase reel.

    python -m showcase.capture          # writes showcase/shots/<kind>_{hero,list,contact,desk}.jpg and <kind>.json

Only Anmol's own samples are listed. Left out on purpose: the two third-party theme previews on the portfolio, and the homestay sample,
which has placeholder boxes instead of photos. Only the first screen, the price list and the contact section are photographed:
sections with sample reviews and sample statistics are never shown.
"""
from __future__ import annotations

import json
from pathlib import Path

from playwright.sync_api import sync_playwright

SITES = {   # url, the heading that starts the price list, the heading that starts the contact section
    "cafe": ("https://cozycafe-anmolrattan.netlify.app/", "Our Menu", "Visit Us"),
    "gym": ("https://ironforge-gym-anmolrattan.netlify.app/gym.html", "CHOOSE YOUR PLAN", "GET IN TOUCH"),   # the front page is only a frame around gym.html
    "resort": ("https://luxuryresort-anmolrattan.netlify.app/", "Choose Your Retreat", "Contact Us"),
}
SHOTS = Path(__file__).resolve().parent / "shots"
PHONE = dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, reduced_motion="reduce")
DESK = dict(viewport={"width": 1280, "height": 800}, device_scale_factor=1.5, reduced_motion="reduce")
STRIP = {"list": 1700, "contact": 1100}          # CSS pixels photographed from that heading down; the reel scrolls inside them
REVEAL = "[data-aos],.reveal,.fade-in,.fade-up,.animate-on-scroll{opacity:1!important;transform:none!important;visibility:visible!important}html{scroll-behavior:auto!important}"
TOP = """t => { const e = [...document.querySelectorAll('h1,h2,h3')].find(h => h.innerText.trim().replace(/\\s+/g, ' ').toLowerCase() === t.toLowerCase());
  return e ? Math.round(e.getBoundingClientRect().top + scrollY) : null }"""
BUTTON = """() => { const e = [...document.querySelectorAll('a,button')].find(b => { const r = b.getBoundingClientRect();
  return r.top > 200 && r.bottom < 844 && r.width > 90 && r.height > 30 && /order|join|book|reserve|trial/i.test(b.innerText) });
  if (!e) return null; const r = e.getBoundingClientRect(); return {x: r.left + r.width / 2, y: r.top + r.height / 2, text: e.innerText.trim()} }"""


WHATSAPP = """top => { const e = [...document.querySelectorAll('a,button')].find(b => { const r = b.getBoundingClientRect();
  return r.width > 90 && r.height > 25 && r.top + scrollY > top && /whatsapp/i.test(b.innerText) });
  if (!e) return null; const r = e.getBoundingClientRect(); return {x: r.left + r.width / 2, y: r.top + scrollY - top + r.height / 2} }"""


def open_page(browser, url: str, screen: dict):
    page = browser.new_page(**screen)
    page.goto(url, wait_until="load", timeout=60000)
    page.add_style_tag(content=REVEAL)
    if not page.inner_text("body").strip():
        raise RuntimeError(f"{url} shows no readable text (a wrapper page around a frame?): photograph the inner page instead")
    page.evaluate("document.querySelectorAll('img[loading=lazy]').forEach(i => i.loading = 'eager')")
    for y in range(0, page.evaluate("document.documentElement.scrollHeight") + 600, 400):     # walk down so scroll-triggered sections and lazy images appear
        page.evaluate(f"scrollTo(0, {y})")
        page.wait_for_timeout(150)
    page.evaluate("scrollTo(0, 0)")
    page.wait_for_timeout(2500)
    return page


def main() -> None:
    SHOTS.mkdir(exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for kind, (url, price_heading, contact_heading) in SITES.items():
            page = open_page(browser, url, PHONE)
            page.screenshot(path=str(SHOTS / f"{kind}_hero.jpg"), type="jpeg", quality=88)
            info = {"url": url, "button": page.evaluate(BUTTON), "strips": {}}
            height = page.evaluate("document.documentElement.scrollHeight")
            for name, heading in (("list", price_heading), ("contact", contact_heading)):
                found = page.evaluate(TOP, heading)
                if found is None:
                    raise RuntimeError(f"{url} has no heading '{heading}' any more: update SITES")
                top = max(0, found - 110)
                tall = min(STRIP[name], height - top)
                page.screenshot(path=str(SHOTS / f"{kind}_{name}.jpg"), type="jpeg", quality=88, full_page=True, clip={"x": 0, "y": top, "width": 390, "height": tall})
                info["strips"][name] = tall
                if name == "contact":
                    info["whatsapp"] = page.evaluate(WHATSAPP, top)
            page.close()
            page = open_page(browser, url, DESK)
            page.screenshot(path=str(SHOTS / f"{kind}_desk.jpg"), type="jpeg", quality=88)
            page.close()
            (SHOTS / f"{kind}.json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(f"{kind}: button {info['button']}, whatsapp {info['whatsapp']}, strips {info['strips']}")
        browser.close()


if __name__ == "__main__":
    main()
