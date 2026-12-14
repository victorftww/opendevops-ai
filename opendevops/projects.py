"""Explicit operator-owned project catalog and bounded HTTP health probes."""
import re
import http.client
import threading
import time
import urllib.request
import urllib.error
from urllib.parse import urlsplit

REPO = re.compile(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z')

def validate_projects(values, services):
    if not isinstance(values,list) or len(values)>12:
        raise ValueError('projects must be a list of up to 12 entries')
    out=[]; names=set(); total=0
    for p in values:
        if not isinstance(p,dict) or set(p)-{'name','services','repository','checks'}:
            raise ValueError('Invalid project fields')
        name=p.get('name'); units=p.get('services',[]); repo=p.get('repository',''); checks=p.get('checks',[])
        if not isinstance(name,str) or not 1<=len(name)<=80 or not name.isprintable() or name in names:
            raise ValueError('Invalid or duplicate project name')
        if not isinstance(units,list) or any(not isinstance(u,str) or u not in services for u in units):
            raise ValueError('Project services must be explicitly monitored system services')
        if not isinstance(repo,str) or (repo and (len(repo)>160 or not REPO.fullmatch(repo) or any(x in ('.','..') for x in repo.split('/')))):
            raise ValueError('repository must be GitHub owner/name')
        if not isinstance(checks,list): raise ValueError('checks must be a list')
        urls=[]; total+=len(checks)
        if total>8: raise ValueError('At most eight health checks total')
        for url in checks:
            if not isinstance(url,str) or len(url)>400 or not url.isascii() or any(ord(c)<33 for c in url): raise ValueError('Invalid health check URL')
            u=urlsplit(url)
            if u.scheme not in ('http','https') or not u.hostname or u.username is not None or u.password is not None or u.query or u.fragment or '\\' in url or '%' in u.netloc:
                raise ValueError('Health checks require HTTP(S) URLs without credentials, query or fragment')
            if u.port is not None and not 1<=u.port<=65535: raise ValueError('Invalid port')
            if url in urls: raise ValueError('Duplicate check URL')
            urls.append(url)
        names.add(name); out.append({'name':name,'services':list(dict.fromkeys(units)),'repository':repo,'checks':urls})
    return tuple(out)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl): return None

def probe(url):
    """HEAD only; no response body, proxy, redirects, cookies or credentials."""
    start=time.monotonic(); code=None
    try:
        req=urllib.request.Request(url,method='HEAD',headers={'User-Agent':'OpenDevOps-Health/0.3'})
        with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(req,timeout=3) as response:
            code=response.status
    except urllib.error.HTTPError as e:
        code=e.code; e.close()
    except (OSError,ValueError,http.client.HTTPException): pass
    return {'state':'ok' if code is not None and 200<=code<300 else 'failed','status':code,'latency_ms':round((time.monotonic()-start)*1000),'checked_at':int(time.time())}

class ProjectMonitor:
    def __init__(self,projects):
        self.projects=projects; self.results={}; self.lock=threading.Lock(); self.stop=threading.Event(); self.thread=None
        if any(p['checks'] for p in projects):
            self.thread=threading.Thread(target=self.loop,daemon=True,name='health-checks'); self.thread.start()
    def loop(self):
        while not self.stop.is_set():
            for p in self.projects:
                for url in p['checks']:
                    if self.stop.is_set(): return
                    result=probe(url)
                    with self.lock: self.results[url]=result
            self.stop.wait(60)
    def close(self):
        self.stop.set()
        if self.thread: self.thread.join(timeout=4)
    def status(self,snapshot):
        states={s['name']:s['state'] for s in snapshot['services'] if s['scope']=='system'}
        with self.lock:
            return {'projects':[{'name':p['name'],'repository':p['repository'],'services':[{'name':u,'state':states.get(u,'unknown')} for u in p['services']], 'checks':[{'url':url,**self.results.get(url,{'state':'pending','status':None,'latency_ms':None,'checked_at':None})} for url in p['checks']]} for p in self.projects]}
