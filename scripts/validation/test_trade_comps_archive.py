"""Trade comps must not rewrite the legacy pick sample or include pending trades."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "sync_trade_history", Path(__file__).resolve().parents[1] / "sync" / "sync_trade_history.py"
)
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


class TradeCompsArchiveTests(unittest.TestCase):
    def test_season_team_names_are_additive_and_use_only_public_labels(self):
        labels=sync.team_labels({
            1:{"team_name":" Just Run Power ","owner_username":"not stored"},
            2:{"team_name":None},
            3:{"team_name":"   "},
            4:{"team_name":"<respectable team name>"},
        })
        self.assertEqual(labels,{"1":"Just Run Power","4":"<respectable team name>"})
        archive=sync.build_archive([{"season":"2024"}],[],0,{"2024":labels})
        self.assertEqual(archive["team_labels_by_season"],{"2024":labels})
        self.assertEqual(archive["trade_comps"],[])
        self.assertEqual(archive["trades_with_picks"],[])

    def test_sync_keeps_players_picks_faab_and_legacy_subset(self):
        player_swap = {
            "transaction_id": "101",
            "status": "complete",
            "type": "trade",
            "created": 1797500000123,
            "status_updated": 1797500056789,
            "roster_ids": [1, 2],
            "adds": {"200": 1, "201": 2},
        }
        with_pick = {
            **player_swap,
            "transaction_id": "102",
            "adds": {"201": 2},
            "draft_picks": [{"owner_id": 1, "season": "2027", "round": 2, "roster_id": 8}],
            "waiver_budget": [{"sender": 1, "receiver": 2, "amount": 5}],
        }
        with patch.object(sync, "MAX_WEEK", 2), patch.object(sync, "fetch_json", side_effect=[
            [player_swap, with_pick, {**player_swap, "transaction_id": "103", "status": "pending"},
             {**player_swap, "transaction_id": "104", "type": "waiver"}],
            [player_swap],
        ]):
            receipt = sync.pull_season_trades("11", "2026", {
                "200": {"first_name": "Example", "last_name": "Player"},
                "201": {"full_name": "Other Player"},
            }, {1: {"team_name": "Test One"}, 2: {"team_name": "Test Two"}})
        archive = sync.build_archive([], receipt, synced_at=1797500100)
        self.assertEqual(archive["synced_at"], 1797500100)
        self.assertEqual([row["transaction_id"] for row in archive["trade_comps"]], ["101", "102"])
        self.assertEqual(len(archive["trades_with_picks"]), 1)
        legacy = archive["trades_with_picks"][0]
        self.assertEqual(set(legacy), {"transaction_id", "league_season", "week", "created", "sides"})
        self.assertEqual(legacy["sides"][0]["team_name"], "Test One")
        self.assertEqual(legacy["sides"][0]["received_picks"][0]["original_roster_id"], 8)
        player_only = archive["trade_comps"][0]
        self.assertEqual(player_only["completed"], 1797500056789)
        self.assertEqual(player_only["sides"][0]["received_players"][0]["name"], "Example Player")
        self.assertEqual(player_only["sides"][1]["received_players"][0]["player_id"], "201")
        self.assertNotIn("team_name", player_only["sides"][0])
        self.assertEqual(archive["trade_comps"][1]["sides"][1]["received_faab"], [5])

    def test_missing_receipt_identity_aborts_refresh(self):
        with patch.object(sync, "fetch_json", return_value=[{"type": "trade", "status": "complete"}]):
            with self.assertRaises(ValueError):
                sync.pull_season_trades("11", "2026", {}, {})


if __name__ == "__main__":
    unittest.main()
