import hmac
import json
import os
import re
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from . import collectors, diagnostics, github_info
from .history import History, Sampler
from .projects import ProjectMonitor

STATIC = Path(__file__).parent / 'static'
STATIC_FILES = {'/': ('index.html','text/html; charset=utf-8'), '/app.js': ('app.js','application/javascript; charset=utf-8'), '/style.css': ('style.css','text/css; charset=utf-8')}

class State:
    def __init__(self, config):
        self.config=config; self.lock=threading.Lock(); self.cached=None; self.cached_at=0
        self.action_lock=threading.Lock(); self.last_action={}; self.last_ai=0; self.last_github=0
    def snapshot(self):
        with self.lock:
            if self.cached is None or time.monotonic()-self.cached_at>=5:
                self.cached=diagnostics.snapshot(self.config); self.cached_at=time.monotonic()
            return self.cached
    def audit(self, **event):
        path=self.config.audit_path; path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_APPEND|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'a',encoding='utf-8') as f:
            f.write(json.dumps({'time':datetime.now(timezone.utc).isoformat(),**event})+'\n')
    def restart(self, unit):
        if not self.config.token or unit not in self.config.action_services:
            raise ValueError('Restart is not authorized for this service')
        with self.action_lock:
            if unit in self.last_action and time.monotonic()-self.last_action[unit]<30:
                raise ValueError('Wait 30 seconds before restarting this service again')
            self.audit(action='restart', unit=unit, phase='requested')
            self.last_action[unit]=time.monotonic()
            rc,_,_=collectors.run(['systemctl','--user','restart','--',unit],timeout=15)
            self.audit(action='restart',unit=unit,phase='completed',ok=rc==0)
            with self.lock: self.cached=None
            return {'ok':rc==0,'message':'Restart completed' if rc==0 else 'Restart failed; inspect the local journal'}
    def ai(self, language):
        if not self.config.ai_key or not self.config.ai_model or not self.config.token:
            raise ValueError('AI requires a configured model, API key and access token')
        with self.action_lock:
            if self.last_ai and time.monotonic()-self.last_ai<30:
                raise ValueError('Wait 30 seconds before requesting AI again')
            self.last_ai=time.monotonic()
        self.audit(action='ai_diagnosis',phase='requested',model=self.config.ai_model)
        return diagnostics.ai_diagnose(self.config,self.snapshot(),language)

