"""Bounded local history; no credentials, logs, or command lines stored."""
import contextlib
import json
import os
import sqlite3
import threading
import time
from pathlib import Path
from . import collectors

WINDOWS = {'1h':3600,'6h':21600,'12h':43200,'24h':86400,'7d':604800,'30d':2592000}
INTERVAL = 30
RETENTION = WINDOWS['30d']

class History:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        os.close(fd)
        os.chmod(self.path, 0o600)
        with self.connect() as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.executescript('''CREATE TABLE IF NOT EXISTS samples (
                ts INTEGER PRIMARY KEY, cpu REAL, ram REAL, disk REAL,
                rx REAL, tx REAL);
                CREATE TABLE IF NOT EXISTS events (
                ts INTEGER PRIMARY KEY, findings TEXT NOT NULL);''')
        self.last_prune = 0
        self.previous_alerts = None

    @contextlib.contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=3)
        try:
            with db:
                yield db
        finally:
            db.close()

    def record(self, ts, metrics, network, findings):
        alerts = sorted(({'level': f['level'], 'message': f['message']} for f in findings if f['level'] != 'ok'), key=lambda x:(x['level'],x['message']))
        # Write a new event only when the alert set changes; include recovery.
        # Metric values vary, so normalize threshold messages to stable categories.
        keys = tuple((a['level'], a['message'].split(':',1)[0] if a['message'].startswith(('CPU:', 'Memory:', 'Root disk:')) else a['message']) for a in alerts)
        with self.connect() as db:
            db.execute('INSERT OR REPLACE INTO samples VALUES (?,?,?,?,?,?)', (ts,metrics.get('cpu_percent'),metrics.get('memory_percent'),metrics.get('disk_percent'),network.get('rx_bps'),network.get('tx_bps')))
            if self.previous_alerts != keys and (alerts or self.previous_alerts):
                db.execute('INSERT OR REPLACE INTO events VALUES (?,?)',(ts,json.dumps(alerts,ensure_ascii=False)))
            if ts-self.last_prune >= 3600:
                for table in ('samples','events'):
                    db.execute(f'DELETE FROM {table} WHERE ts < ?', (ts-RETENTION,))
                self.last_prune = ts
        self.previous_alerts = keys

    def query(self, window, now=None):
        if window not in WINDOWS: raise ValueError('Invalid history range')
        now = int(time.time() if now is None else now)
        start = now-WINDOWS[window]
        bucket = max(INTERVAL, (WINDOWS[window]+598)//599)
        with self.connect() as db:
            rows = db.execute('''SELECT (ts-?)/? AS bucket, MIN(ts), AVG(cpu), AVG(ram), AVG(disk), AVG(rx), AVG(tx), COUNT(*)
                FROM samples WHERE ts >= ? AND ts <= ? GROUP BY bucket ORDER BY bucket''',(start,bucket,start,now)).fetchall()
        return {'range':window,'start':start,'end':now,'interval':INTERVAL,'bucket_seconds':bucket,'samples':[dict(zip(('bucket','ts','cpu','ram','disk','rx_bps','tx_bps','count'),r)) for r in rows]}

    def events(self, now=None):
        now=int(time.time() if now is None else now)
        with self.connect() as db:
            rows=db.execute('SELECT ts,findings FROM events WHERE ts >= ? AND ts <= ? ORDER BY ts DESC LIMIT 100',(now-RETENTION,now)).fetchall()
        return {'events':[{'ts':ts,'findings':json.loads(f)} for ts,f in rows]}

class Sampler:
    def __init__(self, state, history):
        self.state=state; self.history=history
        self.stop=threading.Event(); self.lock=threading.Lock()
        self.network={'rx_bps':None,'tx_bps':None,'interfaces':0}
        self.processes=[]; self.error=''; self.sampled_at=None
        self.thread=threading.Thread(target=self.loop, name='history-sampler',daemon=True)

    def start(self): self.thread.start()
    def close(self):
        self.stop.set(); self.thread.join(timeout=35)

    def loop(self):
        last=collectors.network_counters(); last_time=time.monotonic()
        while not self.stop.is_set():
            try:
                snapshot=self.state.snapshot()
                counters=collectors.network_counters(); now=time.monotonic()
                network=collectors.network_rates(last,counters,now-last_time)
                last,last_time=counters,now
                processes=collectors.top_processes()
                ts=int(time.time())
                self.history.record(ts,snapshot['metrics'],network,snapshot['findings'])
                with self.lock:
                    self.network=network; self.processes=processes; self.sampled_at=ts; self.error=''
            except Exception:
                with self.lock: self.error='Sampling failed; inspect local configuration and permissions'
            self.stop.wait(INTERVAL)

    def status(self):
        with self.lock:
            return {'enabled':True,'network':self.network,'processes':self.processes,'error':self.error,'sampled_at':self.sampled_at,'interval':INTERVAL}
