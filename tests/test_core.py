import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from opendevops.config import Config, units
from opendevops.collectors import redact, metrics, systemd, logs
from opendevops.diagnostics import findings, sanitized, ai_diagnose
from opendevops.server import State

def sample():
    return {'metrics':{'cpu_percent':2,'memory_percent':40,'disk_percent':20},'services':[{'name':'private-project.service','scope':'system','state':'active','detail':'running','loaded':'loaded','error':'sensitive'}],'docker':{'items':[{'name':'secret-container','state':'running'}]},'pm2':{'items':[]}}

class CoreTests(unittest.TestCase):
    def test_units(self):
        self.assertEqual(units(['nginx.service','nginx.service']),('nginx.service',))
        for x in ['--help.service','a;rm.service','../foo.service','foo.timer','a b.service']:
            with self.subTest(x=x), self.assertRaises(ValueError): units([x])
    def test_actions_require_token_and_allowlist(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{},clear=True):
            p=Path(d)/'config.json'
            p.write_text(json.dumps({'action_services':['app.service'],'user_services':['app.service']}))
            with self.assertRaises(ValueError): Config.load(p)
            with patch.dict(os.environ,{'OPENDEVOPS_TOKEN':'x'*32}):
                self.assertEqual(Config.load(p).action_services,('app.service',))
            p.write_text(json.dumps({'action_services':['app.service'],'services':['app.service']}))
            with self.assertRaises(ValueError): Config.load(p)
    def test_no_secrets_in_prompt(self):
        result=json.dumps(sanitized(sample()))
        for bad in ['private-project','secret-container','sensitive']: self.assertNotIn(bad,result)
    def test_redaction(self):
        for s in ['Bearer abcdef','password=hunter2','sk-abcdefghijk','123456789:AAabcdefghijklmno12345678']:
            self.assertIn('[REDACTED]',redact(s))
            self.assertNotIn(s.split()[-1].split('=')[-1],redact(s))
    def test_thresholds(self):
        self.assertEqual(findings({'cpu_percent':97,'memory_percent':45,'disk_percent':50},[])[0]['level'],'critical')
        self.assertEqual(findings({'cpu_percent':2,'memory_percent':45,'disk_percent':50},[])[0]['level'],'ok')
        self.assertEqual(findings({'cpu_percent':None,'memory_percent':45,'disk_percent':50},[])[0]['level'],'unknown')
    def test_metrics_real_linux(self):
        m=metrics(); self.assertGreater(m['memory_total'],0); self.assertGreater(m['disk_total'],0)
        self.assertGreaterEqual(m['cpu_percent'],0); self.assertLessEqual(m['cpu_percent'],100)
    @patch('opendevops.collectors.run',return_value=(0,'LoadState=loaded\nActiveState=active\nSubState=running\n',''))
    def test_systemd_readonly(self,run):
        self.assertEqual(systemd('nginx.service')['state'],'active'); self.assertIn('show',run.call_args.args[0])
    def test_logs_allowlist(self):
        with self.assertRaises(ValueError): logs(Config(), 'unlisted.service','system')
    @patch('opendevops.server.collectors.run',return_value=(0,'',''))
    def test_restart_audit_and_cooldown(self,run):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'audit.jsonl'; cfg=Config(user_services=('app.service',),action_services=('app.service',),token='a'*32,audit_path=path); state=State(cfg)
            with self.assertRaises(ValueError): state.restart('nginx.service')
            self.assertTrue(state.restart('app.service')['ok']); self.assertEqual(run.call_args.args[0],['systemctl','--user','restart','--','app.service'])
            self.assertEqual(len(path.read_text().splitlines()),2); self.assertEqual(path.stat().st_mode & 0o777,0o600)
            with self.assertRaises(ValueError): state.restart('app.service')
    def test_ai_requires_configuration(self):
        with self.assertRaises(ValueError): ai_diagnose(Config(),sample())
    @patch('opendevops.diagnostics.urllib.request.build_opener')
    def test_ai_request_mocked(self,build):
        response=build.return_value.open.return_value.__enter__.return_value
        response.read.return_value=json.dumps({'output':[{'type':'message','content':[{'type':'output_text','text':'Review'}]}],'usage':{'total_tokens':12}}).encode()
        cfg=Config(ai_model='example-model',ai_key='not-a-real-key',token='a'*32)
        result=ai_diagnose(cfg,sample(),'pt'); self.assertEqual(result['text'],'Review')
        request=build.return_value.open.call_args.args[0]; body=json.loads(request.data)
        self.assertEqual(request.full_url,'https://api.openai.com/v1/responses'); self.assertFalse(body['store']); self.assertNotIn('private-project',body['input'])
