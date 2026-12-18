"""Walk-forward scoring error from separating playing time and per-snap efficiency."""
import json
from statistics import mean
import exposure_forecast as e


def main():
    snaps,_,names,kick=e.read_data()
    points,snaps=e.source_inputs(set(names.values()),snaps)
    rows=[]
    for week,pat in e.PATS.items():
        [f]=e.PUB.glob(pat+'*')
        capture=e.c.read(f)
        if capture['captured_at_utc'][:10]>=min(kick[week]):
            raise ValueError("Capture is not strictly earlier than the holdout week.")
        players,_=e.c.unique([dict(id=names[k],key=k,position=row['pos'])
                              for k,row in capture['model']['calculator_values'].items() if k in names])
        for pred in e.forecast(week,players,snaps,points):
            key,pos=pred['id'],pred['position']
            actual=e.observed(week,key,pos,snaps,points)
            if not actual:
                continue
            hist=[y for w in range(1,week) if (y:=e.observed(w,key,pos,snaps,points))]
            average_snaps=mean(h[1] for h in hist)
            rows.append((pos,actual[1],actual[2],average_snaps,pred['season']/average_snaps,
                         pred['proj_snaps'],pred['proj_rate']))
    payload={"decision":"shadow_only_no_fv_change","position_metrics":{}}
    for pos in ('ALL','QB','RB','WR','TE','DL','LB','DB'):
        pool=[r[1:] for r in rows if pos in ('ALL',r[0])]
        if not pool:
            continue
        mae=lambda f: mean(f(*row) for row in pool)
        payload["position_metrics"][pos]=dict(n=len(pool),snap_mae=[
            mae(lambda n,y,s,r,x,z:abs(n-s)),mae(lambda n,y,s,r,x,z:abs(n-x))],
            efficiency_error_at_observed_snaps=[
            mae(lambda n,y,s,r,x,z:abs(y-n*r)),mae(lambda n,y,s,r,x,z:abs(y-n*z))],
            points_mae=[mae(lambda n,y,s,r,x,z:abs(y-s*r)),mae(lambda n,y,s,r,x,z:abs(y-x*r)),
                        mae(lambda n,y,s,r,x,z:abs(y-s*z)),mae(lambda n,y,s,r,x,z:abs(y-x*z))])
    print(json.dumps(payload,indent=2))


if __name__=="__main__":
    main()
