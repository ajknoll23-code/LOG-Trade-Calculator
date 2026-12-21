from pathlib import Path
import unittest
import json,tempfile
from types import SimpleNamespace
import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from repricing import neutral,apportion,swap_neighbors,reprice,MODES,CAPS
from starter_marginal import exact_marginals,optimized,GROUPS,POS
from evaluate import historical_board,evidence_board
from prospective_pairs import outcomes,identity,grade,digest
from availability_guard import guard
from stability import forecast
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge

P=(Path(__file__).resolve().parents[1]/'fv-weekly-usage-v1')

def frame(n=25):
    return pd.DataFrame({'id':[str(i) for i in range(n)],
        'pos':'WR','fv':np.arange(n)*10+1000,'stage':n-np.arange(n,dtype=float),
        'simple':n-np.arange(n),'year2':n-np.arange(n),'protected':False})

class TestPrice(unittest.TestCase):
    def test_deterministic_largest_remainder(self):
        self.assertEqual(apportion([2,2,2],2,['b','c','a']).tolist(),[1,0,1])
        np.testing.assert_array_equal(neutral([5,-10,0,2],['a','b','c','d']),[5,-7,0,2])
        self.assertTrue(np.all(neutral([3,2,1],['a','b','c'])==0))
    def test_random_integer_conservation(self):
        rng=np.random.default_rng(4281)
        for i in range(300):
            d=rng.integers(-300,301,size=50)
            a=neutral(d,[str(q) for q in range(50)])
            self.assertEqual(a.sum(),0)
            self.assertTrue((abs(a)<=abs(d)).all())
            self.assertTrue(((a==0)|(np.sign(a)==np.sign(d))).all())
    def test_all_modes_protect_exact_anchor_and_missing_forecast(self):
        d=frame();d.loc[5,'protected']=True;d.loc[7,'stage']=np.nan
        d.loc[7,'protected']=True
        r=reprice(d)
        for m in MODES:self.assertTrue(r.loc[[5,7],m].equals(d.loc[[5,7],'fv']))
        for m,(pct,hard) in CAPS.items():
            move=(r[m]-d.fv)
            self.assertEqual(move.sum(),0)
            self.assertTrue((move.abs()<=np.minimum(d.fv*pct,hard)).all())
        self.assertGreater(int(r.cap05.ne(d.fv).sum()),0)
        self.assertListEqual(r.qb_dl_cap05.tolist(),d.fv.tolist())
    def test_swaps_never_disturb_third_row_order(self):
        d=frame(22)
        # Stage lopsided neighbor corrections, including two potential overlaps.
        for a,b in ((0,20),(1,17),(3,18),(4,14),(8,21),(9,12),(10,16)):
            d.loc[[a,b],['stage','simple','year2']]=d.loc[[b,a],['stage','simple','year2']].to_numpy()
        d.loc[4,'protected']=True
        d.loc[12,'fv']=d.loc[11,'fv']
        before=d.fv.to_numpy()
        after=swap_neighbors(d).to_numpy()
        self.assertGreater(int((before!=after).sum()),0)
        np.testing.assert_array_equal(np.sort(before),np.sort(after))
        self.assertEqual(after[4],before[4])
        self.assertEqual(after[11],before[11])
        self.assertEqual(after[12],before[12])
        tr=np.sign(before[:,None]-before[None,:])
        pr=np.sign(after[:,None]-after[None,:])
        self.assertTrue(((tr!=pr).sum(axis=1)<=1).all())
    def test_no_movement_if_signal_measures_disagree(self):
        d=frame()
        d['year2']=np.arange(len(d))
        r=reprice(d)
        for m in (*CAPS,'adjacent_swap'): self.assertTrue(r[m].equals(d.fv))
        self.assertTrue(r.half.ne(d.fv).any())
    def test_bad_input_fails_closed(self):
        d=frame();d.loc[1,'fv']=0
        with self.assertRaises(ValueError):reprice(d)
        d=frame();d.loc[1,'stage']=np.inf
        with self.assertRaises(ValueError):reprice(d)
    def test_archive_keys_need_both_current_and_dated_identity_agreement(self):
        base={'sources':{'sleeper':{'projections':[{'player':'J. Brown','sleeper_id':'11'}],'category_projections':[]}},
              'model':{'calculator_values':{'j brown':{'pos':'WR','value':100}}}}
        self.assertEqual(len(historical_board(base,{'j brown':'22'})),0)
        self.assertEqual(len(historical_board(base,{'j brown':'11'})),1)
        echo={'rosters':{'1':{'players':[{'key':'j brown','player_id':'11'}]}},'fundamental_values':{'j brown':{'pos':'WR','fv':100}}}
        self.assertEqual(len(evidence_board(echo,{'j brown':'11'})),1)
        echo['fundamental_values']['j brown']['sleeper_id']='22'
        self.assertEqual(len(evidence_board(echo,{'j brown':'22'})),0)

