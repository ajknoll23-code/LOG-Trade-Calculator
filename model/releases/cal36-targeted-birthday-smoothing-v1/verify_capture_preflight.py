"""Verify the static research intake stays identical in scope and fail-closed."""
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
import json
import sys

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / "scripts/validation"))
import capture_prospective_trade_evidence as capture
import snapshot_values

manifest = json.loads(Path(__file__).with_name("release.json").read_text())["scope"]
source = root / "index.html"
cfg = snapshot_values.load_from_html(source)
input_file = root / "scripts/artifacts/generated/value_uncertainty.json"
artifact = json.loads(input_file.read_text())
capture.INDEX = source
with TemporaryDirectory() as tmp:
    target = Path(tmp) / "ranges.json"
    capture.FV_PATH = target
    def replay(payload):
        target.write_text(json.dumps(payload))
        return capture.load_fv()
    def rejected(payload, needle):
        try:
            replay(payload)
        except RuntimeError as e:
            assert needle in str(e), str(e)
        else:
            raise AssertionError("Prospective capture accepted known-stale pricing")
    rows = replay(artifact)
    assert set(rows) == set(cfg["player_db"]), "Research membership must not grow"
    for k, v in manifest.items():
        if v["authority"] == "static":
            assert rows[k]["fv"] == artifact["players"][k]["center_value"]
            assert k in cfg["verified_non_rb_dob"]
            for field in ("center", "removed"):
                stale = deepcopy(artifact)
                if field == "center":
                    stale["players"][k]["center_value"] += 1
                else:
                    stale["players"].pop(k)
                rejected(stale, "Stale non-RB FV centers")
        else:
            assert k not in cfg["verified_non_rb_dob"] and k not in rows
    wrong = deepcopy(artifact); wrong["non_rb_fv_as_of"] = "2026-12-16"
    rejected(wrong, "Non-RB FV vintage differs")
print(f"PASS: {len(rows)} static capture rows; runtime-only proofs excluded, stale center and vintage gates intact.")
