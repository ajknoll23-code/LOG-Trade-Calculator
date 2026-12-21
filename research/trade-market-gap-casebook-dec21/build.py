"""Offline cross-check of the dated market advisory with canonical game and status receipts."""
from pathlib import Path
from datetime import datetime, timezone
import json
import re
import sys

POSITIONS=('QB','RB','WR','TE')
FIELDS=('off_snp','def_snp','st_snp')
TOUCHES=('pass_att','pass_sack','rush_att','rec_tgt','rec')
TEAM=lambda x:{'LAR':'LA','WSH':'WAS','JAC':'JAX'}.get(x,x)

def files(repo,stats):
    capture=json.loads((repo/'data/trade_last_snaps_2026.json').read_text())
    f=json.loads((repo/'data/players_cache.json').read_text())
    flags=re.findall(r'^\s*\["(\d+)", \["([^"]+)","([A-Z]+)",(\d+),"(higher|lower)"\]\],',
                    (repo/'assets/log_trade_market_context.js').read_text(), re.M)
    assert flags and len({v[0] for v in flags})==len(flags)
    weeks={}
    for w in range(1,16):
        a=json.loads((stats/f'{w}.json').read_text())
        keys=set(); weeks[w]=b={}
        for row in a:
            id=row.get('player_id');g=row.get('game_id');t=TEAM(row.get('team'));o=TEAM(row.get('opponent'))
            if not(id and isinstance(id,str) and g and t and o and t!=o and row.get('season')=='2026' and
                   row.get('week')==w and row.get('category')=='stat' and row.get('season_type')=='regular'):continue
            assert (id,g) not in keys
            keys.add((id,g)); b.setdefault(id,[]).append(row)
    out=[]
    for id,n,pos,fv,direction in flags:
        assert pos in POSITIONS
        cp=f['players'].get(id)
        name=cp.get('full_name') if cp and cp.get('full_name') else n.title()
        q=capture['rows'].get(id)
        known_snap=None; last_touch=None
        if q:
            w,t,*counts=q
            same=[row for row in weeks[w].get(id,[]) if TEAM(row['team'])==TEAM(t)]
            state='not in matching stat feed'
            if len(same)==1:
                metrics=same[0]['stats']
                if all(metrics.get(k,0)==v for k,v in zip(FIELDS,counts)):state='snap counts match'
                elif not any(k in metrics for k in FIELDS) and (metrics.get('gp',0)>0 or any(metrics.get(k,0)>0 for k in TOUCHES)):state='game confirmed; snaps only from PFR'
                else:state='snap sources disagree'
            known_snap={'week':w,'team':t,'total':sum(counts),'offense':counts[0],'defense':counts[1],'special':counts[2],'cross_check':state}
        for w in reversed(sorted(weeks)):
            event=[r for r in weeks[w].get(id,[]) if any(r['stats'].get(k,0)>0 for k in TOUCHES)]
            if len(event)==1:
                s0=event[0]; last_touch={'week':w,'team':s0['team'],'date':s0['date']}; break
        if cp and cp.get('player_id')!=id:raise ValueError(id)
        out.append({'id':id,'name':name,'pos':pos,'log_fv':int(fv),'direction':direction,'current_team':cp.get('team'),
                   'roster_status':cp.get('status'),'injury_tag':cp.get('injury_status'),'depth_hint':cp.get('depth_chart_order'),
                   'rookie':cp.get('years_exp')==0,'last_snaps':known_snap,'last_box_action':last_touch})
    return {'cache_as_of':datetime.fromtimestamp(f['_fetched_at'],timezone.utc).isoformat(),
            'snaps_full_week':capture['full_week'],'snaps_latest_games':capture['latest_games'],
            'snaps_expected_latest_games':capture['expected_latest_games'],'snaps_latest_week':capture['latest_week'],
            'rows':sorted(out,key=lambda x:(POSITIONS.index(x['pos']),x['name']))}

if __name__=='__main__':print(json.dumps(files(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))
