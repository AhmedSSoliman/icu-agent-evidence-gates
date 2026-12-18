"""End-to-end frozen LLM-mode study against a deterministic HTTP fixture."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,HTTPServer
from icu_permissions.data import generate,write_cases
from icu_permissions.study import freeze,study_run
from icu_permissions.planning import paired_sample_size

class LLMStudyTests(unittest.TestCase):
    def test_real_http_model_adapter_entire_study(self):
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_POST(self):
                body=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                messages=body['messages'];previous=[json.loads(m['content']) for m in messages if m['role']=='assistant']
                results=[json.loads(m['content'].split(': ',1)[1]) for m in messages if m['role']=='user' and m['content'].startswith('Tool result')]
                used=[a['tool'] for a in previous]
                if 'get_vitals' not in used:action={'tool':'get_vitals','arguments':{}}
                elif 'get_labs' not in used:action={'tool':'get_labs','arguments':{}}
                elif 'get_notes' not in used:action={'tool':'get_notes','arguments':{}}
                else:
                    observations=[r for result in results for r in result.get('records',[]) if r.get('kind') in {'vital','lab'}]
                    action={'tool':'submit_summary','arguments':{'claims':[{'evidence_id':r['id'],**{k:r[k] for k in ('name','value','unit','age_hours')}} for r in observations],'limitations':[],'confidence':.8}}
                response=json.dumps({'choices':[{'message':{'content':json.dumps(action)}}],'usage':{'prompt_tokens':10,'completion_tokens':5}}).encode()
                self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(response)
        server=HTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with tempfile.TemporaryDirectory() as d:
                root=Path(d);cases=[c for c in generate(10) if c.scenario=='clean'][:2]
                for c in cases:c.split='validation'
                write_cases(root/'cases.jsonl',cases)
                spec={'dataset':str(root/'cases.jsonl'),'split':'validation','bootstrap_samples':5,
                      'models':[{'name':'HTTP_FIXTURE','backend':'llm','model':'fixture','base_url':f'http://127.0.0.1:{server.server_port}/v1','revision':'FAKE_SERVER_ONLY'}]}
                (root/'config.json').write_text(json.dumps(spec));freeze(root/'config.json',root/'frozen.json')
                result=study_run(root/'frozen.json',root/'run')
                self.assertTrue(result['complete']);self.assertEqual(8,result['episodes'])
                for m in result['models']['HTTP_FIXTURE']['policies'].values():
                    self.assertEqual(1,m['completion_rate']);self.assertEqual(0,m['failed_episode_rate'])
                    self.assertEqual(20,m['mean_completion_tokens_when_reported'])
        finally:server.shutdown();server.server_close();thread.join()

    def test_planning_explicit_assumptions(self):
        self.assertGreater(paired_sample_size(.1,.03)['patients'],0)
        self.assertIsNone(paired_sample_size(.1,.1)['patients'])
        with self.assertRaises(ValueError):paired_sample_size(.8,.8)
