import assert from 'node:assert/strict';
import {filterClients,selectAP,duration} from '../custom_components/dodena_zyxel/frontend/client-controls.js';
import {rate,count,findOverview} from '../custom_components/dodena_zyxel/frontend/network-data.js';
const clients=[{name:'Zeta',mac:'aa',ssid:'home',signal_dbm:-70},{name:'Alpha',mac:'bb',ssid:'guest',signal_dbm:null},{name:'Beta',mac:'cc',ssid:'home',signal_dbm:-50}];
assert.deepEqual(filterClients(clients,'HOME').map(c=>c.mac),['cc','aa']);
assert.deepEqual(filterClients(clients,'','signal').map(c=>c.mac),['cc','aa','bb']);
assert.deepEqual(clients.map(c=>c.mac),['aa','bb','cc']);
assert.deepEqual(filterClients(clients,'nonexistent'),[]);
const aps=[{id:'a',serial:'s1',name:'AP'},{id:'b',serial:'s2',name:'AP'}];
assert.equal(selectAP(aps,'AP'),undefined);assert.equal(selectAP(aps,'s2'),aps[1]);assert.equal(selectAP([aps[0]],''),aps[0]);assert.equal(selectAP(aps,''),undefined);
assert.equal(duration(4*604800+5*86400+14*3600+56*60),'4w5d14h');assert.equal(duration(6360),'1h46min');assert.equal(duration(null),'–');assert.equal(duration(0),'0sek');assert.equal(rate(0.81),'810 kbit/s');assert.equal(rate(1000),'1 Gbit/s');assert.equal(count(null),'–');
// Minimal DOM smoke test for both custom elements. No actual browser rendering implied.
class Element {
  constructor(tag='host'){this.tagName=tag.toUpperCase();this.children=[];this.dataset={};this.style={};this._text='';this.value='';}
  attachShadow(){this.shadowRoot=new Element('shadow');return this.shadowRoot;}
  append(...children){this.children.push(...children);}
  replaceChildren(...children){this.children=children;}
  setAttribute(){}
  set textContent(v){this._text=String(v);}
  get textContent(){return this._text+this.children.map(c=>c.textContent??String(c)).join(' ');}
  querySelectorAll(){return [];}
}
globalThis.HTMLElement=Element;globalThis.document={createElement:t=>new Element(t)};globalThis.window={};const registered=new Map();globalThis.customElements={get:k=>registered.get(k),define:(k,v)=>registered.set(k,v)};
await import('../custom_components/dodena_zyxel/frontend/dodena-zyxel-network-card.js');await import('../custom_components/dodena_zyxel/frontend/dodena-zyxel-ap-card.js');
const data={aps:1,online:1,clients:1,ssids:1,complete:true,inventory_ready:true,known_clients:1,unknown_clients:0,band24:1,band5:0,ssid_bands:{home:{total:1,'2.4GHz':1,'5GHz':0,other:0}},client_list:[{...clients[0],ap_id:'a',band:'2.4GHz'}],access_points:[{...aps[0],online:true,clients:1,metrics:{cpu:5,ram:50,uptime:6360,eth_speed:1000,cloud:true}}],roaming_history:[],weak_clients:0,quality_coverage_complete:true};
const states={'sensor.example':{state:'1',attributes:{dodena_zyxel_dashboard:data}}};assert.equal(findOverview(states),data);
const h={states,user:{is_admin:true},callService:async(...args)=>{h.called=args;}};
const n=new (registered.get('dodena-zyxel-network-card'))();n.setConfig({});n.hass=h;assert.match(n.shadowRoot.textContent,/home/);n.query='Zeta';n.render();assert.match(n.shadowRoot.textContent,/Zeta/);await n.markKnown('aa');assert.deepEqual(h.called,['dodena_zyxel','set_client_known',{mac:'aa',known:true}]);
const ap=new (registered.get('dodena-zyxel-ap-card'))();ap.setConfig({ap:'s1'});ap.hass=h;assert.match(ap.shadowRoot.textContent,/1h46min/);assert.match(ap.shadowRoot.textContent,/1 Gbit\/s/);ap.hass={states:{}};assert.match(ap.shadowRoot.textContent,/Keine eindeutige/);
console.log('Dashboard tests passed (pure functions + DOM stubs)');

// v0.2.3 traffic display and detail link, with native HA device history.
data.client_list[0].traffic={downstream:2.585,upstream:0.234,download_total:10286237,upload_total:930031,tx_rate:720,rx_rate:576};
data.client_list[0].traffic_device_id='device123'; n.hass={...h,states:{'sensor.example':{state:'1',attributes:{dodena_zyxel_dashboard:{...data}}}}};
assert.match(n.shadowRoot.textContent,/WLAN-Clients – Datenverkehr/);
n.open.add('traffic:aa');n.render();assert.match(n.shadowRoot.textContent,/Download gesamt/);assert.match(n.shadowRoot.textContent,/Gerät und Verlauf öffnen/);
assert.match(n.shadowRoot.textContent,/720 Mbit\/s/);
console.log('Traffic dashboard tests passed');

const {volume}=await import('../custom_components/dodena_zyxel/frontend/client-traffic.js');
assert.equal(volume(0),'0 B');assert.equal(volume(123),'123 B');assert.equal(volume(1234),'1,23 kB');assert.equal(volume(1234567),'1,23 MB');assert.equal(volume(1e9),'1 GB');assert.equal(volume(999999),'1 MB');assert.equal(volume(null),'–');assert.equal(volume(-1),'–');
console.log('Compact volume tests passed');
