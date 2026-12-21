"""Export a review workbook. The scenario is hypothetical, never a live price feed."""
from argparse import ArgumentParser
from pathlib import Path
import json,math
import pandas as pd
from openpyxl import Workbook,load_workbook
from openpyxl.styles import Alignment,Font,PatternFill
from openpyxl.formatting.rule import CellIsRule
from openpyxl.utils import get_column_letter

NAVY='152946';BLUE='234E69';PALE='ECF4F8';WHITE='FFFFFF';TEAL='D2F0E8';RED='FCE5E5';TXT='172A3C';GRAY='63788B'
POLICY='swap_guarded_strict_current'

def readable(s):
    return str(s).title().replace('Jr.','Jr.').replace('Ii','II').replace('Iii','III')

def clean(a):
    if isinstance(a,(list,dict)):return str(a)
    if pd.isna(a):return None
    if hasattr(a,'item'):return a.item()
    return a

def sheet(w,name,desc,heads,rows,widths):
    ws=w.create_sheet(name)
    n=len(heads)
    for i,copy in ((1,name.upper()),(2,desc)):
        ws.merge_cells(start_row=i,end_row=i,start_column=1,end_column=n)
        c=ws.cell(i,1,copy)
        c.font=Font(name='Aptos',size=18 if i==1 else 11,bold=i==1,color=WHITE if i==1 else TXT)
        c.fill=PatternFill('solid',fgColor=NAVY if i==1 else PALE)
        c.alignment=Alignment(vertical='center',wrap_text=True,indent=1)
    ws.row_dimensions[1].height=31
    ws.row_dimensions[2].height=30
    for j,h in enumerate(heads,1):
        c=ws.cell(4,j,h);c.font=Font(name='Aptos',size=11,bold=True,color=WHITE);c.fill=PatternFill('solid',fgColor=BLUE);c.alignment=Alignment(wrap_text=True,vertical='center')
    ws.row_dimensions[4].height=28
    for i,row in enumerate(rows,5):
        for j,v in enumerate(row,1):
            c=ws.cell(i,j,clean(v))
            c.font=Font(name='Aptos',size=11,color=TXT)
            c.alignment=Alignment(vertical='center',wrap_text=True)
            if i%2:c.fill=PatternFill('solid',fgColor=PALE)
    for j,a in enumerate(widths,1):ws.column_dimensions[get_column_letter(j)].width=a
    ws.freeze_panes='C5' if name in ('Conservative swaps','All 661 quotes') else 'A5'
    ws.auto_filter.ref=f'A4:{get_column_letter(n)}{ws.max_row}'
    ws.sheet_view.showGridLines=False
    ws.sheet_properties.pageSetUpPr.fitToPage=True
    return ws

def read(p):return json.loads(p.read_text())

