"""Offline test: the owner's taste file reaches the reel writer's prompt, and an empty file adds nothing."""
import pathlib, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from src import taste

real = taste.block()
assert "feel it first" in real and "cow" in real and "<!--" not in real and len(real) < taste.LIMIT + 200
taste.PATH = pathlib.Path(tempfile.mkdtemp()) / "taste.md"
assert taste.block() == ""
taste.PATH.write_text("# Taste\n\n- one line\n")
assert taste.block().endswith("- one line\n")
src = (pathlib.Path(__file__).resolve().parent.parent / "src" / "agents" / "scriptwriter.py").read_text(encoding="utf-8")
assert "{taste.block()}" in src
print("taste_test ok")
