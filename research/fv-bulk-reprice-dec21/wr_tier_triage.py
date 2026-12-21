"""Conservative peer-band disagreement review; does not make new quotes."""
from argparse import ArgumentParser
from pathlib import Path
import json
import numpy as np
import pandas as pd

CASE=('6794','7569')
CONTROLS=('weekly','raw_career','cap25_career','commonW13_neutral_career','trim_own_high_career','w12_career')

def evaluate(pos):
    d=pos.copy()
    assert len(d)>=12 and not d.id.duplicated().any()
    assert d[['baseline',*CONTROLS]].notna().all().all()
    d['fv_rank']=d.baseline.rank(method='min',ascending=False).astype(int)
    for k in CONTROLS:
        d[k+'_rank']=d[k].rank(method='min',ascending=False).astype(int)
    v=d[[k+'_rank' for k in CONTROLS]]
    d['leading_rank']=v.min(axis=1)
    d['trailing_rank']=v.max(axis=1)
    n=len(d)
    scale=np.sort(d.baseline.to_numpy())[::-1]
    d['peer_quote_at_leading_rank']=scale[d.leading_rank.to_numpy()-1]
    d['peer_quote_at_trailing_rank']=scale[d.trailing_rank.to_numpy()-1]
    floor=max(4,int(np.ceil(.10*n)))
    d['clear_gap']=np.select([d.fv_rank-d.trailing_rank>=floor,d.leading_rank-d.fv_rank>=floor],['higher','lower'],default='mixed')
    # This is descriptive robustness, not a confidence interval or fair amount.
    d['entire_peer_band_on_same_side_of_current']=np.select([
      d.baseline.lt(d.peer_quote_at_trailing_rank),d.baseline.gt(d.peer_quote_at_leading_rank)],['higher','lower'],default='inside')
    return d

def main():
    p=ArgumentParser();p.add_argument('career',type=Path);p.add_argument('pricing',type=Path);p.add_argument('market_notes',type=Path);a=p.parse_args()
    q=pd.read_csv(a.pricing/'current-wr-shadows.csv',dtype={'id':str})
    c=pd.read_csv(a.career/'current-wr-career.csv')
    s=pd.read_csv(a.career/'case-stress-all.csv')
    p1=pd.read_csv(a.career/'capped-current.csv')
    for f in (c,s):f['career']=f.career_staged_1+.65*f.career_staged_2
    joins=[
      ('raw_career',c[c.week.eq(14)].set_index('id').career),
      ('cap25_career',p1.set_index('id').capped_career),
      ('commonW13_neutral_career',s[s.stress.eq('replace_week13_with_prebreak_mean')].set_index('id').career),
      ('trim_own_high_career',s[s.stress.eq('remove_best_after_w10_points')].set_index('id').career),
      ('w12_career',c[c.week.eq(12)].set_index('id').career),
    ]
    for n,x in joins:
        assert not x.index.duplicated().any()
        q[n]=q.gsis_id.map(x)
    # Identical candidate cohort on all clocks; exclude missing, never evict based on outcomes.
    match=q.dropna(subset=[*CONTROLS])
    a0=evaluate(match)
    current_context=json.loads(a.market_notes.read_text())
    def external(r):
        item=current_context.get(r.id)
        return item['direction'] if item and item['key']==r.key and item['pos']=='WR' and int(item['quote'])==r.baseline else 'not_verified'
    a0['external_direction']=[external(r) for r in a0.itertuples()]
    a0['both_agree']=a0.clear_gap.eq(a0.external_direction)&a0.clear_gap.ne('mixed')
    cols=['id','key','baseline','fv_rank','leading_rank','trailing_rank','peer_quote_at_leading_rank','peer_quote_at_trailing_rank',
          'clear_gap','external_direction','both_agree']
    a0[cols].sort_values(['both_agree','fv_rank'],ascending=[False,True]).to_csv(a.pricing/'tier-triage.csv',index=False)
    out={'candidate_eligible':len(q),'common_clocks_eligible':len(match),'clears_gap':int(a0.clear_gap.ne('mixed').sum()),
         'clears_gap_and_external_check':int(a0.both_agree.sum()),'case_rows':json.loads(a0[a0.id.isin(CASE)][cols].to_json(orient='records')),
         'agree_rows':json.loads(a0[a0.both_agree][cols].to_json(orient='records')),
         'scope':'Peer quotes at ranking endpoints are illustrative, not implied fair prices or confidence bounds.'}
    print(json.dumps(out,indent=2))
if __name__=='__main__':main()