def main():
    a=ArgumentParser()
    a.add_argument('results',type=Path);a.add_argument('output',type=Path)
    x=a.parse_args()
    d=x.results
    frames=pd.read_csv(d/'availability-sensitivity.csv',dtype={'id':str})
    archive=pd.read_csv(d/'position-time-metrics.csv')
    stable=pd.read_csv(d/'bootstrap-swap-stability.csv',dtype={'up_id':str,'down_id':str})
    market=pd.read_csv(d/'market-pair-categories.csv')
    follow=pd.read_csv(d/'persistent-live-pairs.csv',dtype={'promoted_sleeper_id':str})
    evidence=read(d/'financial-evidence.json')
    pkg=read(d/'package-decomposition.json')['results']
    guard=read(d/'availability-summary.json')
    sub=read(d/'market-pair-summary.json')['checks'][POLICY]['coverage']
    vote=read(d/'league-preference-summary.json')
    startup=read(d/'startup-choice-summary.json')
    starter=read(d/'starter-marginal-summary.json')
    market_status={(k.policy,k.candidate_up,k.candidate_down):k.market_agreement for k in market.itertuples()}
    scout=pd.read_csv(d/'case-context.csv') if (d/'case-context.csv').exists() else pd.DataFrame()
    years=pd.DataFrame(starter['cross_position']).query("lineup_rules=='rules2026'")
    chosen=frames[frames[POLICY].ne(frames.baseline)]
    r=pkg[POLICY]
    w=Workbook()
    w.remove(w.active)
    front=[
        ('Decision','Pilot only. No values, picks or package rules changed live. The workbook is NOT a trade quote.'),
        ('Conservative preview',f'{len(chosen)} players in {len(chosen)//2} exact swaps. Similar-priced players at the same position trade prices only when three forecasts favor the cheaper player.'),
        ('What stays fixed','Entire price distribution at every position; all owner pins, kickers and draft picks; unclear identities and dated unavailable, suspended or questionable players.'),
        ('2026 football check','The original, less-restricted rule corrected 184 of 262 changed pair comparisons over four non-overlapping 3-week windows. This measures short-term scoring order, not dynasty exchange values.'),
        ('Outside agreement',f'For the stricter preview, both offense-only sources favor {sub.get("both_favor_swap",0)} of {sum(sub.get(k,0) for k in ("both_favor_swap","both_favor_current","split","either_tie"))} fully matched pairs. The two sources correlate strongly and are not independent confirmation.'),
        ('Real LOG check','Of 27 logged trades, 10 had all initial pre-trade prices. Six had reconciled player forecasts. The unguarded swaps narrowed the raw price gap in 3, widened it in 1, with 2 ties. Those deals all included picks.'),
        ('Package risk',f'The conservative preview changed {r["production_changed"]:,} of 36,000 simulated player-only verdict labels. The published package eligibility switched in {r["package_eligibility_switches"]:,}. Not actual trade frequencies.'),
        ('What I would ship','Keep the exact changes in a shadow board. Do not promote a new exchange price until it is backed by truly pre-trade evidence and the package swing is handled.'),
        ('Sources','Official Sleeper scoring and draft receipts; PFR/nflverse game and participation data. Outside market comparison: FantasyCalc and StatChasers (links below). No outside vendor values are recirculated here.'),
        ('FantasyCalc','https://fantasycalc.com/about'),
        ('StatChasers','https://statchasers.com/dynasty-command/help/dynasty-values-api'),
        ('nflverse','https://github.com/nflverse/nflverse-data'),
        ('Sleeper','https://docs.sleeper.com/')
    ]
    s=sheet(w,'Start here','LOG Fair Value study | December 20, 2026 (Arizona) | W14 football inputs | Revision 2',('Read this first','Result'),front,(26,95))
    s.auto_filter.ref=None
    for i in range(5,14):s.row_dimensions[i].height=42
    for i in range(14,18):
        c=s.cell(i,2)
        if isinstance(c.value,str) and c.value.startswith('https://'):c.hyperlink=c.value;c.style='Hyperlink'
    table=[]
    for p,g in chosen.groupby('pos'):
        for u in g[g[POLICY].gt(g.baseline)].itertuples():
            r=g[g.baseline.eq(getattr(u,POLICY))&g[POLICY].eq(u.baseline)]
            assert len(r)==1
            v=next(r.itertuples())
            z=stable[stable.policy.eq(POLICY)&stable.up_id.eq(u.id)]
            f=follow[follow.policy.eq(POLICY)&follow.promoted_sleeper_id.eq(u.id)]
            assert len(z)==1 and len(f)==1
            table.append([p,readable(u.key),int(u.baseline),int(getattr(u,POLICY)),int(getattr(u,POLICY)-u.baseline),
                readable(v.key),int(v.baseline),int(getattr(v,POLICY)),round(float(u.stage-v.stage),1),
                round(float(z.iloc[0].fraction_direction_agrees),3),
                str(f.iloc[0].confirmation).replace('_',' '),
                market_status.get((POLICY,u.key,v.key),'IDP: not comparable')])
    table.sort(key=lambda t:(-abs(t[4]),t[0],t[1]))
    s=sheet(w,'Conservative swaps','Hypothetical same-position exchanges. Only live FV is a published quote.',
        ('POS','Player up','Live FV','Preview FV','Delta','Player down','Live FV','Preview FV','Proj. point gap','Train-cycle agreement',
         'Prior week direction','Outside market direction'),table,(9,24,12,13,11,24,12,13,15,18,26,25))
    for i in range(5,s.max_row+1):s.cell(i,10).number_format='0%'
    s.conditional_formatting.add(f'E5:E{s.max_row}',CellIsRule(operator='greaterThan',formula=['0'],fill=PatternFill('solid',fgColor=TEAL)))
    quotes=[]
    for z in frames.sort_values(['pos','baseline','key'],ascending=[True,False,True]).itertuples():
        reason='Unchanged'
        if bool(z.availability_veto):reason='Dated availability protection'
        elif z.cache_status=='Questionable':reason='Questionable protected in this variant'
        elif bool(z.protected):reason='Protected or insufficient verified evidence'
        if getattr(z,POLICY)!=z.baseline:reason='Paired swap (scenario only)'
        quotes.append([z.pos,readable(z.key),z.id,int(z.baseline),int(getattr(z,POLICY)),int(getattr(z,POLICY)-z.baseline),
                       int(z.cap05),int(z.cap05-z.baseline),z.cache_status,reason,z.stage,z.signal_pp])
    s=sheet(w,'All 661 quotes','Change scenarios are not approved prices. 5% column is a separate broad sensitivity, not a recommendation.',
            ('POS','Player','Sleeper ID','Live FV','Conservative FV','Delta','5% scenario FV','Delta (5%)','Dated status','Why unchanged / moved',
             '2-year projected pts','Forecast rank gap (pp)'),quotes,(9,24,15,12,16,11,17,14,17,42,19,19))
    s.conditional_formatting.add(f'F5:F{s.max_row}',CellIsRule(operator='greaterThan',formula=['0'],fill=PatternFill('solid',fgColor=TEAL)))
    s.conditional_formatting.add(f'F5:F{s.max_row}',CellIsRule(operator='lessThan',formula=['0'],fill=PatternFill('solid',fgColor=RED)))
    for i in range(5,s.max_row+1):s.cell(i,11).number_format='0.0';s.cell(i,12).number_format='0.0'
    valid=evidence['archived_count']
    actual=[('Completed current-league trades',valid['trade_count'],'Real accepted deals; no rejected or canceled offers counted.'),
            ('Initially pre-priced deals',valid['eligible_numeric_trade_count'],'Strict pre-trade stored valuation.'),
            ('Complete paired player-model deals',sum(z['status']=='all_players_matched' for z in evidence['trades']),'Held original pick prices and terms fixed. Accepted does not mean exactly fair.'),
            ('Qualified league ballots',vote['coverage']['matched_ballots'],'Matched ballots came from one contributing manager; too thin.'),
            ('Startup draft picks',startup['official_picks'],'Official 2024 LOG startup, one draft under older lineup rules.'),
            ('Exact same-position veterans modeled',startup['same_position_modeled_draftees'],'No fabricated pre-draft current price. Draft order is not trade price.'),
            ('Startup order: total points model',round(startup['metrics']['draft_all_matched_positions']['stats']['two_stage']['order_correlation'],3),'Cross-position exploratory rank correlation.'),
            ('Startup order: starter-marginal model',round(startup['metrics']['draft_all_matched_positions']['stats']['marginal']['order_correlation'],3),'Position scarcity brought modeled order closer to what drafters did.'),
            ('Held-out starter model overall',round(float(years.marginal_spearman.mean()),3),f'vs {years.two_stage_spearman.mean():.3f} for simpler total points ranked against same starter-marginal target.'),
            ('Held-out starter model top-24',round(float(years.marginal_elite_overlap.mean()),2),f'vs {years.two_stage_elite_overlap.mean():.2f} top-24 hits for total points; research alternative only.')]
    sa=sheet(w,'Trade evidence','Keep forecast accuracy, real preferences and synthetic trade risk separate.',('Evidence','Result','What it establishes'),actual,(37,16,75))
    for i in range(5,sa.max_row+1):sa.row_dimensions[i].height=35
    ss=[]
    for k,v in pkg.items():
        ss.append([k.replace('_',' '),v['all'],v['touched'],v['production_changed'],v['package_eligibility_switches'],
                   v['only_production_changes_label'],v['baseline_premium_bridge_changed']])
    sheet(w,'Package risk','36,000 deterministic offers; not a sample of historical trades.',
          ('Scenario','Offers','Affected assets somewhere','Verdicts changed','Package applied/off switched','Only after package recomputation','With old premium held fixed'),
          ss,(31,13,22,16,20,24,22))
    arc=archive[archive.kind.isin(('mature_two_year_proxy','2026_three_week_available'))&archive.pool.eq('all')].copy()
    arc=arc[(arc.origin.lt(2026))|arc.week.isin((2,5,8,11))]
    sig=('fv','stage','adjacent_swap','cap02','cap05','cap08','qb_dl_cap05','simple')
    posrows=[]
    for (kind,p),g in arc[arc.signal.isin(sig)].groupby(['kind','pos']):
        base=float(g[g.signal.eq('fv')].spearman.mean())
        for sign,z in g.groupby('signal'):
            posrows.append([kind.replace('_',' '),p,sign.replace('_',' '),len(z),int(z.n.sum()),
                        round(float(z.spearman.mean()),3),round(float(z.spearman.mean()-base),3),round(float(z.pair_accuracy.mean()),3)])
    s=sheet(w,'Football replay','2026 uses archived dollar boards, next 3-week results. Older two-year test uses prior-score ranking as a proxy, not historical LOG prices.',
            ('Test','POS','Policy','Position×time cells','Player checkpoints','Rank correlation','Delta vs baseline','Pair matched'),posrows,(34,9,23,19,19,16,15,15))
    for i in range(5,s.max_row+1):s.cell(i,8).number_format='0.0%'
    if not scout.empty:
        sheet(w,'Reviewed cases','Selected examples; a sample of failure cases, not medical advice or trade recommendations.',
              tuple(scout.columns),scout.itertuples(index=False,name=None),(25,13,14,14,14,64,43))
    w.active=0
    w.save(x.output)
    verify=load_workbook(x.output,data_only=True)
    assert verify['All 661 quotes'].max_row==665
    assert verify['Conservative swaps'].max_row==4+len(chosen)//2
    assert verify['Start here']['B5'].value.startswith('Pilot only')
    print(x.output, len(chosen),w.sheetnames)
if __name__=='__main__':main()
