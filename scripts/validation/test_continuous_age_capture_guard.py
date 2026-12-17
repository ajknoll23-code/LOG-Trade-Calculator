#!/usr/bin/env python3
"""Check capture preflight without contacting Sleeper or writing evidence."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import capture_prospective_trade_evidence as capture
import snapshot_values

class AgeCaptureGuardTest(unittest.TestCase):
    def test_fresh_missing_vintage_and_one_stale_center(self):
        cfg = snapshot_values.load_from_html(capture.INDEX)
        self.assertIsNotNone(cfg["non_rb_fv_as_of"])
        self.assertEqual(len(cfg["verified_non_rb_dob"]), 331)
        original = json.loads(capture.FV_PATH.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "uncertainty.json"
            def write(doc):
                fixture.write_text(json.dumps(doc), encoding="utf-8")
            with patch.object(capture, "FV_PATH", fixture):
                write(original)
                self.assertEqual(len(capture.load_fv()), 565)
                missing = dict(original)
                missing.pop("non_rb_fv_as_of")
                write(missing)
                with self.assertRaisesRegex(RuntimeError, "vintage differs"):
                    capture.load_fv()
                stale = dict(original, players={**original["players"]})
                key = "zack baun"
                stale["players"][key] = dict(stale["players"][key])
                stale["players"][key]["center_value"] += 1
                write(stale)
                with self.assertRaisesRegex(RuntimeError, "Stale non-RB FV centers for 1"):
                    capture.load_fv()

if __name__ == "__main__":
    unittest.main()
