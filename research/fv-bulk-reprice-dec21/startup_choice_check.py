"""One dated LOG startup; price-free revealed-preference sensitivity."""
from argparse import ArgumentParser
from datetime import datetime,timezone
from collections import Counter
from pathlib import Path
import json
import numpy as np,pandas as pd
from scipy.stats import spearmanr
from evaluate import identity,sha,POS

def rank_stats(g):
    out={}
    order=g.pick_no.to_numpy()
    n=len(g)
    first=np.triu_indices(n,1)
    if n<3:return None
    for key in ('prior_only','scoring_only','two_stage','marginal'):
        score=g[key].to_numpy()
        pick=np.sign(order[first[1]]-order[first[0]])
        z=np.sign(score[first[0]]-score[first[1]])
        pair=float(np.mean(np.where(z==pick,1.,np.where(z==0,.5,0.))))
        r=spearmanr(-order,score).statistic
        take=min(n,24)
        overlap=len(set(g.nsmallest(take,'pick_no').id)&set(g.nlargest(take,key).id))
        out[key]={'order_correlation':float(r),'pair_agrees':pair,'top_24_overlap':overlap}
    return {'matched':n,'positions':dict(Counter(g.pos)), 'stats':out}

def main():
    p=ArgumentParser()
    for k in ('root','study','draft_metadata','draft_picks'):p.add_argument(k,type=Path)
    a=p.parse_args()
    meta=json.loads(a.draft_metadata.read_text())
    assert len(meta)==1
    meta=meta[0]
    assert meta['status']=='complete' and str(meta['season'])=='2024' and meta['settings']['rounds']==33 and meta['settings']['teams']==12
    date=datetime.fromtimestamp(meta['start_time']/1000,tz=timezone.utc);assert date.year==2024
    x=json.loads(a.draft_picks.read_text())
    assert len(x)==396 and sorted(p['pick_no'] for p in x)==list(range(1,397))
    assert len({str(y['player_id']) for y in x})==len(x)
    # Do not load or publish managers, roster owners or account labels.
    picks=pd.DataFrame([{'id':str(p['player_id']),'pick_no':int(p['pick_no']),'round':int(p['round']),'slot':p['metadata']['position']} for p in x])
    assert all(picks['round'] == (picks.pick_no-1)//12+1)
    id_table=identity(a.root).rename(columns={'sleeper_id':'id'})
    original=pd.read_csv(a.study/'historical-forecasts.csv',dtype={'id':str})
    original=original[original.year.eq(2023)&original.week.eq(14)].copy()
    original['prior_only']=original.fixed_1+.65*original.fixed_2
    original['scoring_only']=original.weekly_1+.65*original.weekly_2
    original['two_stage']=original.two_stage_1+.65*original.two_stage_2
    m=pd.read_csv(a.study/'starter-marginal-historical.csv',dtype={'id':str})
    m=m[m.year.eq(2023)&m.week.eq(14)&m.lineup_rules.eq('rules2024')][['id','pos','marginal']]
    f=original[['id','pos','prior_only','scoring_only','two_stage']].merge(m,on=['id','pos'],validate='one_to_one')
    pickf=picks.merge(id_table[['id','gsis_id']],on='id',validate='one_to_one')
    joint=pickf.merge(f.rename(columns={'id':'gsis_id'}),on='gsis_id',validate='one_to_one')
    # Require the same explicitly used fantasy draft position. Don't retroactively
    # assign an alternate roster position from a current snapshot.
    filter_=joint.pos.eq(joint.slot)
    match=joint[filter_].copy()
    args={'draft_all_matched_positions':match,'draft_offense_only':match[match.pos.isin(('QB','RB','WR','TE'))],
          'draft_defense_only':match[match.pos.isin(('LB','DL','DB'))],
          'matched_in_top_96_picks':match[match.pick_no.le(96)],
          **{p:g for p,g in match.groupby('pos')}}
    out={'published_draft_start':date.isoformat(),'season_of_pre_draft_forecasts':2023,'week_of_pre_draft_forecasts':14,
         'official_picks':len(picks),'exact_ids_all_positions':len(pickf),'same_position_modeled_draftees':len(match),
         'draft_positions_count':dict(Counter(picks.slot)),'matched_top24_slot_composition':dict(Counter(match.nsmallest(24,'pick_no').pos)),
         'draft_inputs':{'metadata_sha256':sha(a.draft_metadata),'picks_sha256':sha(a.draft_picks)},
         'evidence_boundary':'One startup under prior settings, only already-modeled matched draftees; selection is not a trade and supplies no dynasty price exchange rate.',
         'metrics':{k:rank_stats(g) for k,g in args.items()}}
    (a.study/'startup-choice-summary.json').write_text(json.dumps(out,indent=2)+'\n')
    print(out['same_position_modeled_draftees'],out['matched_top24_slot_composition'])
    for scope in list(args)[:4]: print(scope,out['metrics'][scope])
if __name__=='__main__':main()
