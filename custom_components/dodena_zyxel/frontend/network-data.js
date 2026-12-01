// Pure presentation helpers, no external dependencies.
export function rate(v) {
  if (v == null || !Number.isFinite(Number(v)) || Number(v)<0) return '–';
  let n=Number(v)*1e6,i=0; const units=['bit/s','kbit/s','Mbit/s','Gbit/s','Tbit/s','Pbit/s'];
  while(n>=1000&&i<units.length-1){n/=1000;i++;}
  if(Math.round(n*100)>=100000&&i<units.length-1){n/=1000;i++;}
  return (n>0&&n<0.005?'<0,01':n.toLocaleString('de-DE',{maximumFractionDigits:2}))+' '+units[i];
}
export function findOverview(states, entity) {
  const list=entity?[states[entity]]:Object.values(states);
  return list.find(s=>s && s.state!=='unavailable' && s.attributes?.dodena_zyxel_dashboard)?.attributes.dodena_zyxel_dashboard;
}
export function count(n){return n==null?'–':String(n);}
export function percent(n,total){return total>0?Math.max(0,Math.min(100,100*n/total)):0;}
