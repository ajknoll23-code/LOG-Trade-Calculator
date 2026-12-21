"""Compare prior starter form with executable point-in-time static FV ranks."""
from collections import Counter, defaultdict
from csv import DictReader
from datetime import datetime, timedelta, timezone
from itertools import combinations
import json
from pathlib import Path
import random,re,sys
from statistics import mean
from zoneinfo import ZoneInfo

UTC=timezone.utc
ET=ZoneInfo('America/New_York')
key=lambda s:re.sub(r'\s+',' ',re.sub("[.'’-]",'',s.lower()).strip()).removesuffix(' jr').removesuffix(' sr')
team=lambda t:{'LA':'LAR','WSH':'WAS','JAC':'JAX'}.get(t,t)
def load(source):
    games=defaultdict(dict)
    keys=set()
    for g in DictReader((source/'games.csv').open()):
        if g['season']!='2026' or g['game_type']!='REG':continue
        w=int(g['week']); game=g['game_id']
        assert game not in keys
        keys.add(game)
        when=datetime.fromisoformat(g['gameday']+'T'+g['gametime']).replace(tzinfo=ET).astimezone(UTC)
        for club,opp in ((g['away_team'],g['home_team']),(g['home_team'],g['away_team'])):
            c=team(club); assert c not in games[w]
            games[w][c]=(when,team(opp),g['gameday'])
    assert len(keys)==272
    settings=json.loads((source/'league.json').read_text())['scoring_settings']
    rows=defaultdict(dict)
    for w in range(1,16):
        for p in json.loads((source/'weekly'/f'{w}.json').read_text()):
            if p.get('season')!='2026' or p.get('week')!=w or p.get('category')!='stat' or p.get('season_type')!='regular':continue
            if p.get('player',{}).get('position')!='QB' and 'QB' not in (p.get('player',{}).get('fantasy_positions') or []):continue
            id,club=p.get('player_id'),team(p.get('team')); row=games[w].get(club)
            if not row or row[1]!=team(p.get('opponent')) or row[2]!=p.get('date') or not p.get('game_id'):continue
            if id in rows[w]:raise ValueError('duplicate precise QB stat row')
            raw=p['stats']
            share=(raw['off_snp']/raw['tm_off_snp'] if raw.get('tm_off_snp',0)>0 and raw.get('off_snp',0)>0 else None)
            played=share is not None or raw.get('pass_att',0)>0 or raw.get('rush_att',0)>0
            if played:rows[w][id]=(club,sum(raw.get(category,0)*weight for category,weight in settings.items()),share)
    return games,rows

def read_archives(repo):
    from datetime import datetime
    result=[]
    for f in (repo/'research/model-history/snapshots').glob('*.json'):
        doc=json.loads(f.read_text())
        stamp=datetime.fromisoformat(doc['captured_at_utc'].replace('Z','+00:00'))
        ids=defaultdict(set); names=defaultdict(set)
        for item in doc['sources']['identity_crosswalk']['rows']:
            if item.get('match_confidence')=='high' and item.get('sleeper_pos')=='QB' and item.get('fp_position')=='QB' and not item.get('had_name_collision') and not item.get('requires_manual_review'):
                id=item.get('sleeper_id'); n=key(item['name'])
                if id: ids[n].add(id);names[id].add(n)
        board={}
        for k,quote in doc['model']['calculator_values'].items():
            if quote['pos']!='QB' or len(ids[key(k)])!=1:continue
            id=next(iter(ids[key(k)]))
            if len(names[id])==1:board[id]=(k,quote['value'])
        result.append((stamp,f.name,board))
    return sorted(result, key=lambda x:x[0])

def ranks(group,attribute):
    return {r['id']:(sum(c[attribute]<r[attribute] for c in group)+.5*sum(c[attribute]==r[attribute] for c in group))/len(group) for r in group}

def compare(repo,source):
    games,stats=load(source);captures=read_archives(repo)
    scored={};held={}; all_rows={}
    for w in range(4,16):
        first=min(x[0] for x in games[w].values())
        prev=max(x[0] for x in games[w-1].values())+timedelta(hours=4)
        valid=[x for x in captures if prev<=x[0]<first]
        if not valid:continue
        stamp,file,board=valid[-1]
        accepted=[]
        for id,(label,fv) in board.items():
            prior=[(k,*stats[k][id]) for k in range(1,w) if id in stats[k]]
            last=prior[-1] if prior else None
            if not last or last[0]<w-2 or last[1] not in games[w]:continue
            recent=[x for x in prior if x[0]>=w-4 and x[1]==last[1] and x[3] is not None and x[3]>=.55]
            if len(recent)<2 or len([x for x in prior if x[3] is not None and x[3]>=.55])<3:continue
            if id not in stats[w]:continue
            outcome=stats[w][id]
            if outcome[0]!=last[1] or outcome[2] is None or outcome[2]<.55:continue
            accepted.append(dict(id=id,name=label,fv=fv,form=mean(x[2] for x in recent),year=mean(x[2] for x in prior if x[3] is not None and x[3]>=.55),actual=outcome[1]))
        if len(accepted)<10:continue
        all_rows[w]=accepted
        v,f,y=[ranks(accepted,k) for k in ('fv','form','year')]
        pred={'archived_fv':v,'recent_ppg':f,'year_ppg':y,
              'fixed_70_fv_30_form':{id:.7*v[id]+.3*f[id] for id in v},
              'fixed_70_fv_30_year':{id:.7*v[id]+.3*y[id] for id in v}}
        counts=Counter();n=0
        for x,z in combinations(accepted,2):
            if x['actual']==z['actual']:continue
            n+=1
            truth=x['actual']>z['actual']
            for m,q in pred.items():
                a,b=q[x['id']],q[z['id']]
                counts[m]+= .5 if a==b else (a>b)==truth
        record={'n':len(accepted),'n_pairs':n,'matches':dict(counts),'snapshot':file}
        scored[w]=record
        if w in (11,12,13,14):held[w]=record
    def summarize(rows):
        n=sum(d['n_pairs'] for d in rows.values())
        assert n
        return {m:round(100*sum(d['matches'][m] for d in rows.values())/n,3) for m in next(iter(rows.values()))['matches']}
    rand=random.Random(250)
    ci={}
    for comparator in ('archived_fv','recent_ppg','year_ppg'):
        d=[100*(x['matches']['fixed_70_fv_30_form']-x['matches'][comparator])/x['n_pairs'] for x in held.values()]
        reps=sorted(mean(rand.choices(d,k=len(d))) for _ in range(5000))
        ci[comparator]=[round(reps[125],3),round(reps[4874],3)]
    return {'full_diagnostic':scored,'heldout_weeks':list(held),'heldout_pooled_percent':summarize(held),
            'heldout_week_block_95_for_recent_blend_pp':ci}

if __name__=='__main__':
    print(json.dumps(compare(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))
