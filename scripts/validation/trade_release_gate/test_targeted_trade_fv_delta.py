import copy
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from check_targeted_trade_fv_delta import validate, read_allowlist
def player(value=3000,raw=.6,id_='123456',role='Starter',team='CIN',pos='QB',age=28):
    return dict(id=id_,pos=pos,age=age,role=role,team=team,fallback_team=team,value=value,raw=raw)
def rows():return {'sample player':player(),'control':player(1000,.22,'98001')}
def fixture():
    a=rows();b=rows();b['sample player']=player(3300,.66)
    policy={'max_fv_relative_change':'0.35','players':{'sample player':{'id':'123456','position':'QB','deltas':{'value':[3000,3300],'raw':[.6,.66]}}}}
    return a,b,policy

class DeltaGuard(unittest.TestCase):
    def test_expected_small_delta(self):
        a,b,p=fixture()
        out=validate(a,b,{}, {}, p)
        self.assertEqual(out['changes'],1)
        self.assertEqual(out['canonical_rows'],2)
    def test_missing_expected_change_or_addition(self):
        a,b,p=fixture()
        with self.assertRaisesRegex(ValueError,'did not occur'):validate(a,a,{}, {},p)
        b['extra']=player(id_='99999')
        with self.assertRaisesRegex(ValueError,'appeared or disappeared'):validate(a,b,{}, {},p)
    def test_lagging_or_unknown_price_and_role_change(self):
        a,b,p=fixture();b['control']['raw']=.45
        with self.assertRaisesRegex(ValueError,'Unexpected change'):validate(a,b,{}, {},p)
        a,b,p=fixture();b['sample player']['role']='Elite'
        with self.assertRaisesRegex(ValueError,'kind of change'):validate(a,b,{}, {},p)
    def test_identity_and_primary_position(self):
        for field,val in [('age',29),('pos','RB'),('id','987546')]:
            a,b,p=fixture();b['sample player'][field]=val
            with self.assertRaisesRegex(ValueError,'age, eligible position or stable ID'):validate(a,b,{}, {},p)
        a,b,p=fixture();p['players']['sample player']['id']='999999'
        with self.assertRaisesRegex(ValueError,'identity proof'):validate(a,b,{}, {},p)
        a,b,p=fixture()
        a['control']['id']=b['control']['id']='123456'
        with self.assertRaisesRegex(ValueError,'not unique'):validate(a,b,{}, {},p)
    def test_owner_anchor_and_protected_controls(self):
        a,b,p=fixture();anchor={'owner_controls':{'anchors':{'sample player':3000}}}
        with self.assertRaisesRegex(ValueError,'owner anchor'):validate(a,b,anchor,anchor,p)
        with self.assertRaisesRegex(ValueError,'protected valuation'):validate(a,b,{}, {'position':{'QB':1}},p)
    def test_exact_relative_cap_including_round_boundary(self):
        a,b,p=fixture(); b['sample player']['value']=4050;p['players']['sample player']['deltas']['value'][1]=4050
        self.assertEqual(validate(a,b,{},{},p)['changes'],1)
        b['sample player']['value']=4051;p['players']['sample player']['deltas']['value'][1]=4051
        with self.assertRaisesRegex(ValueError,'exceeds'):validate(a,b,{},{},p)
        p['max_fv_relative_change']='0.36'
        with self.assertRaisesRegex(ValueError,'must be'):validate(a,b,{},{},p)
    def test_decimal_raw_and_no_false_team_changes(self):
        a,b,p=fixture();p['players']['sample player']['deltas']['raw']=['.600000','.660']
        self.assertEqual(validate(a,b,{},{},p)['changes'],1)
        p['players']['sample player']['deltas']['raw'][1]='NaN'
        with self.assertRaisesRegex(ValueError,'Non-finite'):validate(a,b,{},{},p)
    def test_team_role_only(self):
        a,b,p=fixture();b=copy.deepcopy(a);b['sample player']['role']='Depth';b['sample player']['team']='FA'
        p['players']['sample player']['deltas']={'role':['Starter','Depth'],'team':['CIN','FA']}
        self.assertEqual(validate(a,b,{},{},p)['changes'],1)

    def test_allowlist_duplicate_json_keys_are_rejected(self):
        with TemporaryDirectory() as tmp:
            f=Path(tmp)/'case.json'
            f.write_text('{"players":{"same":1,"same":2},"max_fv_relative_change":0.35}')
            with self.assertRaisesRegex(ValueError,'Duplicate key'):
                read_allowlist(f)
