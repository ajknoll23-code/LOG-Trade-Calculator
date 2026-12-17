"""Synthetic roster and receipt cases; the score replay requires no data for these tests."""
import copy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from decimal import Decimal
import unittest
from log_2026_scoring_shadow import EXPECTED
from replay_log_scoring_receipts import compare_week, positions_from_rosters

def rosters():
    return {'rosters':[dict(roster_id=i,starters=[]) for i in range(1,13)]}

def matchups():
    out=[dict(roster_id=i,players_points={}) for i in range(1,13)]
    out[0]['players_points']={'11':0,'12':9,'16':19,'13':0,'14':0,'15':840,'NE':12}
    return out

class ReceiptTests(unittest.TestCase):
    def test_keeps_active_zero_and_reports_exclusions_and_mismatch(self):
        m=compare_week(EXPECTED,{
            '11':{'off_snp':12}, '12':{'def_snp':47,'idp_def_td':1,'idp_safe':1},
            '13':{'off_snp':0}, '16':{'def_snp':20,'idp_blk_kick':1,'idp_sack':1},
        }, matchups(),{'11':'QB','12':'DB','13':'WR','14':'TE','16':'DL'},1)
        self.assertEqual((m['scored_pairs'],m['exact_pairs'],m['mismatches']), (3,2,1))
        self.assertEqual(m['skipped'],{'no_recorded_activity':1,'missing_raw_stats':1})
        self.assertEqual(m['unverified_nonzero'],0)
        [example]=m['example_differences']
        self.assertEqual(example['sleeper_id'],'16')
        self.assertEqual(tuple(Decimal(example[k]) for k in ('published','shadow','delta')),(19,9,-10))

    def test_nonzero_receipt_without_evidence_is_explicit(self):
        m=compare_week(EXPECTED,{},matchups(),{'11':'QB','12':'LB'})
        self.assertEqual(m['scored_pairs'],0)
        self.assertEqual(m['unverified_nonzero'],1)

    def test_cli_fails_closed_for_wrong_partial_or_empty_data(self):
        with TemporaryDirectory() as path:
            root=Path(path)
            r=rosters()
            r['rosters'][0]['starters']=[dict(player_id=12,position='DL')]
            (root/'league.json').write_text(json.dumps(dict(season='2026',total_rosters=12,scoring_settings=EXPECTED)))
            (root/'rosters.json').write_text(json.dumps(r))
            (root/'stats').mkdir();(root/'matched').mkdir()
            m=matchups(); m[0]['players_points']={'12':6}
            (root/'matched'/'1.json').write_text(json.dumps(m))
            command=[sys.executable,str(Path(__file__).with_name('replay_log_scoring_receipts.py')),
                     '--league',str(root/'league.json'),'--rosters',str(root/'rosters.json'),
                     '--stats-dir',str(root/'stats'),'--matchups-dir',str(root/'matched'),'--through-week','1']
            for stats,expected in [({'12':{'def_snp':10,'idp_def_td':1}},0),
                                   ({'12':{'def_snp':10,'idp_def_td':2}},1),
                                   ({},1)]:
                (root/'stats'/'1.json').write_text(json.dumps(stats))
                run=subprocess.run(command,check=False,capture_output=True,text=True)
                self.assertEqual(run.returncode,expected,run.stderr)
                self.assertEqual(json.loads(run.stdout)['receipts_covered_and_exact'],expected==0)

    def test_completeness_and_collision_guards(self):
        r=rosters()
        r['rosters'][0]['starters']=[dict(player_id=11,position='DE'),dict(player_id=17,position='K')]
        r['rosters'][1]['reserve_ir']=[dict(player_id='12',position='SS')]
        self.assertEqual(positions_from_rosters(r),{'11':'DL','12':'DB'})
        bad=copy.deepcopy(r); bad['rosters'][2]['taxi']=[dict(player_id='11',position='DT')]
        with self.assertRaisesRegex(ValueError,'more than one roster slot'):
            positions_from_rosters(bad)
        with self.assertRaisesRegex(ValueError,'Complete twelve-roster'):
            positions_from_rosters({'rosters':r['rosters'][:11]})
        with self.assertRaisesRegex(ValueError,'Complete twelve-roster'):
            compare_week(EXPECTED,{},matchups()[1:],{})
        bad=matchups();bad[11]['players_points']={'12':0}
        with self.assertRaisesRegex(ValueError,'Duplicate player ID'):
            compare_week(EXPECTED,{},bad,{'12':'DB'})
