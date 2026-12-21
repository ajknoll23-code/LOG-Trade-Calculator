"""Cross-sectional exact-ID market agreement; not out-of-sample validation or price copy."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import json
import numpy as np,pandas as pd
from evaluate import sha

OFF={'QB','RB','WR','TE'}
SC_FORMAT={'teams':12,'qb':'sf','scoring':'half','tep':0,'bench':20}

def stable(x):
    x=pd.DataFrame(x,columns=['id','pos','value'])
    x['id']=x.id.astype('string')
    x=x[x.id.str.fullmatch('[0-9]+',na=False)&~x.id.duplicated(False)&x.pos.isin(OFF)&x.value.notna()&x.value.gt(0)]
    return x.set_index('id')

def compare(board,fc,stat,mode):
    out=[]; n=Counter()
    off=board[board.pos.isin(OFF)&board.id.notna()&~board.duplicate_id]
    all_=off.set_index('id').join(fc.rename(columns={'pos':'fc_pos','value':'fc'})).join(stat.rename(columns={'pos':'sc_pos','value':'sc'}))
    support=(all_.pos==all_.fc_pos)&(all_.pos==all_.sc_pos)
    p=all_[support]
    n['all_offense_matched_to_both']=len(p)
    n['all_offense_fv_quotes']=len(off)
    for pos,g in board.groupby('pos'):
        moves=g[g[mode].ne(g.fv)]
        for a in moves[moves[mode].gt(moves.fv)].itertuples():
            j=moves[moves.fv.eq(getattr(a,mode))&moves[mode].eq(a.fv)]
            assert len(j)==1
            b=next(j.itertuples())
            if pos not in OFF:
                n['idp_pairs_out_of_scope']+=1;continue
            n['offense_swap_pairs']+=1
            if a.id not in p.index or b.id not in p.index:
                n['offense_pairs_not_comparable_to_both']+=1
                out.append({'policy':mode,'position':pos,'candidate_up':a.key,'candidate_down':b.key,'market_agreement':'not comparable'})
                continue
            x,y=p.loc[a.id],p.loc[b.id]
            cf,cs=int(np.sign(x.fc-y.fc)),int(np.sign(x.sc-y.sc))
            case='both_favor_swap' if (cf,cs)==(1,1) else 'both_favor_current' if (cf,cs)==(-1,-1) else 'either_tie' if not cf or not cs else 'split'
            n[case]+=1
            out.append({'policy':mode,'position':pos,'candidate_up':a.key,'candidate_down':b.key,'market_agreement':case.replace('_',' ')})
    result={'coverage':dict(n),'vendor_rank_spearman':float(p.fc.corr(p.sc,method='spearman'))}
    return result,out

def main():
    arg=ArgumentParser()
    for k in ('board','fantasycalc','statchasers','output'):arg.add_argument(k,type=Path)
    a=arg.parse_args()
    board=pd.read_csv(a.board,dtype={'id':str})
    f=json.loads(a.fantasycalc.read_text());s=json.loads(a.statchasers.read_text())
    assert s['format']==SC_FORMAT
    fc=stable([(z['player'].get('sleeperId'),z['player'].get('position'),z['value']) for z in f])
    sc=stable([(z.get('sleeper_id'),z['position'],z['value']) for z in s['players']])
    names=['adjacent_swap','swap_guarded_current','swap_guarded_strict_current']
    out=[]; modes={}
    for m in names:
        modes[m],q=compare(board,fc,sc,m);out.extend(q)
    meta={'status':'research_only','scope':'Offense-only market agreement on exact same-position price swaps; no third party values republished.',
          'statchasers_edition':s['updated_at'],'statchasers_format':s['format'],
          'sha256':{'fantasycalc':sha(a.fantasycalc),'statchasers':sha(a.statchasers)},'checks':modes}
    (a.output/'market-pair-summary.json').write_text(json.dumps(meta,indent=2)+'\n')
    pd.DataFrame(out).to_csv(a.output/'market-pair-categories.csv',index=False)
    print(json.dumps(meta,indent=2))
if __name__=='__main__':main()
