"""Seal prior retirement receipts in the repo; this is not permission to deploy."""
import hashlib,json,math,re,tempfile,unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
import snapshot_values as fv

ROOT=Path(__file__).resolve().parents[2]
def verify(root,cfg):
    priors=cfg.get('numeric_price_carryforwards',{})
    proofs=cfg.get('numeric_price_successors',{})
    prior_date=cfg.get('numeric_priors_as_of')
    for key,proof in proofs.items():
        p=priors.get(key)
        assert p is not None,key
        digest=proof.get('receipt')
        assert isinstance(digest,str) and re.fullmatch(r'[0-9a-f]{64}',digest),key
        stamped=proof.get('reviewedAt')
        # Strict, settled scope. Allow the record on CI's current date; it
        # may not first apply to an earlier old/correctly pinned quote replay.
        today=datetime.now(fv.timezone.utc)
        date=datetime.strptime(stamped,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=fv.timezone.utc)
        assert date.strftime("%Y-%m-%dT%H:%M:%SZ")==stamped and prior_date < stamped and date<=today,key
        raw=proof.get('observedRaw')
        assert (isinstance(raw,(int,float)) and not isinstance(raw,bool) and math.isfinite(raw)
                and .15<=raw<=1.55 and cfg['prod_mult'].get(key)==raw),key
        id=str(proof.get('id') or '')
        assert re.fullmatch(r'[1-9][0-9]{0,11}',id) and str(p.get('id'))==id and proof.get('pos')==p['pos'],key
        file=root/'research/numeric-prior-successors'/f'{digest}.json'
        assert file.is_file() and not file.is_symlink(),str(file)
        data=file.read_bytes()
        assert hashlib.sha256(data).hexdigest()==digest,str(file)
        body=json.loads(data)
        assert body['schema_version']==1 and body['reason']=='measured_production_replaces_numeric_carryforward',key
        assert (body['sleeper_id'],body['key'],body['pos'],body['raw'],body['reviewed_at'])==(id,key,p['pos'],raw,stamped),key
        assert re.fullmatch(r'[0-9a-f]{40}',body['data_revision']),key
        assert body['approval_scope']=='single_exact_numeric_prior',key
    return len(proofs)

class Guard(unittest.TestCase):
    def test_no_unreceipted_config(self):
        for path in (ROOT/'index.html', ROOT/'free-agent-board.html'):
            cfg=fv.load_from_html(path)
            self.assertTrue(cfg['numeric_priors_enabled'])
            verify(ROOT,cfg)

    def test_exact_artifact_and_guard(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);receipt_dir=root/'research/numeric-prior-successors';receipt_dir.mkdir(parents=True)
            date='2026-12-21T06:30:00Z'; key='example rb'
            data={'schema_version':1,'reason':'measured_production_replaces_numeric_carryforward','sleeper_id':'123','key':key,
                  'pos':'RB','raw':.16,'reviewed_at':date,'data_revision':'1'*40,'approval_scope':'single_exact_numeric_prior'}
            encoded=json.dumps(data).encode()
            h=hashlib.sha256(encoded).hexdigest(); path=receipt_dir/f'{h}.json'
            proof={'id':'123','pos':'RB','observedRaw':.16,'reviewedAt':date,'receipt':h}
            cfg={'numeric_price_carryforwards':{key:{'id':'123','pos':'RB','carry':.22}},
                 'numeric_price_successors':{key:proof},'numeric_priors_as_of':'2026-12-21T06:29:00Z','prod_mult':{key:.16}}
            clock=fv.datetime.fromisoformat('2026-12-21T06:40:00+00:00')
            import datetime as dt
            class Fixed(dt.datetime):
                @classmethod
                def now(cls,tz=None):return clock
            with patch(__name__+'.datetime',Fixed):
                with self.assertRaises(AssertionError):verify(root,cfg)
                path.write_bytes(encoded)
                self.assertEqual(verify(root,cfg),1)
                cfg['prod_mult'][key]=.17
                with self.assertRaises(AssertionError):verify(root,cfg)
                cfg['prod_mult'][key]=.16
                path.write_bytes(encoded+b'\n')
                with self.assertRaises(AssertionError):verify(root,cfg)
    def test_static_prices_ignore_roles(self):
        for file in ('index.html','free-agent-board.html'):
            cfg=fv.load_from_html(ROOT/file)
            expected={k:v['value'] for k,v in fv.compute_all_values(cfg).items()}
            for role in cfg['role_mult']:
                for v in cfg['player_db'].values():v['role']=role
                self.assertEqual(expected,{k:v['value'] for k,v in fv.compute_all_values(cfg).items()})

if __name__=='__main__':unittest.main()
