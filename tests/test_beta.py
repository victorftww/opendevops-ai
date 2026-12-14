import http.client
import json
import threading
import unittest
from unittest.mock import patch, MagicMock
from opendevops.config import Config
from opendevops.projects import validate_projects
from opendevops.server import Server
from opendevops.github_info import fetch_repository

class BetaTests(unittest.TestCase):
    def test_github_fixed_host_and_bounded_data(self):
        fake=MagicMock()
        payloads=[{'default_branch':'main','stargazers_count':2},[{'sha':'a'*40,'commit':{'committer':{'date':'2026-01-01'}}}],[{'number':1,'title':'Example'}]]
        fake.open.return_value.__enter__.return_value.read.side_effect=[json.dumps(p).encode() for p in payloads]
        with patch('opendevops.github_info.urllib.request.build_opener',return_value=fake):
            result=fetch_repository('example/demo','private-token')
        self.assertEqual(result['commits'][0]['sha'],'a'*12)
        self.assertEqual(result['pulls'][0]['number'],1)
        for call in fake.open.call_args_list:
            self.assertTrue(call.args[0].full_url.startswith('https://api.github.com/repos/example/demo'))
        self.assertNotIn('private-token',json.dumps(result))
        with self.assertRaises(ValueError): fetch_repository('example/..')

    def test_github_consent_and_allowlist(self):
        token='x'*32
        projects=validate_projects([{'name':'Demo','repository':'example/demo'}],())
        with Server(0,Config(token=token,projects=projects,github_enabled=True)) as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            def request(path,data=None,authorized=True):
                c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=10)
                headers={'X-OpenDevOps-Request':'1','Content-Type':'application/json'}
                if authorized: headers['Authorization']='Bearer '+token
                try:
                    c.request('POST' if data is not None else 'GET',path,body=json.dumps(data) if data is not None else None,headers=headers)
                    r=c.getresponse();return r.status,json.loads(r.read())
                finally:c.close()
            try:
                with patch('opendevops.server.github_info.fetch_repository',return_value={'repository':'example/demo'}) as mock:
                    self.assertEqual(request('/api/github',{'repository':'example/demo','consent':True},False)[0],401)
                    self.assertEqual(request('/api/github',{'repository':'example/demo','consent':False})[0],400)
                    self.assertEqual(request('/api/github',{'repository':'other/repo','consent':True})[0],400)
                    mock.assert_not_called()
                    self.assertEqual(request('/api/github',{'repository':'example/demo','consent':True})[0],200)
                    self.assertEqual(request('/api/github',{'repository':'example/demo','consent':True})[0],400)
                    mock.assert_called_once()
                r=request('/api/self')[1];self.assertGreaterEqual(r['peak_rss_bytes'],r['rss_bytes'])
            finally:server.shutdown();thread.join()
