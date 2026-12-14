import http.client
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from opendevops.projects import validate_projects, probe, ProjectMonitor
from opendevops.config import Config
from opendevops.server import Server

class ProbeHandler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_HEAD(self):
        self.server.paths.append(self.path)
        self.send_response(302 if self.path=='/redirect' else 503 if self.path=='/fail' else 200)
        if self.path=='/redirect': self.send_header('Location','/secret')
        self.end_headers()

class ProjectTests(unittest.TestCase):
    def test_config_validation(self):
        p={'name':'Example','services':['demo.service'],'repository':'example/demo','checks':['http://127.0.0.1:8000/health']}
        self.assertEqual(validate_projects([p],('demo.service',))[0]['repository'],'example/demo')
        for invalid in [{'services':['not-listed.service']},{'repository':'https://example.com'},{'checks':['http://user:secret@localhost/']},{'checks':['http://localhost/?secret=1']},{'checks':['file:///etc/passwd']},{'checks':['http://localhost/']*9}]:
            with self.subTest(invalid=invalid),self.assertRaises(ValueError): validate_projects([{**p,**invalid}],('demo.service',))
    def test_probe_and_no_redirect(self):
        with ThreadingHTTPServer(('127.0.0.1',0),ProbeHandler) as server:
            server.paths=[]; thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                base=f'http://127.0.0.1:{server.server_port}'
                self.assertEqual(probe(base+'/ok')['state'],'ok')
                self.assertEqual(probe(base+'/redirect')['status'],302)
                self.assertEqual(probe(base+'/fail')['state'],'failed')
                self.assertEqual(server.paths,['/ok','/redirect','/fail'])
            finally:server.shutdown();thread.join()
    def test_project_status(self):
        projects=validate_projects([{'name':'Example','services':['demo.service']}],('demo.service',))
        monitor=ProjectMonitor(projects)
        try:
            status=monitor.status({'services':[{'scope':'system','name':'demo.service','state':'active'}]})
            self.assertEqual(status['projects'][0]['services'][0]['state'],'active')
        finally:monitor.close()
    def test_endpoints_and_navigation(self):
        token='x'*32
        with Server(0,Config(token=token)) as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            def get(path,headers):
                c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=10)
                try:c.request('GET',path,headers=headers);r=c.getresponse();return r.status,r.read()
                finally:c.close()
            try:
                nav={'Sec-Fetch-Site':'cross-site','Sec-Fetch-Mode':'navigate','Sec-Fetch-Dest':'document'}
                auth={'Authorization':'Bearer '+token}
                self.assertEqual(get('/?utm_source=example.com',nav)[0],200)
                self.assertEqual(get('/',{'Sec-Fetch-Site':'cross-site'})[0],403)
                self.assertEqual(get('/',{**nav,'Host':'evil.example'})[0],403)
                self.assertEqual(get('/',{**nav,'Origin':'https://evil.example'})[0],403)
                for path in ['/api/projects','/api/self']:
                    self.assertEqual(get(path,{})[0],401)
                    self.assertEqual(get(path,{**nav,**auth})[0],403)
                    self.assertEqual(get(path,auth)[0],200)
                self.assertGreater(json.loads(get('/api/self',auth)[1])['rss_bytes'],0)
            finally:server.shutdown();thread.join()
