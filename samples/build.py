"""Builds each sample into a self-contained folder in dist/ that can be dropped onto a Netlify site.

    python samples/build.py            # pages that load photos from Unsplash
    python samples/build.py --fetch    # also saves the photos inside each folder

The WhatsApp number comes from number.txt (country code first, digits only). Empty means WhatsApp opens
with the message ready and lets the visitor choose who gets it, so no stranger is ever messaged.
"""
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC, DIST = HERE / "src", HERE / "dist"


def main() -> None:
    fetch = "--fetch" in sys.argv
    photos = json.loads((HERE / "images.json").read_text())
    number = re.sub(r"\D", "", (HERE / "number.txt").read_text() if (HERE / "number.txt").exists() else "")
    wa = f"https://wa.me/{number}?text="
    css, js = (SRC / "engine.css").read_text(), (SRC / "engine.js").read_text()
    failed = []
    for page in sorted(SRC.glob("*.html")):
        name = page.stem
        out = DIST / name
        out.mkdir(parents=True, exist_ok=True)

        def photo(m):
            key, width = m[1], m[2]
            url = f"https://images.unsplash.com/photo-{photos[name][key]}?auto=format&fit=crop&w={width}&q=72"
            file = out / "img" / f"{key}-{photos[name][key][:13]}-{width}.jpg"
            if not file.exists():
                if not fetch:
                    return url
                file.parent.mkdir(exist_ok=True)
                try:
                    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "image/jpeg"})
                    file.write_bytes(urllib.request.urlopen(req, timeout=40).read())
                except OSError as e:
                    failed.append(f"{name}/{key}: {e}")
                    return url
            return f"img/{file.name}"

        def art(m):
            source = HERE / "art" / name / f"{m[1]}.webp"
            if not source.exists():
                failed.append(f"{name}/{m[1]}: art not generated")
                return ""
            (out / "img").mkdir(exist_ok=True)
            (out / "img" / source.name).write_bytes(source.read_bytes())
            return f"img/{source.name}"

        html = page.read_text()
        html = re.sub(r"\{\{art:([a-z0-9_]+)\}\}", art, html)
        html = re.sub(r"\{\{img:([a-z0-9_]+):(\d+)\}\}", photo, html)
        html = html.replace("{{css}}", css).replace("{{js}}", f"window.WA={json.dumps(wa)};\n{js}")
        html = re.sub(r'href="\{\{wa:([^}]*)\}\}"', lambda m: f'href="{wa}{urllib.parse.quote(m[1])}" target="_blank" rel="noopener"', html)
        if "{{" in html:
            raise SystemExit(f"{name}: unfilled placeholder {html[html.index('{{'):][:60]}")
        (out / "index.html").write_text(html)
        if name == "gym":   # the live gym site has always been linked as /gym.html
            (out / "gym.html").write_text(html)
        for old in (out / "img").glob("*.*"):
            if f"img/{old.name}" not in html:
                old.unlink()
        print("built", name)
    if failed:
        raise SystemExit("photos that did not download:\n" + "\n".join(failed))


if __name__ == "__main__":
    main()
