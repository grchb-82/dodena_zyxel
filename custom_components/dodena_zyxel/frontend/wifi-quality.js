// Presentation of signal quality and observed AP changes, no dependencies.
const labels={excellent:'Ausgezeichnet',good:'Gut',fair:'Mäßig',poor:'Schlecht',critical:'Kritisch'};
export function qualityText(c){
  const label=labels[c.quality]||'Nicht verfügbar';
  return c.persistently_weak===true ? `${label} · seit ${Math.floor(c.weak_seconds/60)} min schwach` : label;
}
export function roamText(e){
  const date=new Date(e.time);
  return `${Number.isNaN(date.getTime())?'–':date.toLocaleString('de-DE')} · ${e.from_ap||'–'} → ${e.to_ap||'–'}${e.ssid?' · '+e.ssid:''}`;
}
export function weakClients(clients){return clients.filter(c=>c.persistently_weak===true);}
