import unittest
import test_core as core
from dodena_zyxel.formatters import format_duration, format_value


class FormatterTest(unittest.TestCase):
    def test_durations(self):
        cases = {0:'0sek',5:'5sek',59:'59sek',60:'1min',61:'1min1sek',
                 1440:'24min',3599:'59min59sek',3600:'1h',3661:'1h1min',
                 6360:'1h46min',86399:'23h59min',86400:'1d',106200:'1d5h30min',
                 604799:'6d23h59min',604800:'1w',608399:'1w',608400:'1w1h',
                 4*604800+5*86400+14*3600+56*60:'4w5d14h',
                 365*86400-1:'52w23h',365*86400:'1y',
                 (365+12*7+3)*86400:'1y12w3d'}
        for n, expected in cases.items():
            with self.subTest(n=n):
                self.assertEqual(format_duration(n),expected)
    def test_bytes(self):
        cases={0:'0 B',512:'512 B',999:'999 B',1000:'1 kB',1536:'1,54 kB',
               999999:'1 MB',2500000:'2,5 MB',1623117792:'1,62 GB',
               389732791213:'389,73 GB',2450000000000:'2,45 TB',10**15:'1 PB',10**18:'1 EB'}
        for n, expected in cases.items():
            with self.subTest(n=n): self.assertEqual(format_value(n,'B'),expected)
        self.assertEqual(format_value(256,'MB'),'256 MB')
        self.assertEqual(format_value(1024,'MB'),'1,02 GB')
    def test_rates(self):
        cases={0:'0 bit/s',0.0005:'500 bit/s',0.001:'1 kbit/s',0.01:'10 kbit/s',
               0.81:'810 kbit/s',0.999999:'1 Mbit/s',2.13816:'2,14 Mbit/s',1000:'1 Gbit/s',
               0.000000001:'<0,01 bit/s',1000000:'1 Tbit/s'}
        for n, expected in cases.items():
            with self.subTest(n=n): self.assertEqual(format_value(n,'Mbit/s'),expected)
        self.assertEqual(format_value(2.13816,'Mbit/s','.'),'2.14 Mbit/s')
    def test_invalid(self):
        for val in (None,True,-1,'bad','NaN','Infinity',float('inf')):
            for unit in ('s','B','MB','Mbit/s'):
                with self.subTest(val=val,unit=unit): self.assertIsNone(format_value(val,unit))
