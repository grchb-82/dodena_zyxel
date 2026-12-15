"""Bounded backoff and non-sensitive connection metrics."""
from datetime import datetime,timezone
from .const import DOMAIN

CONNECTION_SIGNAL = DOMAIN + '_connection'

class ConnectionMonitor:
    def __init__(self,interval):
        self.interval=interval
        self.failures=0
        self.consecutive=0
        self.recoveries=0
        self.last_success=None
        self.duration=None
        self.last_error=None
    def failure(self,error=None):
        self.last_error=error
        self.failures+=1
        self.consecutive+=1
        return min(300,self.interval*2**min(self.consecutive,5))
    def success(self,duration):
        if self.consecutive: self.recoveries+=1
        self.consecutive=0
        self.last_success=datetime.now(timezone.utc).isoformat()
        self.duration=round(duration,3)
        return self.interval
    def snapshot(self):
        return {k:getattr(self,k) for k in ('failures','consecutive','recoveries','last_success','duration','last_error')}