class TestMarginal(unittest.TestCase):
    @staticmethod
    def brute(rows,setup):
        slots=[p for p in (*POS,*GROUPS) for _ in range(setup.get(p,0))]
        matrix=np.zeros((len(slots),len(rows)+len(slots)))
        for j,s in enumerate(slots):
            e=GROUPS.get(s,(s,))
            matrix[j,:len(rows)]=[v if p in e else -1e6 for v,i,p in rows]
        row,col=linear_sum_assignment(matrix,maximize=True)
        return matrix[row,col].sum()
    def test_dedicated_flex_definition(self):
        r=[(24,'A','QB'),(23,'B','QB'),(22,'C','WR'),(18,'D','WR'),(15,'E','RB'),(8,'F','RB'),(7,'G','TE')]
        rule={'QB':1,'WR':1,'RB':1,'FLEX':1,'SUPER_FLEX':1}
        self.assertEqual(optimized(r,rule)[0],102)
        a=dict(exact_marginals(r,rule))
        self.assertEqual(a['A'],16)
        self.assertEqual(a['D'],10)
    def test_exact_optimizer_against_assignment_and_knockouts(self):
        r=np.random.default_rng(1591)
        for n in range(45):
            rows=[(float(r.integers(-5,43)),str(i),p) for p in POS for i in range(POS.index(p)*9,POS.index(p)*9+9)]
            setup={p:int(r.integers(0,4)) for p in (*POS,*GROUPS)}
            full,self_sel=optimized(rows,setup)
            self.assertEqual(full,self.brute(rows,setup))
            margins=dict(exact_marginals(rows,setup))
            for _,i,p in rows:
                expected=full-self.brute([z for z in rows if z[1]!=i],setup)
                self.assertEqual(margins.get(i,0),expected)
class TestForecastGovernance(unittest.TestCase):
    def test_batch_weighted_ridge_matches_reference(self):
        r=np.random.default_rng(75)
        x=r.normal(size=(60,6));y=r.normal(size=60)
        years=np.repeat([2019,2020,2021],20);v=r.normal(size=(7,6))
        recipe=np.array([[1,1,1],[1,0,2],[0,1,2]])
        b=forecast(x,y,years,[2019,2020,2021],recipe,v)[:,:,0]
        for j,m in enumerate(recipe):
            mask=np.repeat(np.arange(len(x)),m[(years-2019)])
            xp,yp=x[mask],y[mask]
            z=StandardScaler().fit(xp)
            expected=Ridge(alpha=20).fit(z.transform(xp),yp).predict(z.transform(v))
            np.testing.assert_allclose(b[j],expected,rtol=1e-10,atol=1e-12)
    def test_forward_whole_pair_closed_when_one_receipt_conflicts(self):
        labels={'policies':{'test':[{'pos':'QB','promoted_gsis':'p','demoted_gsis':'q'},{'pos':'WR','promoted_gsis':'x','demoted_gsis':'y'}]}}
        base=({'p':10.0,'q':20.,'x':25,'y':0},set(),{})
        forward=({'p':30.,'q':10.,'x':0,'y':20},set(['x']),{})
        s=outcomes(labels,[base,forward],[1.,.65])['test']['all']
        self.assertEqual(s['new_order_better'],1)
        self.assertEqual(s['excluded_source_conflict'],1)
        s=outcomes(labels,[base],[1.0])['test']['all']
        self.assertEqual(s['new_order_better'],1)
        self.assertEqual(s['prior_order_better'],1)
    def test_precapture_manifest_third_party_identity_fails_closed(self):
        make=lambda i,j,k,m:{'pos':'QB','promoted_sleeper_id':i,'demoted_sleeper_id':j,'promoted_gsis':k,'demoted_gsis':m}
        with self.assertRaises(ValueError):identity({'one':[make('1','2','a','a')]})
        with self.assertRaises(ValueError):identity({'one':[make('1','2','a','b')],'two':[make('1','2','c','b')]})
        self.assertEqual(len(identity({'one':[make('1','2','a','b')],'two':[make('2','1','b','a')]})),2)
    def test_available_variant_protects_short_suspension_code_and_missing_status(self):
        d=frame();d['cap05']=d.fv;d['adjacent_swap']=d.fv;d['duplicate_id']=False
        dec=pd.DataFrame(columns=['sleeper','direction','current_fv','status'])
        cache={i:{'status':'Active','injury_status':None} for i in d.id}
        cache['3']['injury_status']='Sus'
        cache['4']['status']=None
        cache['5']['injury_status']='Questionable'
        bands=guard(d,cache,dec,strict=True)
        for i in [3,4,5]:
            self.assertTrue(bands.loc[i,'availability_veto'])
            self.assertEqual(bands.loc[i,'swap_guarded_current'],bands.loc[i,'fv'])
        self.assertFalse(guard(d,cache,dec,strict=False).loc[5,'availability_veto'])
    def test_manifest_wrong_contents_never_creates_a_grade(self):
        with tempfile.TemporaryDirectory() as root:
            r=Path(root)
            m=r/'manifest.json'
            m.write_text('{"bad":1}')
            path=r/'out.json'
            a=SimpleNamespace(manifest=m,frozen_sha256='0'*64,output=path)
            with self.assertRaises(ValueError):grade(a)
            self.assertFalse(path.exists())

if __name__=='__main__':unittest.main()
