from pathlib import Path
import datetime as dt,hashlib,urllib.parse,urllib.request,concurrent.futures,json,sys
base=Path(sys.argv[1])
old=json.loads((base/'research/package-adjustment-production-candidate-v1/prospective/exact_live_oos_validation.json').read_text())
since=old['release']['oos_cutoff_epoch_ms']
cases=[r for r in old['all_trade_classifications'] if r['created_epoch_ms']>=since]
def utc(ms):return dt.datetime.fromtimestamp(ms/1000,dt.timezone.utc)
def stamp(t):return t.isoformat(timespec='seconds').replace('+00:00','Z')
def pull(tx):
    at=utc(tx['created_epoch_ms'])
    q=urllib.parse.urlencode(dict(event='dynamic',branch='main', created=f'{stamp(at-dt.timedelta(days=2))}..{stamp(at+dt.timedelta(minutes=3))}',per_page=100))
    u='https://api.github.com/repos/ajknoll23-code/LOG-Trade-Calculator/actions/runs?'+q
    req=urllib.request.Request(u,headers={'Accept':'application/vnd.github+json','User-Agent':'LOG-price-evidence-research'})
    b=urllib.request.urlopen(req,timeout=20).read()
    d=json.loads(b)
    runs=[r for r in d['workflow_runs'] if r['event']=='dynamic' and r['head_branch']=='main']
    cut=lambda r: dt.datetime.fromisoformat(r['updated_at'].replace('Z','+00:00'))
    prior=[r for r in runs if r['conclusion']=='success' and cut(r)<at]
    match=max(prior,key=cut) if prior else None
    plausible=0
    if match:
       plausible=sum(dt.datetime.fromisoformat(r['created_at'].replace('Z','+00:00'))<at<=cut(r) for r in runs)
    return {'id':tx['transaction_id'],'created':stamp(at),'serverResponseSHA256':hashlib.sha256(b).hexdigest(),'workflow_metadata':u,'runs_in_response':len(runs),
       'runs_not_done_at_trade':plausible,'selected':{k:match[k] for k in ['id','head_sha','created_at','updated_at','conclusion','html_url']}if match else None,
       'elapsed_hr':round((at-cut(match)).total_seconds()/3600,3) if match else None}
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as p:
    r=list(p.map(pull,cases))
print(json.dumps({'status':'Retrospective public Pages deployment metadata audit. Never prospective evidence. Focused two-day window.',
 'cases':r},indent=2))
