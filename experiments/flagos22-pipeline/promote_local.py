#!/usr/bin/env python3
"""Seal measured results and add four local demo tags; never pushes an image."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from pipeline import STAGES, promote

p=argparse.ArgumentParser()
p.add_argument('--root',required=True,type=Path)
p.add_argument('--image',required=True)
a=p.parse_args(); root=a.root.resolve()
if not root.name.startswith('wbavon-flagos22-demo-') or not a.image.startswith('wbavon/flagos22-demo:'):
    raise SystemExit('Only the experiment workspace and image namespace are accepted')
def image_info(tag):
    raw=subprocess.check_output(['docker','image','inspect',tag,'--format',
        '{"id":{{json .Id}},"layers":{{json .RootFS.Layers}},"size":{{.Size}}}'])
    return json.loads(raw)
info=image_info(a.image)
subprocess.run([sys.executable,str(root/'scripts/seal_run.py'),'--root',str(root),
                '--image-id',info['id']],check=True)
artifact=json.loads((root/'artifact-set.json').read_text())
report=json.loads((root/'gate-report.json').read_text())
images={a.image:info}
for stage in STAGES:
    promote(root,artifact,report,stage)
    tag=f'wbavon/flagos22-demo:{stage}-demo-'+root.name.removeprefix('wbavon-flagos22-demo-')
    exists=subprocess.run(['docker','image','inspect',tag],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    if exists.returncode==0 and image_info(tag)!=info:
        raise SystemExit('Refusing to replace an existing different candidate: '+tag)
    subprocess.run(['docker','tag',a.image,tag],check=True)
    images[tag]=image_info(tag)
    assert images[tag]==info
before=(root/'promotions.jsonl').read_bytes()
promote(root,artifact,report,'official')
assert (root/'promotions.jsonl').read_bytes()==before, 'Promotion replay changed history'
(root/'promoted-images.json').write_text(json.dumps(images,indent=2)+'\n')
print(json.dumps({'artifact_set_id':artifact['artifact_set_id'],'image_config_id':info['id'],
                  'four_local_tags_preserve_config_and_layers':True,
                  'official_replay_idempotent':True,'registry_push':False},indent=2))
