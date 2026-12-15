import logging
import time
from datetime import timedelta
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .const import FAST, SLOW, NTP, DOMAIN
from .ssh import SSH
from .settings import AP_FIELDS, values
from .connection_monitor import CONNECTION_SIGNAL, ConnectionMonitor
from .parser import parse, valid_clients
_LOGGER=logging.getLogger(__name__)

class AP(DataUpdateCoordinator):
    def __init__(self,hass,entry):
        self._traffic_hub=hass.data.get(DOMAIN)
        self.settings=values(entry.options,AP_FIELDS)
        self.poll_seconds=self.settings["poll_seconds"]
        self.monitor=ConnectionMonitor(self.poll_seconds)
        super().__init__(hass,_LOGGER,name=entry.title,update_interval=timedelta(seconds=self.poll_seconds))
        self.entry=entry; self.ssh=SSH(entry.data); self.raw={}; self.slow=0; self.ntp=0; self.sample=0
    async def _async_update_data(self):
        now=time.monotonic(); commands=list(FAST)
        slow=not self.raw or now-self.slow>=self.settings["system_seconds"]; ntp=not self.raw or now-self.ntp>=self.settings["ntp_seconds"]
        if slow: commands+=SLOW
        if ntp: commands.append(NTP)
        try:
            fresh=await self.ssh.run(commands); raw={**self.raw,**fresh}; data=parse(raw)
            if data.get('serial')!=self.entry.unique_id: raise ValueError('Serial mismatch')
            data['clients_valid']=valid_clients(data)
            generation=getattr(self.ssh, 'generation', 0)
            from .traffic_parser import collect
            hub=getattr(self,'_traffic_hub',None)
            if hub is not None and getattr(hub,'settings',{}).get('client_traffic',True):
                data['traffic_tables']=await collect(self.ssh)
                if generation != getattr(self.ssh, 'generation', 0):
                    # Do not publish a mixture of samples across SSH sessions.
                    data['traffic_tables']={}
            data['ssh_generation']=generation
            for slot in (1,2):
                for direction in ('rx','tx'):
                    key=f'w{slot}_{direction}_bytes'; prev=(self.data or {}).get(key)
                    value=data.get(key)
                    if self.last_update_success and data['ssh_generation']==(self.data or {}).get('ssh_generation', 0) and prev is not None and value is not None and value>=prev and now>self.sample and data.get('uptime',0)>=(self.data or {}).get('uptime',0): data[f'w{slot}_{direction}_rate']=(value-prev)*8/(now-self.sample)/1e6
            self.raw=raw; self.sample=now
            if slow:self.slow=now
            if ntp:self.ntp=now
            self.update_interval=timedelta(seconds=self.monitor.success(time.monotonic()-now))
            return data
        except Exception as exc:
            self.update_interval=timedelta(seconds=self.monitor.failure(type(exc).__name__))
            raise UpdateFailed(type(exc).__name__) from exc
        finally:
            # HA's coordinator may suppress notifications for repeated failures.
            # Health sensors still need the new counters on every poll.
            if getattr(self, 'hass', None) is not None:
                from homeassistant.helpers.dispatcher import async_dispatcher_send
                try:
                    async_dispatcher_send(self.hass, CONNECTION_SIGNAL)
                except Exception as exc:
                    # A diagnostic subscriber must not invalidate an AP poll.
                    _LOGGER.debug('SSH diagnostic notification failed: %s', type(exc).__name__)
