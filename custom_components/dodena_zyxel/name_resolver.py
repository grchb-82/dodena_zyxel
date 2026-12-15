"""Resolve client labels without changing MAC identity or user overrides."""
import asyncio
import ipaddress
import logging
import re
import socket
import time
from datetime import datetime, timezone
from .const import DOMAIN
from .dns_resolver import reverse_ptr, local_ip
from .name_cache import NameCache
from .registry_access import device_entries, pairs

_LOGGER = logging.getLogger(__name__)


def mac_key(value):
    if not isinstance(value, str):
        return None
    value = value.lower().removeprefix('client_').replace(':', '').replace('-', '')
    return ':'.join(value[i:i+2] for i in range(0, 12, 2)) if re.fullmatch('[0-9a-f]{12}', value) else None


def clean(value, filter_generic=True):
    if not isinstance(value, str):
        return None
    value = value.strip()
    # HA-generated friendly names can include the central device prefix.
    generated = re.sub(r'^(?:device_tracker[.]|dodena[ _-]+zyxel[ _–—-]*(?:zentrale|netzwerk)?[ _–—-]*|(?:wlan|client|device|pc|host)[ _-]+)+', '', value, flags=re.I)
    generated = re.sub(r'[_-]\d+$', '', generated) if not mac_key(generated) and re.fullmatch(r'(?:[0-9a-f]{2}[:_-]){5}[0-9a-f]{2}[_-]\d+', generated, re.I) else generated
    if not value or value.lower() in {'unknown', 'n/a', '-', 'none', 'wlan client'} or mac_key(generated.split('.', 1)[0].replace('_', ':')):
        return None
    if filter_generic and re.fullmatch(r'(?:wlan|eth|lwip|lo|enp|ens)\d*|localhost|unknown|android|device|client', value.split('.')[0], re.I):
        return None
    if any(ord(c) < 32 for c in value):
        return None
    try:
        ipaddress.ip_address(value)
        return None
    except ValueError:
        return value[:128]


def label(hub, mac):
    return getattr(hub, 'names', {}).get(mac, mac)


class RegistryNames(dict):
    def __init__(self):
        super().__init__()
        self.sources = {}


def registry_names(hass):
    from homeassistant.helpers import device_registry as dr, entity_registry as er
    devices = dr.async_get(hass)
    entities = er.async_get(hass)
    owned = {e.entry_id for e in hass.config_entries.async_entries(DOMAIN)}
    choices = {}
    def offer(mac, priority, value):
        name = clean(value, filter_generic=priority >= 2)
        if mac and name:
            choices.setdefault(mac, []).append((priority, name))
    for d in device_entries(devices):
        macs = {mac_key(v) for k,v in pairs(d.connections) if k == 'mac'}
        macs.update(mac_key(v) for k,v in pairs(d.identifiers) if k == DOMAIN)
        macs.discard(None)
        if len(macs) != 1:
            continue
        mac = next(iter(macs))
        offer(mac, 0, getattr(d, 'name_by_user', None))
        # Do not recycle our own generated names as authoritative sources.
        owner = getattr(d, 'config_entry_id', None)
        legacy_owned = owner is None and bool(set(getattr(d, 'config_entries', ()) or ()) & owned)
        if owner not in owned and not legacy_owned and not any(k == DOMAIN for k, _ in pairs(d.identifiers)):
            offer(mac, 2, getattr(d, 'name', None))
    for e in entities.entities.values():
        if not e.entity_id.startswith('device_tracker.'):
            continue
        mac = mac_key(e.unique_id)
        if not mac:
            continue
        offer(mac, 1, getattr(e, 'name', None))
        if e.platform != DOMAIN:
            offer(mac, 3, getattr(e, 'original_name', None))
    result = RegistryNames()
    for mac, candidates in choices.items():
        priority = min(p for p,_ in candidates)
        names = {n for p,n in candidates if p == priority}
        if len(names) == 1:
            result[mac] = names.pop()
            result.sources[mac] = ('manual_device', 'manual_tracker', 'registry_device', 'registry_tracker')[priority]
    return result


def lookup(ip):
    try:
        return socket.gethostbyaddr(ip)[0].rstrip('.')
    except (OSError, ValueError) as exc:
        _LOGGER.debug("System reverse DNS failed: %s", type(exc).__name__)
        return None


