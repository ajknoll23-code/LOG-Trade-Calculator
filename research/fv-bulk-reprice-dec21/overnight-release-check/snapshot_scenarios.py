"""Prepare aligned W14 review cases; only temporary/research assets are written."""
import argparse,csv,json,collections
from pathlib import Path

CASE={'9228':('bryce young','QB',3946,4259,4350),
      '11752':('jeremiah trotter jr','LB',852,1282,1714),
      '13337':('emmett johnson','RB',1077,1077,1428),
      '4118':('alex anzalone','LB',2407,2407,2407)}
def main():
 p=argparse.ArgumentParser()
 p.add_argument('baseline',type=Path);p.add_argument('out',type=Path)
 a=p.parse_args();a.out.mkdir(exist_ok=True,parents=True)
 with a.baseline.open() as f:rows=list(csv.DictReader(f))
 n=collections.Counter(r['id'] for r in rows if r['id'])
 z=[]
 for r in rows:
  id=r['id'];base=int(r['baseline'])
  q={'id':id or None,'key':r['key'],'pos':r['pos'],'baseline':base,'bulk_W14':int(r['proposal']),'case_lower':base,'case_conditional':base}
  if id in CASE:
   k,p,old,lo,hi=CASE[id];assert (q['key'],q['pos'],base)==(k,p,old)
   q.update(case_lower=lo,case_conditional=hi)
  z.append(q)
 assert len(z)==661
 for mode in ('case_lower','case_conditional'):
  x=[dict(r,proposal=r[mode],delta=r[mode]-r['baseline']) for r in z]
  (a.out/f'{mode}_native.json').write_text(json.dumps({'rows':x})+'\n')
 exact=[r for r in z if r['id'] and n[r['id']]==1]
 assert len(exact)==653
 (a.out/'preview_board.json').write_text(json.dumps(exact)+'\n')
if __name__=='__main__':main()
