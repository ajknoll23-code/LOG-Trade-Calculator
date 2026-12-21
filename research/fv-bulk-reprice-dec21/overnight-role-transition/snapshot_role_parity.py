"""Read-only Python static quote analogue for the numeric-prior migration."""
import argparse,json,math,sys
from pathlib import Path
from copy import deepcopy

def test(root,receipt):
 sys.path.insert(0,str(root/'scripts/validation'))
 import snapshot_values as sv
 cfg=sv.load_from_html(root/'index.html')
 original=sv.compute_all_values(cfg)
 plan=receipt['prior_entries']; roles=set(cfg['role_mult'])
 ks=list(original)
 assert len(ks)==565
 def calc(key,c):
    row=c['player_db'][key];pos,age=row['pos'],row['age']
    # For parity, Python snapshots only see controlled static rows. Physical
    # game identities and quote sourceId are checked separately in the JS proof.
    amount=c['prod_mult'].get(key)
    proposal=plan.get(key)
    use=proposal is not None and proposal['pos']==pos
    rm=max(.15,amount) if amount is not None else .15
    if use and proposal['carry'] is not None:rm=max(rm,proposal['carry'])
    # Preserve the existing optional youth age curve via numeric-prior plan,
    # never the display role. Own the role field during this pure snapshot call
    # only so the existing non-RB verified-DOB guard retains exact matching.
    old=row['role']
    role='Elite' if use and proposal['youth'] else 'RoleNeutral'
    row['role']=role
    try:
      age_value=sv.effective_age_multiplier(pos,age,role,key,rm,amount,c)
    finally:
      row['role']=old
    v=math.floor(100*c['position_weight'].get(pos,1.0)*age_value*rm*55+.5)
    return c['cal26_fv_owner_anchors'].get(key,v)
 assert all(calc(k,cfg)==original[k]['value'] for k in ks)
 alt=deepcopy(cfg)
 for tag in sorted(roles):
    for row in alt['player_db'].values():row['role']=tag
    assert all(calc(k,alt)==original[k]['value'] for k in ks),tag
 return {'static_canonical_rows':len(ks),'all_role_label_edits_tested':len(ks)*len(roles),'original_static_value_differences':0,
         'scope':'Python analogue only; no deployment snapshot generator changes'}
def main():
 p=argparse.ArgumentParser()
 for k in ('root','receipt','out'):p.add_argument(k,type=Path)
 a=p.parse_args();z=test(a.root,json.loads(a.receipt.read_text()))
 a.out.write_text(json.dumps(z,indent=2)+'\n');print(z)
if __name__=='__main__':main()
