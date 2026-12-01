def specs():
    rows=[('cpu','CPU','%','cpu-64-bit'),('cpu_1','CPU 1 min','%','cpu-64-bit'),('cpu_5','CPU 5 min','%','cpu-64-bit'),('ram','RAM','%','memory'),('ram_size','RAM total','MB','memory'),('uptime','Uptime','s','timer-outline'),('firmware','Firmware',None,'chip'),('power','Power mode',None,'power-plug')]
    for slot in (1,2):
        for k,n,u,i in [('clients','Clients',None,'account-group'),('channel','Channel',None,'wifi'),('width','Channel width','MHz','wifi'),('load','Channel utilization','%','wifi'),('power','TX power',None,'signal'),('rx_bytes','RX bytes','B','download'),('tx_bytes','TX bytes','B','upload'),('rx_packets','RX packets',None,'download'),('tx_packets','TX packets',None,'upload'),('retry','Retries',None,'repeat'),('fcs','FCS errors',None,'alert-circle-outline'),('rx_rate','RX rate','Mbit/s','download'),('tx_rate','TX rate','Mbit/s','upload')]: rows.append((f'w{slot}_{k}',f'{"2.4" if slot==1 else "5"} GHz {n}',u,i))
    for k,n,u,i in [('speed','Speed','Mbit/s','ethernet'),('duplex','Duplex',None,'ethernet'),('rx_bytes','RX bytes','B','download'),('tx_bytes','TX bytes','B','upload'),('rx_packets','RX packets',None,'download'),('tx_packets','TX packets',None,'upload'),('rx_rate','RX rate','Mbit/s','download'),('tx_rate','TX rate','Mbit/s','upload'),('rx_bcast','RX broadcast',None,'network'),('tx_bcast','TX broadcast',None,'network'),('collisions','Collisions',None,'alert-circle-outline'),('uptime','Uptime','s','timer-outline'),('pvid','PVID',None,'lan')]: rows.append(('eth_'+k,'Ethernet '+n,u,i))
    return rows

from .client_history import SPECS as HISTORY_SPECS
from .wifi_quality import SPECS as QUALITY_SPECS
from .roaming_history import SPECS as ROAM_SPECS

NETWORK_SPECS=[('aps','Access Points',None,'router'),('online','Access Points online',None,'lan-connect'),('offline','Access Points offline',None,'lan-disconnect'),('clients','WLAN Clients',None,'account-group'),('band24','Clients 2.4 GHz',None,'wifi'),('band5','Clients 5 GHz',None,'wifi'),('ssids','SSIDs',None,'wifi'),('rx','Ethernet RX total','Mbit/s','download'),('tx','Ethernet TX total','Mbit/s','upload'),('roaming','Roaming since startup',None,'swap-horizontal')] + HISTORY_SPECS + QUALITY_SPECS + ROAM_SPECS
