"""Makes the food art for a sample site: generates each picture, then cuts the food out of its background."""
import io, json, sys, time, urllib.parse, urllib.request
from pathlib import Path
from PIL import Image, ImageDraw
from rembg import new_session, remove

HERE = Path(__file__).resolve().parent.parent
session = new_session("isnet-general-use")
for site, items in json.loads((HERE / "art.json").read_text()).items():
    out = HERE / "art" / site; out.mkdir(parents=True, exist_ok=True)
    for key, spec in items.items():
        file = out / f"{key}.webp"
        if file.exists():
            continue
        if "photo" in spec:
            url = f"https://images.unsplash.com/photo-{spec['photo']}?auto=format&fit=max&w=1400&q=80&fm=jpg"
        else:
            url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(spec["prompt"])
                   + f"?width=1024&height=1024&nologo=true&enhance=false&model=flux&seed={spec.get('seed', 7)}")
        for attempt in range(3):
            try:
                raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=180).read()
                im = Image.open(io.BytesIO(raw)).convert("RGB")
                break
            except Exception as e:
                print(key, "retry", e, flush=True); time.sleep(20 * (attempt + 1))
        else:
            print(key, "FAILED"); continue
        if spec.get("cut", True):
            im = remove(im, session=session, post_process_mask=True)
            im = im.crop(im.getchannel("A").point(lambda a: 255 if a > 20 else 0).getbbox())
        im.thumbnail((900, 900))
        im.save(file, "WEBP", quality=84)
        print(key, "ok", im.size, flush=True)
        time.sleep(1)
    thumbs = sorted(out.glob("*.webp"))
    sheet = Image.new("RGB", (1200, 300 * ((len(thumbs) + 3) // 4)), (60, 140, 90))
    for n, f in enumerate(thumbs):
        im = Image.open(f).convert("RGBA"); im.thumbnail((290, 290))
        sheet.paste(im, (n % 4 * 300, n // 4 * 300), im)
        ImageDraw.Draw(sheet).text((n % 4 * 300 + 6, n // 4 * 300 + 6), f.stem, fill='white')
    sheet.save(HERE / "review" / f"art_{site}.jpg", quality=80)
