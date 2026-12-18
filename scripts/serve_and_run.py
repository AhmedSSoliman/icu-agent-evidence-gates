"""Start a local vLLM server and run one frozen model on the SAME GPU node.

vLLM is an optional separately installed dependency. Keep the served weights and
revision consistent with the frozen specification. No shell evaluation is used.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time
import urllib.request
from urllib.parse import urlparse
from icu_permissions.study import load_frozen,study_run


def main():
    p=argparse.ArgumentParser();p.add_argument('--frozen',required=True);p.add_argument('--model-name',required=True)
    p.add_argument('--out',required=True);p.add_argument('--resume',action='store_true');p.add_argument('--startup-timeout',type=int,default=600)
    p.add_argument('--tensor-parallel-size',type=int,default=1);p.add_argument('--max-model-len',type=int,default=8192)
    a=p.parse_args();frozen,_=load_frozen(a.frozen)
    matches=[m for m in frozen['spec']['models'] if m['name']==a.model_name and m['backend']=='llm']
    if len(matches)!=1:raise ValueError('Select one LLM from the frozen plan')
    model=matches[0];url=urlparse(model['base_url'])
    if url.hostname not in {'127.0.0.1','localhost'} or url.scheme!='http' or url.path.rstrip('/')!='/v1':raise ValueError('Launcher requires http://127.0.0.1:PORT/v1')
    port=url.port or 80
    # Refuse accidentally attaching to a server whose identity was not checked.
    import socket
    sock=socket.socket();available=sock.connect_ex(('127.0.0.1',port))!=0;sock.close()
    if not available:raise RuntimeError('Port already occupied; use a new frozen local endpoint')
    weights=model.get('weights_path',model['model'])
    if not Path(weights).is_dir():raise ValueError('Launcher requires approved local weights_path; stage weights before patient-data inference')
    cmd=['vllm','serve',weights,'--host','127.0.0.1','--port',str(port),'--served-model-name',model['model'],
         '--tensor-parallel-size',str(a.tensor_parallel_size),'--max-model-len',str(a.max_model_len)]
    # Bind to loopback; API key is passed in child environment, not process args.
    env=os.environ.copy()
    if env.get('ICU_LLM_API_KEY'):env['VLLM_API_KEY']=env['ICU_LLM_API_KEY']
    log=Path(str(a.out)+'.server.log');log.parent.mkdir(parents=True,exist_ok=True)
    with log.open('a') as f:
        process=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT,env=env)
        try:
            deadline=time.monotonic()+a.startup_timeout
            while time.monotonic()<deadline:
                if process.poll() is not None:raise RuntimeError('vLLM exited; inspect local server log')
                try:
                    request=urllib.request.Request(model['base_url'].rstrip('/')+'/models')
                    if env.get('ICU_LLM_API_KEY'):request.add_header('Authorization','Bearer '+env['ICU_LLM_API_KEY'])
                    with urllib.request.urlopen(request,timeout=3) as response:models=json.load(response)
                    if any(m['id']==model['model'] for m in models.get('data',[])):break
                except (OSError,ValueError):pass
                time.sleep(2)
            else:raise TimeoutError('Local inference server startup timeout')
            study_run(a.frozen,a.out,a.model_name,a.resume)
        finally:
            process.terminate()
            try:process.wait(timeout=20)
            except subprocess.TimeoutExpired:process.kill();process.wait()

if __name__=='__main__':main()
