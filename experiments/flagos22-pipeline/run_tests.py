#!/usr/bin/env python3
"""Execute final-image tests in disposable, resource-limited containers."""
import argparse
import json
from pathlib import Path
import subprocess
import time

p=argparse.ArgumentParser()
p.add_argument('--root',required=True,type=Path)
p.add_argument('--image',required=True)
p.add_argument('--gpu',required=True,type=int)
p.add_argument('--peer-gpu',required=True,type=int)
p.add_argument('--execute',action='store_true')
a=p.parse_args()
root=a.root.resolve()
if not root.name.startswith('wbavon-flagos22-demo-') or not a.image.startswith('wbavon/flagos22-demo:'):
    raise SystemExit('Use the experiment workspace and image namespace')
if a.gpu==a.peer_gpu: raise SystemExit('Communication test requires two distinct GPUs')
(root/'results').mkdir(exist_ok=True)
(root/'logs').mkdir(exist_ok=True)
suites=[('unit','test_pipeline.py',None),('install','test_install.py',str(a.gpu)),
        ('gpu','test_gpu.py',str(a.gpu)),('repeat','test_gpu.py',str(a.gpu)),
        ('communication','test_communication.py',f'{a.gpu},{a.peer_gpu}')]
for name,script,gpus in suites:
    cmd=['docker','run','--rm','--name',f'wbavon-flagos22-{name}-{int(time.time())}',
         '--cpus','4','--memory','16g','--pids-limit','1024',
         '-e','PYTEST_DISABLE_PLUGIN_AUTOLOAD=1','-e','TRITON_CACHE_DIR=/tmp/flagos-demo-jit',
         '-v',str(root/'results')+':/results']
    if gpus is not None:
        cmd+=['--device','/dev/dri','--device','/dev/mxcd',
              '-e','CUDA_VISIBLE_DEVICES='+gpus,'-e','MACA_VISIBLE_DEVICES='+gpus]
    cmd += [a.image,'-c',f'python3 -m pytest -v -s /opt/flagos-demo/tests/{script} --junitxml=/results/{name}.xml']
    print(json.dumps({'suite':name,'command':cmd}),flush=True)
    if a.execute:
        with (root/'logs'/(name+'-test.log')).open('w') as log:
            subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=900)
