"""Time-ordered LOG role persistence diagnostic, never used for live prices."""
import argparse,csv,json,math,random
from collections import defaultdict,Counter
from pathlib import Path
from statistics import mean
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'overnight-lb-return'))
from relief_role_return import ALIASES,club,table

MAP={**dict.fromkeys(('QB',),'QB'),**dict.fromkeys(('RB','HB','FB','RB/W'),'RB'),**dict.fromkeys(('WR','WR/R'),'WR'),
 'TE':'TE',**dict.fromkeys(('DE','DT','NT','DL','DT/D','DE/L'),'DL'),
 **dict.fromkeys(('ILB','MLB','LB','WLB','SLB'),'LB'),**dict.fromkeys(('S','FS','SS','CB','DB'),'DB')}
PO=('QB','RB','WR','TE','DL','LB','DB'); OFF=set(PO[:4])

def load(p,y,horizon):
 schedule={}; teams=defaultdict(list)
 for r in table(p/'games.csv'):
  if (r['season'],r['game_type'])!=(str(y),'REG'):continue
  assert r['away_score'] and r['home_score']
  w=int(r['week']);a,b=club(r['away_team']),club(r['home_team'])
  k=r['game_id']; assert k not in schedule
  schedule[k]=(w,r['pfr'],{a,b})
  for t in (a,b):teams[t].append((w,k))
 expected={2018:256,2019:256,2020:256,2022:271}.get(y,272)
 assert len(schedule)==expected
 games=defaultdict(dict); ident=defaultdict(lambda:defaultdict(set))
 for r in table(p/f'snap-{y}.csv'):
  if (r['season'],r['game_type'])!=(str(y),'REG'):continue
  w=int(r['week']);tid=club(r['team']);opp=club(r['opponent']);k=r['game_id'];i=r['pfr_player_id']
  assert i and schedule[k]==(w,r['pfr_game_id'],{tid,opp})
  assert i not in games[tid,k]
  pos=MAP.get(r['position'])
  fields=(float(r['offense_pct']),float(r['defense_pct']))
  assert all(0.<=v<=1. for v in fields)
  games[tid,k][i]=(pos,*fields);ident[i][w].add(tid)
 assert len(games)==expected*2 and min(map(len,games.values()))>=30
 for t,sc in sorted(teams.items()):
  seq=sorted(sc);assert len({x[0] for x in seq})==len(seq)
  rings=[games[t,k] for w,k in seq]
  for j,(w,k) in enumerate(seq):
   if j<6 or j+horizon>len(seq):continue
   previous=rings[j-6:j]
   names={i for r in previous[-3:] for i in r}
   for i in sorted(names):
    prev=[r.get(i,(None,0.,0.)) for r in previous]
    labels=[r[0] for r in prev if r[0]]
    if len(labels)<2 or len(set(labels))!=1:continue
    pos=labels[-1];unit=1 if pos in OFF else 2
    recent=[r[unit] for r in prev]
    if max(recent[-3:])<=0:continue
    # If the player joined a different team during the history, do not turn
    # another club's appearance into a zero. A subsequent change counts as
    # no contribution *to the existing club*, not an injury.
    dates=seq[j-6:j]
    if any(ident[i].get(w0,{t})!={t} for w0,_ in dates):continue
    later=list(range(j,j+horizon))
    if any(len(ident[i].get(seq[k0][0],{t}))>1 for k0 in later):continue
    s3=recent[-3:];s0=recent[:3]
    hit=lambda q:q>=.70
    y1=int(sum(hit(rings[k0].get(i,(None,0.,0.))[unit]) for k0 in later)>horizon/2)
    stats=(int(hit(s3[-1])),sum(map(hit,s3)),sum(map(hit,recent)),int(min(s3)==0),int(max(s3)-min(s3)>=.30))
    yield (y,w,t,i,pos,y1,stats,mean(s3),mean(s0))

def stats_joined(rows):
 groups=defaultdict(lambda:[0,0])
 for row in rows:
  _,_,_,_,p,y,s,*_=row
  k=(p,s[0],s[1])
  for d in ((p,),k,(k,s[2],s[3],s[4])):
   groups[d][0]+=y;groups[d][1]+=1
 return groups

def estimators(groups, row):
 _,_,_,_,p,y,s,*_=row
 k=(p,s[0],s[1])
 yes,n=groups.get((p,),(0,0))
 prof=(yes+1)/(n+2)
 yes,n=groups.get(k,(0,0))
 baseline=(yes+32.*prof)/(n+32.)
 yes,n=groups.get((k,s[2],s[3],s[4]),(0,0))
 challenger=(yes+64.*baseline)/(n+64.)
 return ((s[1]+1)/5.,baseline,challenger)

def result(g,rows):
 if not rows:return {}
 z=[(x,estimators(g,x)) for x in rows]
 keys=('last3_smoothed','same_position_recent_count','context_pattern_shrunk')
 squared=[[float((p-y[5])**2) for p in t] for y,t in z]
 o={'n':len(rows),'actual_high_share_rate':round(mean(x[0][5] for x in z),4),
    'brier':dict(zip(keys,[round(mean(v),6) for v in zip(*squared)]))}
 o['candidate_minus_simple_brier']=round(mean(v[2]-v[1] for v in squared),6)
 clusters=defaultdict(list)
 for (row,_),b in zip(z,squared):clusters[row[0],row[2]].append(b[2]-b[1])
 cluster=[(math.fsum(v),len(v)) for v in clusters.values()]
 if len(cluster)>=10:
  q=random.Random(8751)
  draws=[]
  for _ in range(2500):
   sample=q.choices(cluster,k=len(cluster))
   draws.append(math.fsum(x for x,n in sample)/sum(n for x,n in sample))
  sim=sorted(draws)
  o['clustered_95pct_brier_difference']=[round(sim[62],6),round(sim[2437],6)]
 o['calibration']={}
 for k,c in zip(keys,range(len(keys))):
  rows_by_band=defaultdict(list)
  for r,v in z:rows_by_band[min(4,int(v[c]*5))].append((v[c],r[5]))
  o['calibration'][k]={f'{i*20}-{(i+1)*20}pct':{'n':len(k0),'prediction':round(mean(v[0] for v in k0),4),'actual':round(mean(v[1] for v in k0),4)} for i,k0 in sorted(rows_by_band.items())}
 return o

def main():
 c=argparse.ArgumentParser();c.add_argument('dir',type=Path);c.add_argument('out',type=Path);c.add_argument('--horizon',type=int,choices=(1,3),default=1);a=c.parse_args()
 groups={y:list(load(a.dir,y,a.horizon)) for y in range(2018,2026)}
 # Calibration vintage fixed through 2022; no fitting to 2023 or either final holdout.
 learned=stats_joined(row for y,t in groups.items() if y<=2022 for row in t)
 out={'scope':'public PFR same-existing-club majority of upcoming scheduled team games; 70% participation is not player value',
      'horizon_team_games':a.horizon,
      'cut':'2018-22 fit, 2023 diagnostic and separate 2024/25 holds, no retuning on the holds',
      'sizes':{y:len(t) for y,t in groups.items()},'holdouts':{}}
 for y in (2023,2024,2025):
  t=groups[y]
  out['holdouts'][y]={'all':result(learned,t),'by_position':{p:result(learned,[x for x in t if x[4]==p]) for p in PO}}
 a.out.write_text(json.dumps(out,indent=2)+'\n')
 for y,a in out['holdouts'].items():
  print(y,{k:(v['n'],v['brier'],v['candidate_minus_simple_brier']) for k,v in {'all':a['all'],**a['by_position']}.items()})
if __name__=='__main__':main()
