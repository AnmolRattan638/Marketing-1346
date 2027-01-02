"""Records a phone screen video of one sample being scrolled and used, so the animation can be judged."""
import subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

STEPS = {
    "restaurant": [("#serve", []), ("#build", []), (".card[data-k=skewers]", [".card[data-k=skewers] .plus"]), (".card[data-k=tikka]", [".card[data-k=tikka] .plus"]), ("#book", [])],
    "cafe": [("#pour", []), ("#make", ["#cup >> text=Large", "#cup >> text=Oat", "#cup >> text=Caramel", "#cup .btn"]), ("#menu", [".card .btn"]), ("#gallery", []), ("#visit", [])],
    "resort": [("#rooms", []), ("#perks", []), ("#contact", []), ("form .chips", ["text=Valley suite", "text=Dinner by the fire", "[data-step='1']"])],
    "gym": [("#load", []), ("#week", ["#days >> text=Mon", "#days >> text=Wed", "#days >> text=Fri", "#days >> text=Sat"]), ("#plans", []), ("#classes", [])],
    "homestay": [("#rooms", []), ("#food", []), ("#way", []), ("#contact", []), ("form .chips", ["text=Family room", "text=All meals", "[data-step='1']"])],
    "yoga": [("#breathe", []), ("#classes", []), ("#week", [".pick >> nth=0", ".pick >> nth=7", ".pick >> nth=12"]), ("#fees", [])],
}
name, out = sys.argv[1], Path(sys.argv[2])
page_file = Path(__file__).resolve().parent.parent / "dist" / name / "index.html"
size = {"width": 390, "height": 844}
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    browser = pw.chromium.launch()
    context = browser.new_context(viewport=size, is_mobile=True, has_touch=True, record_video_dir=tmp, record_video_size=size)
    page = context.new_page()
    page.goto(page_file.as_uri(), wait_until="load")
    page.add_style_tag(content="html{scroll-behavior:auto!important}")
    page.wait_for_timeout(1500)

    def glide(to, ms):
        page.evaluate("""([to, ms]) => new Promise(done => { const from = scrollY, t0 = performance.now();
            (function step(t) { const k = Math.min(1, (t - t0) / ms); scrollTo(0, from + (to - from) * k); k < 1 ? requestAnimationFrame(step) : done(); })(t0); })""", [to, ms])

    top = lambda sel: page.evaluate("s => document.querySelector(s).getBoundingClientRect().top + scrollY", sel)
    # scroll to each stop at a steady pace, then tap what that section offers
    for sel, taps in STEPS[name]:
        target = top(sel) - (70 if taps else 0)
        glide(target, max(1500, min(11000, int(abs(target - page.evaluate("scrollY")) * 1.6))))
        for tap in taps:
            el = page.locator(tap).first
            if el.bounding_box()["y"] > 700 or el.bounding_box()["y"] < 80:
                glide(page.evaluate("scrollY") + el.bounding_box()["y"] - 430, 900)
            el.click()
            page.wait_for_timeout(1100)
    page.wait_for_timeout(1200)
    video = page.video
    context.close()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video.path(), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "27", str(out / f"{name}.mp4")], check=True)
    browser.close()
