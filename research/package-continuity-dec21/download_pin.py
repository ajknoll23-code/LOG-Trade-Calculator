import urllib.request,concurrent.futures,json,sys,pathlib
src=json.load(open('DEPLOYMENT_STAMPS.json'))
want={r['selected']['head_sha']for r in src['cases'] if r['selected']}
files=['index.html','data/league_rosters.json','data/my_roster.json','scripts/artifacts/generated/value_uncertainty.json']
def work(x):
    sha,f=x
    p=pathlib.Path(sha)/f
    if p.exists(): return
    p.parent.mkdir(parents=True,exist_ok=True)
    try:
       u=f'https://raw.githubusercontent.com/ajknoll23-code/LOG-Trade-Calculator/{sha}/{f}'
       b=urllib.request.urlopen(u,timeout=20).read()
       p.write_bytes(b)
    except Exception as e:
       print(sha[:8],f,type(e).__name__,str(e),file=sys.stderr)
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as x:
    list(x.map(work,[(h,f) for h in sorted(want) for f in files]))
