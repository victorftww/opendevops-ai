import tempfile
import time
import unittest
from pathlib import Path
from opendevops.history import History, RETENTION
from opendevops.collectors import network_rates, top_processes
from opendevops.server import Server
from opendevops.config import Config
import http.client
import json
import threading

class HistoryTests(unittest.TestCase):
    def test_retention_and_aggregation(self):
        with tempfile.TemporaryDirectory() as d:
            h=History(Path(d)/'history.sqlite3'); now=int(time.time())
            m={'cpu_percent':20,'memory_percent':40,'disk_percent':50}
            h.record(now-RETENTION-100,m,{},[])
            h.record(now-60,m,{},[]); h.record(now-30,m,{},[]); h.record(now,m,{},[])
            self.assertEqual(sum(x['count'] for x in h.query('1h',now)['samples']),3)
            self.assertEqual(sum(x['count'] for x in h.query('30d',now)['samples']),3)
            with h.connect() as db: self.assertEqual(db.execute('select count(*) from samples').fetchone()[0],3)
            self.assertEqual(h.path.stat().st_mode & 0o777,0o600)
            with self.assertRaises(ValueError): h.query('1h;DROP TABLE samples')
    def test_alert_transition_and_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            h=History(Path(d)/'history.sqlite3'); now=int(time.time()); m={}
            for i,v in enumerate([80,81,82]): h.record(now-120+i*30,m,{},[{'level':'warning','message':f'CPU: {v}% — investigate sustained utilization'}])
            h.record(now-30,m,{},[])
            events=h.events(now)['events']; self.assertEqual(len(events),2); self.assertEqual(events[0]['findings'],[])
    def test_network_rates(self):
        self.assertEqual(network_rates({'eth0':(10,20)},{'eth0':(110,220)},10)['rx_bps'],10)
        self.assertIsNone(network_rates({'eth0':(100,200)},{'eth0':(10,20)},10)['rx_bps'])
        self.assertIsNone(network_rates({}, {'eth0':(10,20)},10)['rx_bps'])
    def test_processes_bounded(self):
        rows=top_processes(); self.assertLessEqual(len(rows),20)
        self.assertTrue(all(set(r)=={'pid','name','cpu_percent','rss_bytes'} for r in rows))
    def test_live_sampler_auth_and_endpoints(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'history.sqlite3'; token='x'*32
            with Server(0,Config(token=token),path) as server:
                t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
                def get(url,auth=True):
                    c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=10)
                    try:
                        c.request('GET',url,headers={'Authorization':'Bearer '+token} if auth else {});r=c.getresponse();return r.status,json.loads(r.read())
                    finally:c.close()
                try:
                    for _ in range(50):
                        if server.sampler.status()['sampled_at']:break
                        time.sleep(.1)
                    self.assertTrue(server.sampler.status()['sampled_at'])
                    for endpoint in ['/api/history','/api/telemetry','/api/events']:
                        self.assertEqual(get(endpoint,False)[0],401);self.assertEqual(get(endpoint)[0],200)
                    self.assertEqual(get('/api/history?range=bad')[0],400)
                    self.assertGreater(len(get('/api/history')[1]['samples']),0)
                finally:server.shutdown();t.join()
