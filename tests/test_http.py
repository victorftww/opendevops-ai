import http.client
import json
import threading
import unittest
from opendevops.config import Config
from opendevops.server import Server

class HttpTests(unittest.TestCase):
    def setUp(self):
        self.token='test-token-'+'a'*30
        self.server=Server(0,Config(token=self.token)); self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start()
    def tearDown(self): self.server.shutdown(); self.server.server_close(); self.thread.join()
    def request(self,method,path,headers=None,data=None):
        conn=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=8)
        try:
            conn.request(method,path,body=data,headers=headers or {}); resp=conn.getresponse(); return resp.status,resp.read(),dict(resp.getheaders())
        finally: conn.close()
    def auth(self): return {'Authorization':'Bearer '+self.token}
    def test_dashboard_and_assets(self):
        for p in ['/','/app.js','/style.css']:
            status,body,h=self.request('GET',p); self.assertEqual(status,200); self.assertIn('Content-Security-Policy',h); self.assertTrue(body)
    def test_static_head_health_probe(self):
        from opendevops.projects import probe
        status,body,headers=self.request('HEAD','/')
        self.assertEqual(status,200)
        self.assertEqual(body,b'')
        self.assertEqual(int(headers['Content-Length']),len(self.request('GET','/')[1]))
        self.assertEqual(probe(f'http://127.0.0.1:{self.server.server_port}/')['state'],'ok')
        self.assertEqual(self.request('HEAD','/',{'Host':'evil.example'})[0],403)
        self.assertEqual(self.request('HEAD','/',{'Origin':'https://evil.example'})[0],403)
        self.assertEqual(self.request('HEAD','/api/snapshot')[0],401)
        self.assertEqual(self.request('HEAD','/api/snapshot',self.auth())[0],405)
    def test_token(self):
        self.assertEqual(self.request('GET','/api/snapshot')[0],401)
        status,body,_=self.request('GET','/api/snapshot',self.auth()); self.assertEqual(status,200); self.assertIn('metrics',json.loads(body))
    def test_cross_origin_and_rebinding(self):
        self.assertEqual(self.request('GET','/',{'Host':'evil.example'})[0],403)
        self.assertEqual(self.request('GET','/api/snapshot',{**self.auth(),'Origin':'https://evil.example'})[0],403)
    def test_traversal(self): self.assertEqual(self.request('GET','/../config.py')[0],404)
    def test_post_no_intent(self): self.assertEqual(self.request('POST','/api/restart',self.auth(),'{}')[0],403)
    def test_unlisted_restart(self):
        h={**self.auth(),'X-OpenDevOps-Request':'1','Content-Type':'application/json'}
        self.assertEqual(self.request('POST','/api/restart',h,json.dumps({'unit':'nginx.service','confirm':True}))[0],400)
    def test_prompt(self):
        status,body,_=self.request('GET','/api/prompt',self.auth()); self.assertEqual(status,200); self.assertIn('anonymized',json.loads(body)['text'])
