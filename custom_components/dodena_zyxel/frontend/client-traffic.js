import {rate} from './network-data.js?v=0.1.8';
export function volume(v){
  if(v==null||!Number.isFinite(v)||v<0)return '–';
  const units=['B','kB','MB','GB','TB','PB','EB'];let i=0;
  while(v>=1000&&i<units.length-1){v/=1000;i++;}
  if(Math.round(v*100)>=100000&&i<units.length-1){v/=1000;i++;}
  return v.toLocaleString('de-DE',{maximumFractionDigits:2})+' '+units[i];
}
export function trafficRows(clients,el,row,open,toggle){
  const root=el('div');
  const ordered=[...clients].sort((a,b)=>((b.traffic?.downstream??0)+(b.traffic?.upstream??0))-((a.traffic?.downstream??0)+(a.traffic?.upstream??0)) || String(a.name||a.mac).localeCompare(String(b.name||b.mac)));
  if(!ordered.length) root.append(el('div','Keine aktuell erkannten Clients','muted'));
  for(const c of ordered){
    const t=c.traffic||{}, key='traffic:'+c.mac;
    const box=el('div',null,'client'), button=el('button');
    button.setAttribute('aria-expanded',String(open.has(key)));
    button.append(row(c.name||c.mac,(open.has(key)?'▴':'▾')),row('↓ '+rate(t.downstream),'↑ '+rate(t.upstream),'row muted'));
    button.onclick=()=>toggle(key);box.append(button);
    if(open.has(key)){
      box.append(row('Download gesamt',volume(t.download_total)),row('Upload gesamt',volume(t.upload_total)),row('WLAN TX',rate(t.tx_rate)),row('WLAN RX',rate(t.rx_rate)),el('div',[c.access_point,c.ip,c.band,c.signal_dbm==null?null:c.signal_dbm+' dBm'].filter(Boolean).join(' · '),'muted'));
      if(typeof c.traffic_device_id==='string' && /^[a-zA-Z0-9_-]+$/.test(c.traffic_device_id)){
        const a=el('a','Gerät und Verlauf öffnen');a.href='/config/devices/device/'+encodeURIComponent(c.traffic_device_id);box.append(a);
      }
    }
    root.append(box);
  }
  return root;
}
