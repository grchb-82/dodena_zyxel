import {findOverview,rate,count} from './network-data.js?v=0.1.8';
import {selectAP,duration,filterClients} from './client-controls.js?v=0.2.0';
const style=`:host{display:block}ha-card{padding:16px;box-sizing:border-box;color:var(--primary-text-color)}h2{font-size:17px;margin:0}h3{font-size:14px;margin:0 0 8px}header{display:flex;gap:12px;align-items:center}img{width:44px;height:44px}.muted{color:var(--secondary-text-color);font-size:12px}.warn{color:var(--warning-color,#c08000)}.ok{color:var(--success-color,#259b54)}.row{display:flex;gap:8px;justify-content:space-between;align-items:center;margin:7px 0}section{border-top:1px solid var(--divider-color);margin-top:12px;padding-top:12px}.tiles{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:14px}.tile{background:var(--secondary-background-color);border-radius:8px;padding:10px;text-align:center;overflow-wrap:anywhere}.value{font-size:21px;font-weight:600}.client{border-top:1px solid var(--divider-color);padding:8px 0;overflow-wrap:anywhere}button,select{font:inherit;color:inherit;background:var(--card-background-color);border:1px solid var(--divider-color);padding:8px;border-radius:6px;max-width:100%}button{cursor:pointer}`;
const el=(t,v,c)=>{let e=document.createElement(t);if(v!=null)e.textContent=v;if(c)e.className=c;return e;};
const add=(e,...children)=>{e.append(...children);return e;};
const row=(a,b)=>add(el('div',null,'row'),el('span',a),el('span',b));
const sec=t=>add(el('section'),el('h3',t));
const unit=(n,u)=>n==null?'–':`${n} ${u}`;
class APCard extends HTMLElement{
  constructor(){super();this.attachShadow({mode:'open'});this.showClients=false;}
  setConfig(c){this.config=c||{};this.render();}
  set hass(h){this._hass=h;const d=findOverview(h.states,this.config?.entity);if(d!==this.previous){this.previous=d;this.render();}}
  getCardSize(){return 5;}
  static getStubConfig(){return {};}
  render(){if(!this.config||!this._hass)return;
    const d=findOverview(this._hass.states,this.config.entity),aps=d?.access_points||[];
    const ap=selectAP(aps,this.config.ap||this.selected),card=el('ha-card');
    const img=el('img');img.src='/local/dodena_zyxel/icon.png?v=0.2.5';img.alt='DODENA';
    const heading=add(el('div'),el('h2',this.config.title||ap?.name||'DODENA Zyxel – Access Point'),el('div',ap?(ap.online?'Online':'Offline'):'Access Point wählen',ap?.online?'ok':'warn'));
    card.append(add(el('header'),img,heading));
    if(!this.config.ap&&aps.length>1){const select=el('select');select.setAttribute('aria-label','Access Point');const empty=el('option','Access Point wählen');empty.value='';select.append(empty);for(const a of aps){const o=el('option',a.name);o.value=a.id;select.append(o);}select.value=this.selected||'';select.onchange=()=>{this.selected=select.value;this.render();};card.append(add(sec('Access Point'),select));}
    if(!ap||!ap.online){card.append(el('div',!ap?'Keine eindeutige AP-Datenquelle':'Keine aktuellen AP-Daten','warn'));this.shadowRoot.replaceChildren(el('style',style),card);return;}
    const m=ap.metrics||{},tiles=el('div',null,'tiles');for(const [name,v] of [['CPU',unit(m.cpu,'%')],['RAM',unit(m.ram,'%')],['Clients',count(ap.clients)]])tiles.append(add(el('div',null,'tile'),el('div',v,'value'),el('div',name,'muted')));card.append(tiles);
    card.append(add(sec('System'),row('Betriebszeit',duration(m.uptime)),row('Ethernet',rate(m.eth_speed)),row('Nebula',m.cloud==null?'–':m.cloud?'Verbunden':'Getrennt')));
    for(const [slot,band] of [[1,'2,4 GHz'],[2,'5 GHz']]){card.append(add(sec(band),row('Clients',count(m[`w${slot}_clients`])),row('Kanal',count(m[`w${slot}_channel`])),row('Kanalbreite',unit(m[`w${slot}_width`],'MHz')),row('Kanalauslastung',unit(m[`w${slot}_load`],'%'))));}
    card.append(add(sec('Netzwerkverkehr'),row('Empfang',rate(m.eth_rx_rate)),row('Versand',rate(m.eth_tx_rate))));
    const clients=sec('WLAN-Geräte');const b=el('button',this.showClients?'Ausblenden':'Anzeigen');b.setAttribute('aria-expanded',String(this.showClients));b.onclick=()=>{this.showClients=!this.showClients;this.render();};clients.append(b);
    if(this.showClients){const list=filterClients((d.client_list||[]).filter(c=>c.ap_id===ap.id));for(const c of list)clients.append(add(el('div',null,'client'),row(c.name||c.mac,unit(c.signal_dbm,'dBm')),el('div',[c.ssid,c.band,c.ip].filter(Boolean).join(' · '),'muted')));if(!list.length)clients.append(el('div','Keine aktuell erkannten Clients','muted'));}card.append(clients);
    this.shadowRoot.replaceChildren(el('style',style),card);
  }
}
if(!customElements.get('dodena-zyxel-ap-card'))customElements.define('dodena-zyxel-ap-card',APCard);
window.customCards=window.customCards||[];if(!window.customCards.some(c=>c.type==='dodena-zyxel-ap-card'))window.customCards.push({type:'dodena-zyxel-ap-card',name:'DODENA Zyxel – Access Point',description:'Einzelner Access Point mit System- und WLAN-Details'});
