// Pure functions used by both dashboard views.
export function filterClients(clients, query='', order='name') {
  const q=String(query).trim().toLocaleLowerCase();
  const filtered=clients.filter(c=>!q||[c.name,c.mac,c.ip,c.ssid,c.access_point,c.band].some(v=>String(v??'').toLocaleLowerCase().includes(q)));
  const text=(c,k)=>String(c[k]??'');
  const signal=c=>c.signal_dbm!=null && Number.isFinite(Number(c.signal_dbm))?Number(c.signal_dbm):-Infinity;
  return filtered.sort((a,b)=>(order==='signal'?signal(b)-signal(a):text(a,order).localeCompare(text(b,order),'de'))||text(a,'name').localeCompare(text(b,'name'),'de')||text(a,'mac').localeCompare(text(b,'mac')));
}
export function selectAP(aps, key) {
  if (!key) return aps.length===1?aps[0]:undefined;
  const matches=aps.filter(a=>[a.id,a.serial,a.name].includes(key));
  return matches.length===1?matches[0]:undefined;
}
export function duration(value){
  if(value==null||!Number.isFinite(Number(value))||Number(value)<0)return '–';
  let n=Math.floor(Number(value));
  const groups=n>=31536000?[[31536000,'y'],[604800,'w'],[86400,'d']]:n>=604800?[[604800,'w'],[86400,'d'],[3600,'h']]:n>=86400?[[86400,'d'],[3600,'h'],[60,'min']]:n>=3600?[[3600,'h'],[60,'min']]:n>=60?[[60,'min'],[1,'sek']]:[[1,'sek']];
  return groups.map(([size,label])=>{let v=Math.floor(n/size);n%=size;return v?v+label:'';}).join('')||'0sek';
}
