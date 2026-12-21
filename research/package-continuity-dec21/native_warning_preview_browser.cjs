'use strict';
// Inject a preview into in-memory HTML only. No repository or hosted file is written.
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict');
const {chromium}=require('playwright');
const [root,out]=process.argv.slice(2);
const app=fs.readFileSync(path.join(root,'index.html'),'utf8');
const src=fs.readFileSync(path.join(__dirname,'boundary_preview.cjs'),'utf8');
const scan=src.slice(src.indexOf('function scan('),src.indexOf('function main('));
a(scan.startsWith('function scan('));
const extra=`
const LOG_PKG_WARNING_PREVIEW = (() => {
 const assert = ok => { if(!ok) throw Error('invalid warning width'); };
 ${scan}
 const snapshot=()=>[state.A,state.B].map(side=>side.map(u=>({id:u.id,type:u.type,pos:u.pos,value:u.value,name:u.name,key:u.key})));
 const evaluate=(A,B)=>{
  const t={A,B},v=packageAdjustmentAssessment(t),premium=v.packageAdjustment?.adjustment||0;
  const raw=A.reduce((s,x)=>s+x.value,0)-B.reduce((s,x)=>s+x.value,0);
  const signed=v.packageAdjustment?.targetSide==='B'?-premium:premium;
  return {raw,adjusted:raw+signed,premium:signed,label:'preview only',favored:null};
 };
 const allowed=a=>a.flat().every(x=>x.type==='player'&&['QB','RB','WR','TE','DL','LB','DB'].includes(x.pos)&&Number.isSafeInteger(x.value)&&x.value>0)&&
  ((a[0].length===1&&[2,3].includes(a[1].length))||(a[1].length===1&&[2,3].includes(a[0].length)));
 function refresh(){
  const root=document.getElementById('logPackageWarningPreview');
  if(!root)return;
  const values=snapshot(), key=JSON.stringify(values);
  if(!allowed(values)){
   root.hidden=true;root.replaceChildren();delete root.dataset.current;return;
  }
  if(root.dataset.current===key&&!root.hidden)return;
  root.dataset.current=key;root.hidden=false;root.replaceChildren();
  const button=document.createElement('button');
  button.type='button';button.className='ui21-add-launcher-btn';button.textContent='Check nearby package cutoffs';
  const text=document.createElement('p');
  text.setAttribute('role','status');text.className='package-adjustment-warning-copy';
  root.append(button,text);
  button.addEventListener('click',()=>{
   button.disabled=true;text.textContent='Checking…';
   setTimeout(()=>{
    if(root.dataset.current!==key)return;
    try{
     const r=scan(...values,evaluate,100), w=r.nearest;
     text.textContent=w?
      w.name+' at '+w.before_value.toLocaleString()+' vs. '+w.after_value.toLocaleString()+
      ' changes the package bonus by '+Math.round(Math.abs(w.premium_step)).toLocaleString()+
      ' FV. Only one player price changed in this test. Your quote is unchanged.':
      'No material jump found within 100 FV per player, tested one price at a time.';
    }catch{ text.textContent='Nearby cutoff check unavailable. Your quote is unchanged.'; }
    finally{button.disabled=false;}
   },0);
  });
 }
 return {refresh};
})();
`;
const markup='<div id="logPackageWarningPreview" class="trade-impact" hidden></div>';
const html=app.replace('<div id="packageBoundaryStatus" role="status"></div>','<div id="packageBoundaryStatus" role="status"></div>'+markup)
 .replace('function renderPackageAdjustment(){',extra+'\nfunction renderPackageAdjustment(){\n LOG_PKG_WARNING_PREVIEW.refresh();');
a(html!==app&&html.includes('function scan('));
const types={'.html':'text/html','.json':'application/json','.js':'text/javascript','.css':'text/css'};
(async()=>{
const b=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/tmp/chromium',args:['--no-sandbox']});
const checks=[];
try{
 for(const width of [320,390,1280]){
  const p=await b.newPage({viewport:{width,height:900}});
  const errs=[];p.on('pageerror',e=>errs.push(e.message));
  await p.route('**/*',async route=>{
   const u=new URL(route.request().url());
   if(u.hostname!=='calculator.test')return route.abort();
   if(u.pathname==='/index.html')return route.fulfill({contentType:'text/html',body:html});
   const f=path.resolve(root,'.'+u.pathname);
   if(!f.startsWith(root+'/')||!fs.existsSync(f)||!fs.statSync(f).isFile())return route.abort();
   return route.fulfill({contentType:types[path.extname(f)]||'application/octet-stream',body:fs.readFileSync(f)});
  });
  await p.goto('https://calculator.test/index.html');
  await p.getByRole('button',{name:'Build Trade'}).click();
  await p.evaluate(()=>{
   const p=(id,key,pos,value)=>({id,key,name:key,playerKey:key,pos,value,type:'player'});
   state.A=[p('12527','Ashton Jeanty','RB',7035)];
   state.B=[p('8293','Coby Bryant','DB',2294),p('8314','Jalen Pitre','DB',3202),p('13285','Malachi Fields','WR',1510)];
   renderPackageAdjustment();
  });
  const protectedState=()=>p.evaluate(()=>JSON.stringify({v:tradeVerdictTotals(),state,stored:{...localStorage}}));
  const before=await protectedState(),button=p.getByRole('button',{name:'Check nearby package cutoffs'});
  await button.click();
  const result=p.locator('#logPackageWarningPreview [role=status]');
  await result.getByText(/Malachi Fields at 1,478 vs\. 1,479 changes the package bonus by 7,395 FV/).waitFor({state:'visible',timeout:4000});
  a.equal(await protectedState(),before,'click must not edit basket, storage or values');
  a(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'no horizontal overflow');
  const text=await result.innerText();
  await p.evaluate(()=>{state.B=state.B.slice(0,1);renderPackageAdjustment();});
  a.equal(await button.count(),0,'button and stale warning are gone for unsupported trade');
  await p.evaluate(()=>{state.B.push({id:'pick-r3',type:'pick',name:'2027 pick',value:1300,pos:''});renderPackageAdjustment();});
  a.equal(await button.count(),0,'player-pick trade gets no warning');
  a.deepEqual(errs,[]);
  checks.push({width,text,state_unchanged:true,storage_unchanged:true,unsupported_hidden:true,errors:errs});
  await p.close();
 }
}finally{await b.close()}
fs.writeFileSync(out,JSON.stringify({scope:'in-memory browser fixture; not deployed',checks},null,2)+'\n');
})().catch(e=>{console.error(e);process.exitCode=1});
