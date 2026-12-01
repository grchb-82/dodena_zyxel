import asyncio
import logging
import time
from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from .const import DOMAIN
from .settings import fresh_limit
_LOGGER=logging.getLogger(__name__)

class Hub:
    def __init__(self):
        self.aps={}
        self.central_lock=asyncio.Lock()
        self.registry_ready=False
        self.clients={}
        self.names={}
        from .name_resolver import NameResolver
        self.name_resolver=NameResolver()
        self.tracker_ids={}
        self.roaming=0; self.complete=False; self.configured_count=0
    @callback
    def update(self,hass):
        now=time.monotonic(); seen={}
        configured=[e for e in hass.config_entries.async_entries(DOMAIN) if not e.disabled_by and not getattr(e,"data",{}).get("central")]
        self.configured_count=len(configured)
        complete=bool(self.aps) and all(e.entry_id in self.aps for e in configured)
        for ap in self.aps.values():
            if not ap.last_update_success or not ap.data or not ap.data.get('clients_valid') or now-ap.sample>fresh_limit(ap):
                complete=False; continue
            for station in ap.data['clients']:
                mac=station['MAC']; seen.setdefault(mac,[]).append((ap,station))
        self.complete=complete
        for c in self.clients.values(): c['observed']=False
        for mac, candidates in seen.items():
            def rank(pair):
                try: return int(pair[1].get('RSSI dBm',-999))
                except ValueError: return -999
            previous=self.clients.get(mac)
            # Keep the current association during ambiguous double observations.
            sticky=[pair for pair in candidates if previous and pair[0].entry.entry_id==previous.get('ap_id')]
            ap,s=max(sticky or candidates,key=rank)
            ap_id=ap.entry.entry_id
            changed=bool(previous and previous['state'] is True and previous.get('ap_id')!=ap_id)
            if changed: self.roaming+=1
            from datetime import datetime, timezone
            last_roam=datetime.now(timezone.utc).isoformat() if changed else (previous or {}).get('last_roam')
            self.clients[mac]={'last_roam':last_roam,'observed':True,'ap_id':ap_id,'station':s,'ap':ap.entry.title,'state':True,'last':now,'missing_since':None,'candidates':[a.entry.title for a,_ in candidates]}
        for mac,c in self.clients.items():
            if mac not in seen:
                if not complete:
                    c['state']=None; c['missing_since']=None
                else:
                    if c['missing_since'] is None: c['missing_since']=now
                    if now-c['missing_since']>=getattr(self,'settings',{}).get('away_seconds',120): c['state']=False
        if self.registry_ready:
            from .client_devices import reconcile
            try:
                self.name_resolver.refresh(hass,self)
            except Exception:
                _LOGGER.exception("WLAN name resolution failed")
            try:
                reconcile(hass,self)
            except Exception:
                _LOGGER.exception('WLAN device registry reconciliation failed')
        from .client_history import publish
        publish(hass,self,seen,now)
        from .roaming_history import publish as publish_quality
        publish_quality(self,seen)
        from .traffic_monitor import publish as publish_traffic
        publish_traffic(self,seen)
        async_dispatcher_send(hass,DOMAIN+'_clients')