class Handler(BaseHTTPRequestHandler):
    server_version='OpenDevOps/0.4'
    sys_version=''
    def setup(self):
        super().setup(); self.connection.settimeout(10)
    def log_message(self, fmt, *args):
        # Avoid recording query strings or credentials.
        return
    def send(self,status,data,mime='application/json; charset=utf-8'):
        if not isinstance(data,bytes): data=json.dumps(data,ensure_ascii=False,allow_nan=False).encode()
        self.send_response(status); self.send_header('Content-Type',mime); self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','DENY'); self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        self.end_headers()
        if self.command == 'HEAD': return
        try: self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError): pass
    def error(self,status,message): self.send(status,{'error':message})
    def check_host(self, navigation=False):
        port=self.server.server_port
        valid={f'127.0.0.1:{port}',f'localhost:{port}'}
        if self.headers.get('Host','') not in valid:
            self.error(403,'Use the dashboard via localhost and the configured port'); return False
        origin=self.headers.get('Origin')
        if origin and origin not in {'http://'+h for h in valid}:
            self.error(403,'Origin rejected'); return False
        if self.headers.get('Sec-Fetch-Site')=='cross-site' and not (navigation and self.headers.get('Sec-Fetch-Mode')=='navigate' and self.headers.get('Sec-Fetch-Dest')=='document'):
            self.error(403,'Cross-site request rejected'); return False
        return True
    def authorized(self, write=False):
        token=self.server.state.config.token
        if write and not token:
            self.error(403,'Configure an access token to enable write operations'); return False
        supplied=self.headers.get('Authorization','')
        if not token or not hmac.compare_digest(supplied.encode(),('Bearer '+token).encode()):
            self.error(401,'Access token required'); return False
        return True
    def do_HEAD(self):
        # HEAD is supported only for static resources; never run API collectors.
        path=urlsplit(self.path).path
        if not self.check_host(): return
        if path not in STATIC_FILES:
            if path.startswith('/api/') and not self.authorized(): return
            self.error(405 if path.startswith('/api/') else 404,'HEAD not supported for this resource'); return
        file,mime=STATIC_FILES[path]
        self.send(200,(STATIC/file).read_bytes(),mime)
    def do_GET(self):
        url=urlsplit(self.path); path=url.path; state=self.server.state
        if not self.check_host(navigation=path=='/'): return
        if path in STATIC_FILES:
            file,mime=STATIC_FILES[path]; self.send(200,(STATIC/file).read_bytes(),mime); return
        if not path.startswith('/api/'): self.error(404,'Not found'); return
        if not self.authorized(): return
        try:
            if path=='/api/snapshot': self.send(200,state.snapshot())
            elif path=='/api/projects': self.send(200,{**self.server.projects.status(state.snapshot()),'github_enabled':state.config.github_enabled})
            elif path=='/api/self':
                fields=dict(line.split(':',1) for line in Path('/proc/self/status').read_text().splitlines() if ':' in line)
                rss=int(fields['VmRSS'].split()[0])*1024
                peak=max(rss,int(fields['VmHWM'].split()[0])*1024)
                self.send(200,{'rss_bytes':rss,'peak_rss_bytes':peak,'cpu_seconds':time.process_time(),'uptime_seconds':time.monotonic()-self.server.started})
            elif path=='/api/telemetry': self.send(200,self.server.sampler.status() if self.server.sampler else {'enabled':False})
            elif path in ('/api/history','/api/events'):
                if not self.server.sampler: self.error(503,'History disabled'); return
                q=parse_qs(url.query)
                self.send(200,self.server.sampler.history.query(q.get('range',['1h'])[0]) if path=='/api/history' else self.server.sampler.history.events())
            elif path=='/api/prompt': self.send(200,{'text':diagnostics.prompt(state.snapshot())})
            elif path=='/api/logs':
                q=parse_qs(url.query); self.send(200,collectors.logs(state.config,q.get('unit',[''])[0],q.get('scope',[''])[0]))
            else: self.error(404,'Not found')
        except ValueError as e: self.error(400,str(e))
        except Exception: self.error(500,'Collector failed; inspect the server locally')
    def do_POST(self):
        if not self.check_host() or not self.authorized(write=True): return
        if self.headers.get('X-OpenDevOps-Request')!='1' or self.headers.get_content_type()!='application/json':
            self.error(403,'Explicit JSON request required'); return
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=4096: raise ValueError('Invalid body length')
            data=json.loads(self.rfile.read(length))
            if not isinstance(data,dict): raise ValueError('Expected JSON object')
            state=self.server.state
            if self.path=='/api/restart':
                if set(data)!={'unit','confirm'} or data['confirm'] is not True or not isinstance(data['unit'],str): raise ValueError('Explicit confirmation required')
                self.send(200,state.restart(data['unit']))
            elif self.path=='/api/github':
                if set(data)!={'repository','consent'} or data['consent'] is not True or not isinstance(data['repository'],str): raise ValueError('Explicit consent required')
                repo=data['repository']
                if not state.config.github_enabled or repo not in {p['repository'] for p in state.config.projects if p['repository']}: raise ValueError('GitHub repository is not enabled or configured')
                with state.action_lock:
                    now=time.monotonic()
                    if state.last_github and now-state.last_github<30: raise ValueError('Wait 30 seconds between GitHub requests')
                    state.last_github=now
                self.send(200,github_info.fetch_repository(repo,state.config.github_token))
            elif self.path=='/api/ai':
                if set(data)!={'language','consent'} or data['consent'] is not True or data['language'] not in ('pt','en'): raise ValueError('Explicit consent required')
                self.send(200,state.ai(data['language']))
            else: self.error(404,'Not found')
        except (ValueError,TypeError) as e: self.error(400,str(e))
        except RuntimeError as e: self.error(502,str(e))
        except Exception: self.error(500,'Operation failed; check the local audit and service logs')

class Server(ThreadingHTTPServer):
    daemon_threads=True
    MAX_CONNECTIONS=16
    def __init__(self,port,config,history_path=None):
        if not isinstance(config.token,str) or len(config.token)<24 or not re.fullmatch(r'[A-Za-z0-9._~-]+',config.token):
            raise ValueError('OPENDEVOPS_TOKEN must be at least 24 URL-safe ASCII characters')
        self.connection_slots=threading.BoundedSemaphore(self.MAX_CONNECTIONS)
        self.state=State(config); self.sampler=None
        super().__init__(('127.0.0.1',port),Handler)
        self.started=time.monotonic(); self.projects=ProjectMonitor(config.projects)
        if history_path is not None:
            try:
                self.sampler=Sampler(self.state,History(history_path)); self.sampler.start()
            except Exception:
                self.projects.close(); super().server_close(); raise
    def process_request(self, request, client_address):
        # Acquire before spawning a worker, so slow clients cannot create unbounded threads.
        if not self.connection_slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.connection_slots.release()
            raise
    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.connection_slots.release()
    def server_close(self):
        self.projects.close()
        if self.sampler: self.sampler.close()
        super().server_close()
