/* Display-only findings for large same-direction disagreements between two half-PPR,
   12-team superflex dynasty boards. No raw third-party ranks or values are stored.
   Rebuild via research/fv-evidence-review-dec20/market/cardinal-stress.cjs and the same exact
   ID/position rank comparison. Reviewed Dec 20 Arizona time; fail closed after Dec 24 Arizona. */
(function(){
  'use strict';
  const starts=Date.parse('2026-12-21T00:48:30Z');
  const ends=Date.parse('2026-12-25T07:00:00Z');
  const rows=new Map([
    ["1166", ["kirk cousins","QB",586,"higher"]],
    ["3321", ["tyreek hill","WR",2329,"lower"]],
    ["5001", ["dalton schultz","TE",2583,"lower"]],
    ["5012", ["mark andrews","TE",2442,"lower"]],
    ["5849", ["kyler murray","QB",3966,"lower"]],
    ["5870", ["daniel jones","QB",3800,"lower"]],
    ["6819", ["michael pittman","WR",3427,"lower"]],
    ["6904", ["jalen hurts","QB",5637,"lower"]],
    ["7002", ["juwan johnson","TE",2762,"lower"]],
    ["7567", ["kenny gainwell","RB",2712,"lower"]],
    ["8110", ["jake ferguson","TE",3066,"lower"]],
    ["8126", ["wandale robinson","WR",3902,"lower"]],
    ["8676", ["rashid shaheed","WR",3106,"lower"]],
    ["9229", ["anthony richardson","QB",879,"higher"]],
    ["9494", ["marvin mims","WR",1725,"lower"]],
    ["11557", ["joe milton","QB",1073,"higher"]],
    ["11565", ["jj mccarthy","QB",854,"higher"]],
    ["12487", ["terrance ferguson","TE",1229,"higher"]],
    ["12492", ["pat bryant","WR",1900,"higher"]],
    ["12495", ["ollie gordon","RB",805,"higher"]],
    ["12501", ["matthew golden","WR",3111,"higher"]],
    ["12511", ["will howard","QB",1402,"lower"]],
    ["13269", ["fernando mendoza","QB",2341,"higher"]],
    ["13274", ["germie bernard","WR",1507,"higher"]],
    ["13276", ["omar cooper","WR",2228,"higher"]],
    ["13279", ["carnell tate","WR",3308,"higher"]],
    ["13281", ["jordyn tyson","WR",2365,"higher"]],
    ["13285", ["malachi fields","WR",1004,"higher"]],
    ["13293", ["jakobi lane","WR",1114,"higher"]],
    ["13296", ["caleb douglas","WR",1097,"higher"]],
    ["13298", ["kc concepcion","WR",2445,"higher"]],
    ["13301", ["antonio williams","WR",1081,"higher"]],
    ["13305", ["mike washington","RB",926,"higher"]],
    ["13311", ["chris bell","WR",1089,"higher"]],
    ["13317", ["ted hurst","WR",864,"higher"]],
    ["13330", ["kenyon sadiq","TE",1381,"higher"]],
    ["13337", ["emmett johnson","RB",1077,"higher"]],
    ["13345", ["jonah coleman","RB",1578,"higher"]],
    ["13346", ["denzel boston","WR",1997,"higher"]],
    ["13349", ["eli stowers","TE",591,"higher"]],
    ["13414", ["kaelon black","RB",881,"higher"]],
    ["13421", ["eli raridon","TE",710,"higher"]],
  ]);
  const tierStarts=Date.parse('2026-12-21T01:38:54Z');
  const tiers=new Map([
    ["3294",["dak prescott","QB",5489,"lower"]],
    ["8183",["brock purdy","QB",4902,"higher"]],
    ["6770",["joe burrow","QB",4648,"higher"]],
    ["11563",["bo nix","QB",5341,"lower"]],
    ["8151",["kenneth walker","RB",4689,"higher"]],
    ["12490",["bhayshul tuten","RB",3165,"higher"]],
    ["8137",["george pickens","WR",5864,"lower"]],
    ["6794",["justin jefferson","WR",3663,"higher"]],
    ["11632",["malik nabers","WR",4042,"higher"]],
  ]);
  function finding(asset,key,now){
    if(!Number.isFinite(now) || now<starts || now>=ends ||
       asset?.type!=='player' || asset.quoteKind!=='canonical' || asset.provisionalRosterFV) return null;
    const id=String(asset.quoteSleeperId||'');
    const tier=!rows.has(id) && now>=tierStarts && tiers.has(id);
    const row=tier?tiers.get(id):rows.get(id);
    if(!row || row[0]!==key || row[1]!==asset.pos || row[2]!==asset.value) return null;
    return {direction:row[3], label:'Dec 20',tier};
  }
  if(typeof module==='object' && module.exports) module.exports=finding;
  else if(typeof window==='object') window.logTradeMarketFinding=finding;
})();
