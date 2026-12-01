// Presentation only; server owns persistent recognition state.
export function historyText(c) {
  const date=v=>{if(!v)return '–';const d=new Date(v);return Number.isNaN(d.getTime())?'–':d.toLocaleString('de-DE');};
  return `${c.known===true?'Bekannt':c.known===false?'Unbekannt':'Nicht klassifiziert'} · Erstmals: ${date(c.first_seen)} · Zuletzt: ${date(c.last_seen)}`;
}
