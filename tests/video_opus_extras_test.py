"""The hand-written Opus motions (template/src/opus/extras, adapted from video-shotcraft) stay registered, catalogued and attributed. Offline."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
V = ROOT / "video-agent"


extras = json.loads((V / "opus_data" / "opus_extras.json").read_text())
ids = [m["id"] for m in extras]
assert ids == ["marker-underline-title", "impact-punch", "logo-lockup-outro"], ids
base = {m["id"] for m in json.loads((V / "opus_data" / "opus_motions.json").read_text())}
assert not base & set(ids), "extras must not collide with the imported catalog"
index = (V / "template/src/opus/extras/index.ts").read_text()
for m in extras:
    assert f"'{m['id']}'" in index and (V / "template/src/opus/extras" / f"{m['id']}.tsx").exists(), m["id"]
    src = (V / "template/src/opus/extras" / f"{m['id']}.tsx").read_text()
    assert f"id: '{m['id']}'" in src and "video-shotcraft" in src and "Apache-2.0" in src, m["id"]          # attribution lives in the file
    for k in ("title", "description", "useFor", "tags", "durationInFrames", "textProps", "colorProps", "props"):
        assert m.get(k), (m["id"], k)
    assert set(m["colorProps"]) <= {"ink", "accent"} and all(p in src for p in m["textProps"]), m["id"]
# the registry merges them in, and re-running the importer keeps doing so
assert "...EXTRA" in (V / "template/src/opus/registry.ts").read_text()
assert "...EXTRA" in (V / "scripts/import_opus.py").read_text()
# attribution and licence notice
notice = (V / "template/src/opus/THIRD_PARTY_NOTICES.md").read_text()
assert "Vincentwei1021/video-shotcraft" in notice and "Apache License 2.0" in notice
# the catalog lookup used by the scene builder sees the extras
agent_src = (V / "agent" / "opus.py").read_text()
assert "EXTRAS" in agent_src and "opus_extras.json" in agent_src
print("opus extras test passed: 3 shotcraft motions registered, catalogued, attributed")
