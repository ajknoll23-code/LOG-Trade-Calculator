import json
from pathlib import Path
import unittest
import pandas as pd
import backtest as b
from grade import grade
from freeze import exact_pairs

class ResearchChecks(unittest.TestCase):
    def test_points_and_nonstacking_yardage_bonuses(self):
        s=json.loads((Path(__file__).resolve().parents[1]/
              'player-role-v2/player_role_v2_b41c_league_scoring_snapshot.json').read_text())['scoring_settings']
        cols=set(b.SCORE)|{'def_punt_blocks','def_pat_blocks','def_fg_blocks'}
        d=pd.DataFrame(0,index=range(2),columns=sorted(cols))
        d.loc[0,['passing_yards','passing_tds','passing_interceptions','carries','rushing_yards','receiving_yards','receptions']]=[400,3,1,5,200,100,7]
        d.loc[1,['def_tackles_solo','def_tackle_assists','def_sacks','def_pass_defended','def_qb_hits']]=[8,2,2,3,3]
        actual=b.score(d,s)
        self.assertAlmostEqual(actual[0], 16+12-2+1+20+10+3.5+3+3+2)
        self.assertAlmostEqual(actual[1],12+1.5+6+9+6+2+2+2)
    def test_role_jump_is_shrunk(self):
        def frame(weeks,share):
            return pd.DataFrame({'week':weeks,'points':5,'share':share,'role':share,'second':share})
        old=frame(list(range(1,18)),.2)
        cur=frame(list(range(1,11)),[.2]*6+[.8]*4)
        f=dict(zip(b.USAGE,b.features(old,cur,24,10),strict=True))
        self.assertAlmostEqual(f['recent_role'],.8)
        self.assertAlmostEqual(f['role_delta'],(.8-.2)*4/7)
    def test_historical_cutoff_excludes_players_first_seen_later(self):
        use={}
        scores={}
        for y in range(2015,2026):
            use[y]={};scores[y]={}
        use[2015]['control']=pd.DataFrame({'week':[1,2,3], 'points':3,'share':.5,'role':.5,'second':.5,'pos':'QB'})
        use[2016]['future']=use[2015]['control'].assign(week=[8,9,10])
        dates={(y,w):f'{y}-11-01' for y in range(2016,2025) for w in b.WEEKS}
        result=b.build(pd.Series(dates),{'control':'1992-02-01','future':'1995-03-01'},scores,use)
        self.assertFalse(((result.year==2016)&(result.week==6)&(result.id=='future')).any())
        self.assertTrue(((result.year==2016)&(result.week==10)&(result.id=='future')).any())

    def test_partial_outcome_season_is_rejected(self):
        schedule=pd.DataFrame([dict(season=2027,game_type='REG',game_id='x')])
        stats=pd.DataFrame([dict(season=2027,season_type='REG',game_id='x')])
        with self.assertRaisesRegex(ValueError, 'not fully final'):
            grade(pd.DataFrame(),stats,schedule,{})

    def test_freeze_rejects_ambiguous_ids_and_accepts_position_alias(self):
        ss=pd.DataFrame({'id':['x','y'],'pos':['DB','QB'],'scoring':[8,10],'usage':[7,12]})
        ys=pd.DataFrame({'gsis_id':['x','y','other'],'pfr_id':['p','q','r'],
            'sleeper_id':['1','2','2'],'position':['S','QB','QB']})
        roster=ys[['gsis_id','pfr_id']]
        q=pd.DataFrame({'id':['1','2'],'pos':['DB','QB'],'key':['A','B'],'fv':[8,9],'anchor':[None,None]})
        result=exact_pairs(ss,ys,roster,q)
        self.assertEqual(result.id.tolist(),['x'])

if __name__=='__main__':
    unittest.main()
