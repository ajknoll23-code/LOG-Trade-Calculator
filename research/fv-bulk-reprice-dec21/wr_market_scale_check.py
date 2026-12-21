"""Translate outside WR *ranks* onto existing LOG peer quotes, advisory only."""
from argparse import ArgumentParser
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.isotonic import IsotonicRegression

def read(path):return json.loads(path.read_text())

def fc_source(path):
    d=read(path)
    return pd.DataFrame((str(a['player']['sleeperId']),a['player']['position'],a['value'],a['positionRank'])
        for a in d if a['player'].get('sleeperId')).rename(columns={0:'id',1:'pos',2:'market',3:'published_WrRank'})

def sc_source(path):
    d=read(path)
    assert {k:d['format'][k] for k in ('teams','qb','scoring','tep')}=={'teams':12,'qb':'sf','scoring':'half','tep':0}
    t=pd.DataFrame(d['players']).rename(columns={'sleeper_id':'id','position':'pos','value':'market'})
    t['id']=t.id.astype(str)
    t['published_WrRank']=t.groupby('pos').market.rank(method='min',ascending=False)
    return t[['id','pos','market','published_WrRank']]

def compare(b,s):
    w=s[s.pos.eq('WR')].copy()
    assert (w.market>0).all() and not w.id.duplicated().any()
    d=b.merge(w,on=['id','pos'],validate='one_to_one')
    rows=[]
    probes=sorted(set(d.id))
    for pid in probes:
        cur=d.loc[d.id.eq(pid)].iloc[0]
        # The audited case never sets its own scale. Remove it from the
        # native price grid and from the monotone and neighboring fits.
        peer=d[d.id.ne(pid)].copy()
        native_rank=int(1+peer.fv.gt(cur.fv).sum())
        outside_rank=int(1+peer.market.gt(cur.market).sum())
        relative_rank=(peer.market.lt(cur.market).sum()+.5*peer.market.eq(cur.market).sum())/len(peer)
        q=float(np.quantile(peer.fv,relative_rank))
        model=IsotonicRegression(out_of_bounds='clip')
        iso=float(model.fit(peer.market,peer.fv).predict([cur.market])[0])
        local=peer.assign(d=(np.log(peer.market)-np.log(cur.market)).abs()).sort_values(['d','id'])
        neighbors={str(k):[float(x) for x in np.quantile(local.head(k).fv,[.25,.5,.75])] for k in (5,9,15)}
        rows.append({'id':pid,'key':cur.key,'quote':int(cur.fv),'vendor_wr_rank':int(cur.published_WrRank),
           'native_matched_rank':native_rank,'vendor_matched_rank':outside_rank,'matched':len(d),
           'rank_equivalent_log':round(q,2),'monotone_fit_on_old_LOG':round(iso,2),
           'nearby_log_prices_iqr':neighbors})
    return {'matches':len(d),'n_external_WR':len(w),'rank_correlation':float(spearmanr(d.market,d.fv).statistic),'cases':rows}

def ktc_history(path):
    import re
    s=path.read_text()
    m=re.search(r'<script type="application/json" id="pd-superflex">(.*?)</script>',s,re.S)
    z=json.loads(m[1])
    out={}
    for key in ('overallValue','positionalRankHistory','vftValueHistory','blendValueHistory'):
        obs=[o for o in z[key] if o['v']>0 and isinstance(o['d'],str)]
        extreme=max if 'Rank' in key else min
        out[key]={'earliest_date':obs[0]['d'],'latest':obs[-1],
                  'extreme':extreme(obs,key=lambda x:x['v']),'n_observations':len(obs)}
    return out

def main():
    p=ArgumentParser()
    for n in ('quotes','fc','sc','ktc_player'):p.add_argument(n,type=Path)
    a=p.parse_args()
    b=pd.DataFrame(read(a.quotes)['verified_player_quotes'])
    b=b[b.pos.eq('WR')]
    out={'schema':'advisory_only','matched_identity':'Sleeper ID + WR across providers',
     'caution':'Different scoring/bench/league trade populations. Ranks are directional evidence; mappings use old LOG quotes as the ruler, not an independently correct price.',
     'FantasyCalc':compare(b,fc_source(a.fc)),
     'StatChasers':compare(b,sc_source(a.sc)),
     'KTC_Pittman_superflex_history':ktc_history(a.ktc_player)}
    print(json.dumps(out,indent=2,allow_nan=False))
if __name__=='__main__':main()
