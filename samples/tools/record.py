"""Records a phone screen video of one sample being scrolled and used, so the animation can be judged."""
import subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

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
    glide(top("#serve"), 5000)
    glide(top("#build") - 844, 11000)
    glide(top("#build"), 2000)
    for dish in ("skewers", "tikka"):
        card = f".card[data-k={dish}]"
        glide(top(card) - 220, 1800)
        page.click(card + " .plus")
        page.wait_for_timeout(1200)
    glide(top(".sky") - 260, 3000)
    for value in range(24, 43, 2):
        page.eval_on_selector("#time", "(el, v) => { el.value = v; el.dispatchEvent(new Event('input')) }", value)
        page.wait_for_timeout(250)
    page.wait_for_timeout(1000)
    video = page.video
    context.close()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video.path(), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "27", str(out / f"{name}.mp4")], check=True)
    browser.close()
