'use strict';
// Load the actual candidate files into an isolated browser. Never contacts the public site.
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict');
const {chromium}=require('playwright');
const [root0,out]=process.argv.slice(2);
const root=path.resolve(root0||path.join(__dirname,'../..'));
const app=fs.readFileSync(path.join(root,'index.html'),'utf8');
const html=app;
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
  a.match(await p.locator('#packageFallbackEvidence').innerText(),/Legacy bonus outside its tested range/i);
  a.match(await p.locator('#packageFallbackEvidence').innerText(),/1.00× the single player’s value/);
  await button.click();
  const result=p.locator('#packageNearbyCutoff [role=status]');
  await result.getByText(/Malachi Fields at 1,478 vs\. 1,479 changes the package bonus by 7,395 FV/).waitFor({state:'visible',timeout:4000});
  a.equal(await protectedState(),before,'click must not edit basket, storage or values');
  a(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'no horizontal overflow');
  const text=await result.innerText();
  await p.evaluate(()=>{
   document.querySelector('#packageNearbyCutoff button').click();
   state.B[2].value=1004;renderPackageAdjustment();
  });
  await p.waitForTimeout(120);
  a.equal(await p.locator('#packageNearbyCutoff [role=status]').innerText(),'','stale scan cannot write to a changed supported basket');
  await p.evaluate(()=>{state.B=state.B.slice(0,1);renderPackageAdjustment();});
  a.equal(await button.count(),0,'button and stale warning are gone for unsupported trade');
  a.equal(await p.locator('#packageNearbyCutoff').isVisible(),false,'hidden wrapper takes no space');
  a.equal(await p.locator('#packageFallbackEvidence').isVisible(),false);
  await p.evaluate(()=>{state.B.push({id:'pick-r3',type:'pick',name:'2027 pick',value:1300,pos:''});renderPackageAdjustment();});
  a.equal(await button.count(),0,'player-pick trade gets no warning');
  await p.evaluate(()=>{
   const player=(id,key,pos,value)=>({id,key,name:key,playerKey:key,pos,value,type:'player'});
   state.A=[player('9221','Jahmyr Gibbs','RB',9497)];
   state.B=[player('9228','Bryce Young','QB',4259),player('6794','Justin Jefferson','WR',3663),player('7600','Pat Freiermuth','TE',2161)];
   render();
  });
  a.equal(await p.locator('#verdictText').textContent(),'Depends on package adjustment');
  a.equal(await p.locator('#verdictSub').innerText(),'Raw FV: Fair trade · Package estimate: Strongly favors A');
  a.equal(await p.locator('#tradeResultAdjustedHeading').innerText(),'After Package Adjustment · model estimate');
  a.match(await p.locator('#packageFallbackEvidence').innerText(),/Legacy bonus outside its tested range/i);
  a.deepEqual(await p.evaluate(()=>[sideTotal('A'),sideTotal('B'),Math.round(tradeVerdictTotals().A*100)/100]),[9497,10083,19480.60]);
  a(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'comparison headline cannot overflow');
  await p.evaluate(()=>{state.B[0].value=3946;render();});
  a.equal(await p.locator('#verdictText').textContent(),'Fair Trade');
  a.equal(await p.locator('#packageFallbackEvidence').isVisible(),false);
  a.deepEqual(errs,[]);
  checks.push({width,text,state_unchanged:true,storage_unchanged:true,unsupported_hidden:true,errors:errs});
  await p.close();
 }
}finally{await b.close()}
const receipt=JSON.stringify({scope:'candidate browser fixture; cutoff and comparison headline; not deployed',checks},null,2)+'\n';
if(out)fs.writeFileSync(out,receipt);else console.log(receipt);
})().catch(e=>{console.error(e);process.exitCode=1});
