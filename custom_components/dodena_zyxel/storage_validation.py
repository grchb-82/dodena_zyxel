"""Check stored history before modifying it; never reset malformed loaded data silently."""
from datetime import datetime


def timestamp(value, nullable=False):
    if value is None and nullable:
        return True
    if not isinstance(value,str):
        return False
    try:
        return datetime.fromisoformat(value).tzinfo is not None
    except (ValueError,OverflowError):
        return False


def inventory(data):
    if data is None:
        return {}, False
    if not isinstance(data,dict):
        raise ValueError('Invalid DODENA client history; restore a backup')
    records=data.get('records',{})
    baseline=data.get('baseline',False)
    if not isinstance(records,dict) or type(baseline) is not bool:
        raise ValueError('Invalid DODENA client history; restore a backup')
    for mac,record in records.items():
        if (not isinstance(mac,str) or not isinstance(record,dict)
                or not {'known','first_seen','last_seen'} <= record.keys()
                or type(record.get('known')) is not bool
                or not timestamp(record.get('first_seen'),True)
                or not timestamp(record.get('last_seen'),True)):
            raise ValueError('Invalid DODENA client history record; restore a backup')
    return records,baseline


def roaming(data):
    if data is None:
        return [], None
    if not isinstance(data,dict):
        raise ValueError('Invalid DODENA roaming history; restore a backup')
    events=data.get('events',[])
    truncated=data.get('truncated_at')
    if not isinstance(events,list) or not timestamp(truncated,True):
        raise ValueError('Invalid DODENA roaming history; restore a backup')
    for event in events:
        if (not isinstance(event,dict) or not timestamp(event.get('time'))
                or not isinstance(event.get('mac'),str)
                or not isinstance(event.get('from_ap'),str)
                or not isinstance(event.get('to_ap'),str)):
            raise ValueError('Invalid DODENA roaming history event; restore a backup')
    return events,truncated
