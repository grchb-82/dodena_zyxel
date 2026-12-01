"""Bounded PTR queries to an explicitly configured local resolver."""
import ipaddress
import logging

_LOGGER = logging.getLogger(__name__)


def local_ip(value):
    try:
        addr = ipaddress.ip_address(value)
        if addr.is_private and not (addr.is_unspecified or addr.is_loopback or addr.is_multicast or addr.is_link_local):
            return str(addr)
    except (ValueError, TypeError):
        pass
    return None


async def reverse_ptr(ip, server):
    import dns.asyncresolver
    import dns.exception
    import dns.reversename
    if not local_ip(ip) or not local_ip(server):
        return None
    resolver = dns.asyncresolver.Resolver(configure=False)
    resolver.nameservers = [server]
    resolver.timeout = 2
    resolver.lifetime = 3
    try:
        answer = await resolver.resolve(dns.reversename.from_address(ip), 'PTR', search=False)
        names = {str(record.target).rstrip('.') for record in answer}
        return next(iter(names)) if len(names) == 1 else None
    except (dns.exception.DNSException, OSError, ValueError) as exc:
        _LOGGER.debug("Preferred PTR query failed: %s", type(exc).__name__)
        return None