class NameResolver:
    def __init__(self):
        self.cache = {}
        self.task = None
        self.saved = NameCache()
        self.config = None
        self.results = {}
        self.details = {}
        self.last_lookup = None
        self.manual_running = False
        self.registry_ok = None
        self.registry_cache = RegistryNames()

    async def load(self, hass):
        try:
            await self.saved.load(hass, clean, mac_key)
        except Exception:
            self.saved.store = None
            _LOGGER.warning("Could not load DNS name cache; continuing without persistence")

    async def close(self):
        self.stop()
        if self.task:
            await asyncio.gather(self.task, return_exceptions=True)
        self.task = None
        self.cache.clear()
        self.results.clear()
        self.details.clear()
        self.last_lookup = None
        self.config = None
        self.registry_ok = None
        self.registry_cache = RegistryNames()
        try:
            await self.saved.close()
        except Exception:
            _LOGGER.warning("Could not save DNS name cache")

    def refresh(self, hass, hub, *, schedule=True):
        settings = getattr(hub, 'settings', {})
        enabled = settings.get('dns_lookup', True)
        config = (settings.get('dns_server', ''), settings.get('dns_cache_seconds', 86400),
                  settings.get('dns_retry_seconds', 300), settings.get('dns_filter_generic', True))
        if config != self.config or not enabled:
            self.stop()
            self.cache.clear()
            self.results.clear()
            self.config = config
        try:
            known = registry_names(hass)
            self.registry_cache = known
            self.registry_ok = True
        except Exception as exc:
            # A registry failure must not disable the DNS path for every client.
            if self.registry_ok is not False:
                _LOGGER.warning('WLAN registry name lookup failed (%s); using cached sources and DNS', type(exc).__name__)
            self.registry_ok = False
            known = self.registry_cache
        now = time.monotonic()
        pending = []
        names = {}
        details = {}
        active = set()
        for mac, client in hub.clients.items():
            station = client.get('station', {})
            ip = local_ip(station.get('IPv4'))
            observed = bool(client.get('observed')) and client.get('state', True) is True
            name = known.get(mac)
            source = getattr(known, 'sources', {}).get(mac, 'registry') if name else None
            if not name:
                name = clean(station.get('Hostname'), config[3]) or clean(station.get('Host name'), config[3])
                source = 'ap_hostname' if name else None
            key = (mac, ip)
            active.add(key)
            cached = self.cache.get(key)
            result = self.results.get(key, {})
            if enabled and ip and observed:
                self.saved.remember(mac, ip)
            status = 'disabled' if not enabled else 'not_observed' if not observed else 'no_ip' if not ip else 'not_needed' if name else result.get('dns_status', 'not_attempted')
            if enabled and not name:
                if cached and cached[1]:
                    name = cached[1]
                    source = result.get('source', 'cached_dns')
                if not name:
                    # A last-known address is for display only, never a DNS target.
                    saved_ip = ip or (self.saved.last_ip(mac) if not observed else None)
                    name = clean(self.saved.get(mac, saved_ip), config[3])
                    source = 'cached_dns' if name else None
                if ip and observed and (not cached or cached[0] <= now):
                    pending.append(key)
                    status = 'pending'
            names[mac] = name or mac
            details[mac] = {'name_source': source or 'mac', 'dns_status': status,
                            'last_name_lookup': result.get('last_name_lookup'),
                            'dns_error': result.get('dns_error'),
                            'last_known_ip': ip or self.saved.last_ip(mac)}
        hub.names = names
        self.details = details
        self.cache = {k:v for k,v in self.cache.items() if k in active}
        self.results = {k:v for k,v in self.results.items() if k in active}
        if schedule and enabled and pending and not self.manual_running and (self.task is None or self.task.done()):
            self.task = hass.async_create_task(self._run(hass, hub, pending[:32], config))
        return pending

    def publish(self, hass, hub):
        """Publish names only, without re-running presence or history processing."""
        if not getattr(hub, 'registry_ready', False):
            return
        from .client_devices import reconcile
        from homeassistant.helpers.dispatcher import async_dispatcher_send
        try:
            reconcile(hass, hub)
        except Exception:
            _LOGGER.exception('WLAN name registry synchronization failed')
        from .client_discovery import refresh_names
        refresh_names(hub)
        async_dispatcher_send(hass, DOMAIN + '_clients')

    async def _run(self, hass, hub, pending, config):
        await self.resolve(hass, pending, config, hub=hub)
        if getattr(hub, 'registry_ready', False):
            self.refresh(hass, hub, schedule=False)
            self.publish(hass, hub)

    async def force_refresh(self, hass, hub):
        """Bypass DNS cache for all currently observed eligible clients."""
        if self.manual_running or not getattr(hub, 'registry_ready', False):
            return
        self.manual_running = True
        try:
            self.stop()
            if self.task:
                await asyncio.gather(self.task, return_exceptions=True)
            if not hub.registry_ready:
                return
            self.cache.clear()
            pending = self.refresh(hass, hub, schedule=False)
            self.publish(hass, hub)
            if pending and getattr(hub, 'settings', {}).get('dns_lookup', True):
                self.task = hass.async_create_task(self._run(hass, hub, pending, self.config))
                await self.task
        finally:
            self.manual_running = False

    async def resolve(self, hass, pending, config=None, *, hub=None):
        server, ttl, retry, filter_generic = config or ('', 86400, 300, True)
        async def one(ip):
            error = None
            if server:
                try:
                    name = clean(await reverse_ptr(ip, server), filter_generic)
                    if name:
                        return name, 'router_dns', None
                    error = 'router_no_usable_ptr'
                except Exception as exc:
                    error = 'router_' + type(exc).__name__
                    _LOGGER.debug('Preferred reverse DNS failed: %s', type(exc).__name__)
            try:
                name = clean(await asyncio.wait_for(hass.async_add_executor_job(lookup, ip), 5), filter_generic)
                if name:
                    return name, 'system_dns', None
                return None, None, (error + '; ' if error else '') + 'system_no_usable_name'
            except Exception as exc:
                return None, None, (error + '; ' if error else '') + 'system_' + type(exc).__name__
        for i in range(0, len(pending), 4):
            batch = pending[i:i+4]
            values = await asyncio.gather(*(one(ip) for _,ip in batch))
            for key, (name, source, error) in zip(batch, values):
                mac, ip = key
                if hub is not None:
                    client = hub.clients.get(mac, {})
                    if not client.get('observed') or client.get('state', True) is not True or local_ip(client.get('station', {}).get('IPv4')) != ip:
                        continue
                if name:
                    self.saved.put(mac, ip, name)
                self.cache[key] = (time.monotonic() + (ttl if name else retry), name)
                self.last_lookup = datetime.now(timezone.utc).isoformat()
                self.results[key] = {'dns_status':'success' if name else 'failed', 'source':source,
                                     'last_name_lookup':self.last_lookup, 'dns_error':error}
                if error:
                    _LOGGER.debug('WLAN reverse DNS: %s', error)

    def stop(self):
        if self.task and not self.task.done():
            self.task.cancel()
