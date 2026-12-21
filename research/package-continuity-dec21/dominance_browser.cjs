'use strict';
// Test a read-only comparison card with the actual app in a fixture. Never deploys it.
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict'),{chromium}=require('playwright');
const [root,out]=process.argv.slice(2),html0=fs.readFileSync(path.join(root,'index.html'),'utf8');
const code=fs.readFileSync(path.join(__dirname,'dominance.cjs'),'utf8').replace('module.exports={bounds};','return bounds;');
const demo=`
 const REVIEW_PACKAGE_BOUNDS = (()=>{${code}})();
 function renderConsolidationDominanceReview(){
  const node=document.getElementById('reviewPackageDominance');
  if(!node)return;
  if(!state.A.length||!state.B.length||(state.A.length===1&&state.B.length===1)){
   node.hidden=true;node.replaceChildren();return;
  }
  try{
   const r=REVIEW_PACKAGE_BOUNDS(state.A,state.B),h=document.createElement('strong'),p=document.createElement('p');
   h.textContent=r.result==='A'||r.result==='B'?'Side '+r.result+' stays ahead':
    r.result==='weight_sensitive'?'Depends on how you value depth':'No guaranteed outright leader';
   p.textContent='Direction check only: extra players can count less, and picks stay at face value. This does not set a player price.';
   node.replaceChildren(h,p);node.hidden=false;
  }catch{node.hidden=true;node.replaceChildren();}
 }
`;
const marker='<div id="packageBoundaryStatus" role="status"></div>';
const html=html0.replace(marker,marker+'<div id="reviewPackageDominance" class="trade-impact" hidden></div>')
 .replace('function renderPackageAdjustment(){',demo+'\nfunction renderPackageAdjustment(){renderConsolidationDominanceReview();');
a(html!==html0);
const mime={'.html':'text/html','.json':'application/json','.js':'text/javascript','.css':'text/css'};
(async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/tmp/chromium',args:['--no-sandbox']});
 const proof=[];
 try{for(const width of [320,390,1280]){
   const p=await b.newPage({viewport:{width,height:900}}),errs=[];
   p.on('pageerror',e=>errs.push(e.message));
   await p.route('**/*',route=>{
    const u=new URL(route.request().url());
    if(u.hostname!=='calculator.test')return route.abort();
    if(u.pathname==='/index.html')return route.fulfill({contentType:'text/html',body:html});
    const f=path.resolve(root,'.'+u.pathname);
    return f.startsWith(root+'/')&&fs.existsSync(f)&&fs.statSync(f).isFile()?route.fulfill({contentType:mime[path.extname(f)]||'application/octet-stream',body:fs.readFileSync(f)}):route.abort();
   });
   await p.goto('https://calculator.test/index.html#build-trade');
   await p.getByRole('button',{name:'Build Trade'}).click();
   const initial=await p.evaluate(()=>{
    const make=(id,name,pos,value)=>({type:'player',id,name,pos,value});
    state.A=[make('12527','Ashton Jeanty','RB',7035)];
    state.B=[make('8293','Coby Bryant','DB',2294),make('8314','Jalen Pitre','DB',3202),make('13285','Malachi Fields','WR',1510)];
    const signature=()=>JSON.stringify({state,verdict:tradeVerdictTotals(),stored:{...localStorage}});
    const before=signature();renderPackageAdjustment();return {equal:before===signature(),headline:document.querySelector('#reviewPackageDominance strong').textContent};
   });
   a.deepEqual(initial,{equal:true,headline:'Side A stays ahead'});
   const addition=await p.evaluate(()=>{
    state.B.push({type:'player',id:'10235',name:'Additional depth example',pos:'RB',value:455});
    const sign=()=>JSON.stringify({state,verdict:tradeVerdictTotals(),stored:{...localStorage}});
    const before=sign();renderPackageAdjustment();return {equal:before===sign(),headline:document.querySelector('#reviewPackageDominance strong').textContent};
   });
   a.deepEqual(addition,{equal:true,headline:'Depends on how you value depth'});
   a(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   a.deepEqual(errs,[]);
   proof.push({width,initial,addition,errors:errs});
   await p.close();
 }}finally{await b.close();}
 fs.writeFileSync(out,JSON.stringify({scope:'read-only experiment; injected only into a browser fixture',proof},null,2)+'\n');
})().catch(e=>{console.error(e);process.exitCode=1;});
