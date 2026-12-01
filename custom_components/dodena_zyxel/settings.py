"""Validated polling and network settings; defaults preserve 0.1.9."""
AP_FIELDS={'poll_seconds':(30,15,120),'system_seconds':(60,30,3600),'ntp_seconds':(3600,300,86400)}
CENTRAL_FIELDS={'away_seconds':(120,30,3600),'weak_dbm':(-75,-110,-40),'weak_seconds':(300,60,86400),'roaming_days':(30,1,365),'roaming_limit':(1000,100,10000),'dns_cache_seconds':(86400,300,604800),'dns_retry_seconds':(300,60,3600)}

CENTRAL_FLAGS={"auto_enable_trackers":True,"dns_lookup":True,"new_client_events":True,"dns_filter_generic":True,"client_traffic":True}

def values(options, fields):
    result={}
    for key,(default,low,high) in fields.items():
        value=options.get(key,default)
        result[key]=value if type(value) is int and low<=value<=high else default
    if fields is CENTRAL_FIELDS:
        for key,default in CENTRAL_FLAGS.items():
            value=options.get(key,default)
            result[key]=value if type(value) is bool else default
        from .dns_resolver import local_ip
        result["dns_server"]=local_ip(options.get("dns_server")) or ""
    return result

def fresh_limit(ap):
    return max(90, 3*getattr(ap,'poll_seconds',30))
