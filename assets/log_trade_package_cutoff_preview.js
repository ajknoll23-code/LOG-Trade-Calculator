(function (root, make) {
  'use strict';
  const api = make();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.LogTradePackageCutoffPreview = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';
  const POS = new Set(['QB','RB','WR','TE','DL','LB','DB']);
  const WIDTH = 100;
  function supports(a, b) {
    return Array.isArray(a) && Array.isArray(b) &&
      ((a.length === 1 && (b.length === 2 || b.length === 3)) ||
       (b.length === 1 && (a.length === 2 || a.length === 3))) &&
      [...a, ...b].every(x => x && x.type === 'player' && POS.has(x.pos) &&
        Number.isSafeInteger(x.value) && x.value > 0);
  }
  function offerSnapshot(offer) {
    return ['A', 'B'].map(side => (offer[side] || []).map(x => ({
      type:x.type, pos:x.pos, value:x.value, name:String(x.name || x.key || 'Player')
    })));
  }
  function findAxis(sides, i, j, material, evaluate) {
    const asset = sides[i][j];
    let prior, nearest = null;
    for (let price = Math.max(1, asset.value - WIDTH); price <= asset.value + WIDTH; price++) {
      const trial = sides.map((side, si) => si === i ? side.map((x, ai) =>
        ai === j ? {...x,value:price} : x) : side);
      const next = evaluate(trial[0],trial[1]);
      if (!Number.isFinite(next)) throw new Error('Package adjustment unavailable');
      if (prior !== undefined && Math.abs(next - prior) >= material) {
        const w = {name:asset.name, before:price - 1, after:price,
          distance:Math.min(Math.abs(price - 1 - asset.value), Math.abs(price - asset.value)),
          change:next - prior};
        if (prefer(w, nearest)) nearest = w;
      }
      prior = next;
    }
    return nearest;
  }
  function prefer(candidate, old) {
    return candidate && (!old || candidate.distance < old.distance ||
      (candidate.distance === old.distance && Math.abs(candidate.change) > Math.abs(old.change)));
  }
  async function nearestCutoff(a, b, evaluate, yieldFrame = async () => {}, current = () => true) {
    if (!supports(a,b)) return {status:'unsupported'};
    const sides = [a,b], target = (a.length === 1 ? a : b)[0];
    const material = Math.max(100, .02 * target.value);
    let nearest = null;
    for (const [i, side] of sides.entries()) for (const j of side.keys()) {
      await yieldFrame();
      if (!current()) return {status:'cancelled'};
      const candidate = findAxis(sides, i, j, material, evaluate);
      if (prefer(candidate, nearest)) nearest = candidate;
    }
    return nearest ? {status:'witness', nearest} : {status:'no_single_axis_witness'};
  }
  function render(container, offer, evaluate, enabled) {
    if (!container) return;
    const [a,b] = offerSnapshot(offer);
    if (!enabled || !supports(a,b)) {
      if (!container.hidden || container.dataset.cutoffKey) container.replaceChildren();
      container.hidden = true;
      delete container.dataset.cutoffKey;
      return;
    }
    const key = JSON.stringify([a,b]);
    if (!container.hidden && container.dataset.cutoffKey === key) return;
    const doc = container.ownerDocument;
    const button = doc.createElement('button'), result = doc.createElement('p');
    button.type = 'button';
    button.className = 'ui21-add-launcher-btn';
    button.textContent = 'Check nearby package cutoffs';
    result.setAttribute('role','status');
    result.className = 'package-adjustment-warning-copy';
    const current = () => container.dataset.cutoffKey === key && button.parentNode === container;
    const nextFrame = () => new Promise(resolve => setTimeout(resolve, 0));
    button.addEventListener('click', async () => {
      button.disabled = true;
      result.textContent = 'Checking…';
      try {
        const report = await nearestCutoff(a,b,evaluate,nextFrame,current);
        if (!current() || report.status === 'cancelled') return;
        if (report.status === 'witness') {
          const w = report.nearest;
          result.textContent = w.name + ' at ' + w.before.toLocaleString() + ' vs. ' +
            w.after.toLocaleString() + ' changes the package bonus by ' +
            Math.round(Math.abs(w.change)).toLocaleString() +
            ' FV. The check varied one player at a time. Your trade is unchanged.';
        } else {
          result.textContent = 'No material jump found within ±100 FV, testing one player at a time.';
        }
      } catch {
        if (current()) result.textContent = 'Nearby cutoff check unavailable. Your trade is unchanged.';
      } finally {
        if (current()) button.disabled = false;
      }
    });
    container.dataset.cutoffKey = key;
    container.hidden = false;
    container.replaceChildren(button,result);
  }
  return {supports,nearestCutoff,render};
});
