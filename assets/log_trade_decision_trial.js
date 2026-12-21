/* Opt-in decision trial. Reads, never changes, calculator quotes and verdicts. */
(function(){
  'use strict';
  const DAY=86400000, RECENT=270*DAY;
  const id=x=>typeof x==='string'&&/^[1-9][0-9]{0,15}$/.test(x);
  const split=s=>({p:s?.received_players,k:s?.received_picks,f:s?.received_faab});
  function receipts(archive,player,asOf){
    if(!id(player)||!Number.isFinite(asOf))return [];
    const seen=new Set(), rows=[];
    for(const r of archive?.trade_comps??[]){
      if(!r||typeof r.transaction_id!=='string'||!/^\d{10,24}$/.test(r.transaction_id)||
        !Number.isFinite(r.completed)||r.completed>=asOf||asOf-r.completed>RECENT||
        !/^20\d\d$/.test(r.league_season)||r.sides?.length!==2||
        r.sides[0]?.roster_id===r.sides[1]?.roster_id||seen.has(r.transaction_id))continue;
      const sides=r.sides.map(split);
      if(!sides.every(s=>Array.isArray(s.p)&&Array.isArray(s.k)&&Array.isArray(s.f)&&
        s.p.every(p=>id(p?.player_id)&&typeof p.name==='string')&&
        s.k.every(k=>/^20\d\d$/.test(k?.season)&&Number.isInteger(k.round)&&k.round>=1&&k.round<=6)))continue;
      const match=sides.findIndex(s=>s.p.some(p=>p.player_id===player));
      if(match<0||sides.flatMap(s=>s.p).filter(p=>p.player_id===player).length!==1)continue;
      seen.add(r.transaction_id);
      const a=sides[match],b=sides[1-match];
      rows.push({tx:r.transaction_id,at:r.completed,season:r.league_season,
        solo:a.p.length===1&&!a.k.length&&!a.f.length,
        rest:[...a.p.filter(p=>p.player_id!==player).map(p=>p.name),...a.k.map(p=>p.season+' round '+p.round),...(a.f.length?['FAAB']:[])],
        paid:[...b.p.map(p=>p.name),...b.k.map(p=>p.season+' round '+p.round),...(b.f.length?['FAAB']:[])],
        pick:b.k.length===1&&!b.p.length&&!b.f.length?b.k[0]:null});
    }
    return rows.sort((a,b)=>b.at-a.at||a.tx.localeCompare(b.tx));
  }
  function market(archive,sides,asOf){
    const assets=[...sides.A,...sides.B], unique=new Map(), asSeason=new Date(asOf).getUTCFullYear();
    if(!Array.isArray(archive?.trade_comps))return {reason:'Trade archive unavailable.',players:[]};
    for(const asset of assets)if(id(asset.id)&&!unique.has(asset.id))unique.set(asset.id,asset);
    const players=[...unique.values()].map(asset=>{
      const rows=receipts(archive,asset.id,asOf);
      // A pick-round span is an observed unit, not an FV estimate. Do not
      // mix bundled prices, pick horizons, or different draft calendars.
      const clean=[...new Map(rows.filter(r=>r.solo&&r.pick&&Number.isInteger(r.pick.original_roster_id)&&
        Number(r.season)===asSeason&&Number(r.pick.season)===asSeason+1)
        .map(r=>[r.pick.original_roster_id+':'+r.pick.round,r])).values()];
      const range=clean.length>=2 ? {low:Math.min(...clean.map(r=>r.pick.round)),
        high:Math.max(...clean.map(r=>r.pick.round)),n:clean.length,year:asSeason+1}:null;
      return {asset,rows:rows.slice(0,3),count:rows.length,range};
    });
    return {reason:unique.size?'No reliable range for this whole package. Completed LOG deals are context, not asking prices.':
      'No exact player matches to check. Pick-only, custom and FAAB-only offers are not graded.',players};
  }
  if(typeof module==='object'&&module.exports)module.exports={receipts,market};
  if(typeof document==='undefined'||new URLSearchParams(location.search).get('trade-trial')!=='1')return;
  const $=s=>document.querySelector(s), node=(tag,txt)=>{let n=document.createElement(tag);if(txt!=null)n.textContent=txt;return n;};
  const attach=(p,...c)=>{p.append(...c);return p;};
  const button=(s,handler)=>{const b=node('button',s);b.type='button';b.className='tab-btn';b.onclick=handler;return b;};
  const base=$('.meter-wrap');if(!base || !document.createElement('dialog').showModal)return;
  document.body.dataset.tradeTrial='active';
  const trial=node('section');trial.className='trade-result-adjusted';trial.id='tradeDecisionTrial';
  trial.setAttribute('aria-label','Trade decision trial');
  base.before(trial);
  const title=node('h3','Trade decision trial'), status=node('p');
  status.setAttribute('role','status');
  const begin=button('Start blind comparison',start);
  attach(trial,title,node('p','Enter an actual offer. Run Lineup Impact first if you want weekly projections in the comparison. Nothing is sent or saved by the trial.'),begin,status);
  const dialog=node('dialog');dialog.id='tradeDecisionTrialDialog';document.body.append(dialog);
  dialog.setAttribute('aria-label','Blind trade comparison');
  let archivePromise;
  function archive(){
    if(!archivePromise)archivePromise=fetch('data/trade_history.json',{cache:'no-store',signal:AbortSignal.timeout(10000)})
      .then(r=>{if(!r.ok)throw Error();return r.json();}).catch(()=>{archivePromise=null;return null;});
    return archivePromise;
  }
  function lineupSnapshot(){
    const text=$('[data-impact-status]')?.textContent.trim();
    const cards=Array.from(document.querySelectorAll('[data-impact-results] .log-impact-team'));
    if(cards.length!==2||!/^Week \d+ · Sleeper projections/.test(text??''))
      return {caption:'No verified lineup comparison loaded for this offer.',cards:[]};
    return {caption:text,cards:cards.map(c=>({heading:c.querySelector('h4').textContent,
      lines:[...c.querySelectorAll(':scope > p')].map(p=>p.textContent)}))};
  }
  function pricesSnapshot(){
    return ['#verdictText','#verdictSub','#verdictThreshold','#tradeResultAdjusted','#tradeResultRawHeading','#labelA','#labelB']
      .map(s=>$(s)).filter(n=>n&&!n.hidden).map(n=>n.textContent.trim()).filter(Boolean);
  }
  const sorts=()=>window.crypto.getRandomValues(new Uint8Array(1))[0]%2===0?['price','decision']:['decision','price'];
  async function start(){
    if(typeof window.logDecisionTrialOffer!=='function'||typeof dialog.showModal!=='function')return;
    const sides=window.logDecisionTrialOffer();
    if(!sides.A.length||!sides.B.length){status.textContent='Add an asset to each side first.';return;}
    const asOf=Date.now(), price=pricesSnapshot(), lineup=lineupSnapshot(), order=sorts();
    const selectedSide=node('select');selectedSide.setAttribute('aria-label','Your side'); 
    for(const s of ['A','B']){const o=node('option','Side '+s);o.value=s;selectedSide.append(o);}
    const close=button('Close trial',()=>dialog.close());
    let evidence=null;
    dialog.replaceChildren(node('h2','Blind trade comparison'),offer(sides),
      attach(node('label','Which side is yours? '),selectedSide),node('p','You’ll rate two views of this same offer, one at a time. Choose the side that sends your assets.'),close);
    const next=button('Begin rating',()=>rate(0,selectedSide.value));next.disabled=true;dialog.append(next);dialog.showModal();
    evidence=market(await archive(),sides,asOf);next.disabled=false;
    const responses=[];
    function rate(i,mine){
      const view=order[i], form=node('form'), choice=node('select'), helpful=node('select');
      for(const label of ['Choose…','Accept','Decline','Counter','Not enough information']){
        const o=node('option',label);o.value=label==='Choose…'?'':label;choice.append(o);
      }
      for(const label of ['Choose…','Helped me decide','Did not help me decide']){
        const o=node('option',label);o.value=label==='Choose…'?'':label;helpful.append(o);
      }
      choice.required=helpful.required=true;
      const go=node('button',i?'Finish comparison':'Next view');go.className='tab-btn';
      attach(form,attach(node('label','What would you do? '),choice),attach(node('label','Did this view help? '),helpful),go);
      form.onsubmit=e=>{e.preventDefault();responses.push({view,action:choice.value,helped:helpful.value});i?done(mine):rate(1,mine);};
      dialog.replaceChildren(node('h2','View '+(i+1)+' of 2'),offer(sides,mine),
        view==='price'?attach(node('section'),node('h3','Trade prices'),...price.map(t=>node('p',t))):decision(evidence,lineup,mine),form,close);
      dialog.querySelector('h2').tabIndex=-1;dialog.querySelector('h2').focus();
    }
    function done(mine){
      const label=v=>v==='price'?'Current price verdict':'Market comps + lineup impact';
      const report={at:new Date(asOf).toISOString(),offer:sides,mine,ratings:responses};
      const dl=button('Download my ratings',()=>{
        const u=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));
        const a=node('a');a.href=u;a.download='LOG-trade-trial-'+asOf+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);
      });
      dialog.replaceChildren(node('h2','Both views rated'),...responses.map(r=>node('p',label(r.view)+': '+r.action+' · '+r.helped+'.')),
        node('p','One offer tells us which view helped here, not whether the new approach works overall. Download to keep a copy; closing discards this session.'),dl,close);
    }
  }
  function offer(sides,mine){
    return attach(node('div'),...['A','B'].map(s=>node('p',
      'Side '+s+(mine===s?' (you)':'')+' sends: '+sides[s].map(a=>a.name).join(' + '))));
  }
  function decision(evidence,lineup,mine){
    const box=attach(node('section'),node('h3','What LOG managers paid'),node('p',evidence.reason));
    for(const {asset,count,rows,range} of evidence.players){
      box.append(node('h4',asset.name),node('p',count?count+' exact-player LOG deals in the last 270 days.':'No recent exact-player LOG deals found.'));
      if(range)box.append(node('p',range.year+' rounds '+(range.low===range.high?range.low:range.low+'–'+range.high)+' observed in '+range.n+' clean trades for one pick. Slot within round can matter.'));
      for(const r of rows)box.append(node('p',new Date(r.at).toISOString().slice(0,10)+': '+asset.name+
        (r.rest.length?' + '+r.rest.join(' + '):'')+' for '+(r.paid.join(' + ')||'unverified return')+'.'));
    }
    const external=node('a','Check completed offense trades on FantasyCalc');
    external.href='https://fantasycalc.com/database';external.target='_blank';external.rel='noopener noreferrer';
    box.append(attach(node('p'),external),node('p','Use Dynasty, 2 QBs, 12 teams, 0.5 PPR, no TE premium. Outside trades do not establish LOG IDP or mixed-package prices.'),
      node('h3','What it does for your lineup'),node('p',lineup.caption));
    if(lineup.cards.length)for(const s of [mine,mine==='A'?'B':'A']){
      const card=lineup.cards[s==='A'?0:1];
      box.append(node('h4',card.heading),...card.lines.map(p=>node('p',p)));
    }
    return box;
  }
})();
