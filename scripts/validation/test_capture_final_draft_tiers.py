"""Offline integration of the live draft receipt with prospective evidence capture."""
from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import capture_prospective_trade_evidence as capture


class FinalDraftTierCaptureTests(unittest.TestCase):
    now = datetime(2026, 12, 17, 15, tzinfo=timezone.utc)

    def setUp(self):
        self.cfg = capture.read_json(capture.CONFIG)

    def _receipt(self):
        return capture.load_slot_projection(self.cfg, self.now)

    def test_real_receipt_matches_live_index_and_ignores_current_owner(self):
        receipt = self._receipt()
        self.assertEqual(receipt["basis"], "final_regular_season_lock")
        self.assertEqual(len(receipt["tiers"]), 12)
        self.assertEqual(capture.pick_tier({"season": "2027", "roster_id": 12,
                                            "owner_id": 3}, receipt),
                         ("late", "captured_slot_projection"))
        self.assertEqual(capture.pick_tier({"season": "2027", "roster_id": 3,
                                            "owner_id": 12}, receipt),
                         ("mid", "captured_slot_projection"))
        self.assertEqual(capture.pick_tier({"season": "2028", "roster_id": 12}, receipt),
                         ("mid", "future_pick_default_mid"))

    def test_wrong_league_or_season_uses_neutral_mid(self):
        for bad in (dict(self.cfg, league_id="123"), dict(self.cfg, season="2025")):
            with self.subTest(config=bad):
                receipt = capture.load_slot_projection(bad, self.now)
                self.assertIsNone(receipt)
                self.assertEqual(capture.pick_tier({"season": "2027", "roster_id": 12},
                                                    receipt),
                                 ("mid", "future_pick_default_mid"))

    def test_missing_malformed_wrong_and_future_receipts_are_not_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipt.json"
            canonical = capture.SLOT_PATH.read_bytes()
            with patch.object(capture, "SLOT_PATH", path), contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertIsNone(self._receipt())
                path.write_text("{")
                self.assertIsNone(self._receipt())
                for bad in (canonical.replace(b"1326679131051532288", b"1000000000000000000"),
                            canonical.replace(b'"12": "late"', b'"12": "mid"'),
                            canonical.replace(b'"status": "projected_from_regular_season_standings"',
                                              b'"status": "unverified"')):
                    path.write_bytes(bad)
                    self.assertIsNone(self._receipt())
                path.write_bytes(canonical)
                self.assertIsNone(capture.load_slot_projection(
                    self.cfg, datetime(2026, 12, 16, 15, tzinfo=timezone.utc)))
                self.assertIn("neutral mid", err.getvalue())

    def test_index_drift_does_not_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "index.html"
            text = capture.INDEX.read_text(encoding="utf-8")
            file.write_text(text.replace("12:'late'", "12:'mid'", 1), encoding="utf-8")
            self.assertNotEqual(text, file.read_text(encoding="utf-8"))
            with patch.object(capture, "INDEX", file), contextlib.redirect_stderr(io.StringIO()):
                self.assertIsNone(self._receipt())

    def test_cli_dry_run_capture_evaluates_future_trade_without_repricing_archived_trade(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.ExitStack() as ctx:
            root = Path(tmp)
            old_snapshot_path = root / "old_trade-evidence.json"
            old_trade_path = root / "trade_evidence.json"
            for attr, result in {
                "ROOT": root, "EVIDENCE_PATH": old_trade_path, "SNAPSHOT_DIR": root,
                "player_cache": lambda: {}, "load_fv": lambda: {},
                "load_mv": lambda fv=None: {}, "capture_rosters": lambda league, cache: {},
                "utc_now": lambda: self.now,
            }.items():
                ctx.enter_context(patch.object(capture, attr, result))
            read_json = capture.read_json
            ctx.enter_context(patch.object(capture, "read_json",
                                             side_effect=lambda path: {} if path == capture.V0_PATH
                                             else read_json(path)))
            ctx.enter_context(patch.object(capture.sys, "argv", ["capture_prospective_trade_evidence.py"]))
            out = ctx.enter_context(contextlib.redirect_stdout(io.StringIO()))
            capture.main()  # Real CLI invocation, with network and model payload mocked.
            self.assertEqual(list(root.iterdir()), [])
            payload = json.loads(out.getvalue())

            old_snapshot = dict(payload, draft_slot_projection=None)
            old_snapshot["captured_epoch_ms"] -= 3_600_000
            old_snapshot["captured_at_utc"] = "2026-12-17T14:00:00Z"
            old_snapshot_path.write_text(json.dumps(old_snapshot), encoding="utf-8")
            new_snapshot_path = root / "new_trade-evidence.json"
            new_snapshot_path.write_text(json.dumps(payload), encoding="utf-8")
            transaction = {
                "roster_ids": [3, 12], "draft_picks": [
                    {"season": "2027", "round": 1, "roster_id": 12, "owner_id": 3},
                    {"season": "2027", "round": 1, "roster_id": 3, "owner_id": 12},
                    {"season": "2028", "round": 1, "roster_id": 3, "owner_id": 12},
                ],
            }
            old_txn = dict(transaction, transaction_id="old",
                           created=payload["captured_epoch_ms"] - 1)
            new_txn = dict(transaction, transaction_id="new",
                           created=payload["captured_epoch_ms"] + 1)
            old_trade = capture.evaluate_trade(
                old_txn, (old_snapshot["captured_epoch_ms"], old_snapshot_path, old_snapshot), {})
            old_trade_path.write_text(json.dumps({"trades": {"old": old_trade}}), encoding="utf-8")
            ctx.enter_context(patch.object(capture, "all_current_trades", return_value=[old_txn, new_txn]))
            immutable = {path: path.read_bytes() for path in root.iterdir()}
            result = capture.build_evidence(new_snapshot_path)

            old, new = result["trades"]["old"], result["trades"]["new"]
            self.assertEqual(old, old_trade)
            self.assertEqual(old["sides"][0]["received_assets"][0]["tier_source"],
                             "future_pick_default_mid")
            first = new["sides"][0]["received_assets"][0]
            self.assertEqual((first["original_roster_id"], first["tier"],
                              first["tier_source"], first["fv"]),
                             ("12", "late", "captured_slot_projection", 4658))
            second, future = new["sides"][1]["received_assets"]
            self.assertEqual((second["original_roster_id"], second["tier"],
                              second["tier_source"], second["fv"]),
                             ("3", "mid", "captured_slot_projection", 5076))
            self.assertEqual((future["tier"], future["tier_source"]),
                             ("mid", "future_pick_default_mid"))
            self.assertEqual({path: path.read_bytes() for path in root.iterdir()}, immutable)


if __name__ == "__main__":
    unittest.main()
