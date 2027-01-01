"""Opens every built sample in a phone and a desktop browser: saves screenshots at several scroll depths and lists faults."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

DIST = Path(__file__).resolve().parent.parent / "dist"
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
SCREENS = {"phone": dict(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True), "desk": dict(viewport={"width": 1366, "height": 800})}
report = []
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for page_dir in sorted(p for p in DIST.iterdir() if p.is_dir()):
        for screen, options in SCREENS.items():
            page = browser.new_page(**options)
            errors = []
            page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
            page.goto((page_dir / "index.html").as_uri(), wait_until="load", timeout=60000)
            page.wait_for_timeout(2000)
            page.add_style_tag(content="html{scroll-behavior:auto!important}")
            height = page.evaluate("document.documentElement.scrollHeight")
            view = options["viewport"]["height"]
            shots = []
            for n in range(12):
                page.evaluate(f"scrollTo(0, {int((height - view) * n / 11)})")
                page.wait_for_timeout(1500)
                path = out / "_tmp.jpg"
                page.screenshot(path=str(path), type="jpeg", quality=80)
                shots.append(Image.open(path).convert("RGB"))
            wide = page.evaluate("document.documentElement.scrollWidth - innerWidth")
            broken = page.evaluate("[...document.images].filter(i => i.complete && !i.naturalWidth).map(i => i.src.slice(-50))")
            scale = (300 if screen == "phone" else 520) / shots[0].width
            small = [s.resize((int(s.width * scale), int(s.height * scale))) for s in shots]
            cols = 6 if screen == "phone" else 3
            w, h = small[0].size
            sheet = Image.new("RGB", (cols * (w + 8), ((len(small) + cols - 1) // cols) * (h + 8)), (255, 0, 255))
            for i, s in enumerate(small):
                sheet.paste(s, (i % cols * (w + 8), i // cols * (h + 8)))
            sheet.save(out / f"{page_dir.name}_{screen}.jpg", quality=72)
            report.append(f"{page_dir.name} {screen}: height {height}, sideways overflow {wide}px, broken images {broken}, errors {errors}")
            page.close()
    browser.close()
(out / "_tmp.jpg").unlink()
(out / "report.txt").write_text("\n".join(report) + "\n")
print("\n".join(report))
