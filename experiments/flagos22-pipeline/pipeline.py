#!/usr/bin/env python3
"""Local-only release gates. No HTTP client or production publishing credentials."""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import re

STAGES = ('ci', 'daily', 'weekly', 'official')
POLICY = {'ci': ['unit'], 'daily': ['unit', 'gpu'],
          'weekly': ['unit', 'gpu', 'repeat', 'communication'],
          'official': ['unit', 'gpu', 'repeat', 'communication', 'install']}

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',',':')).encode()).hexdigest()

def file_sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()

def seal(lock, files, image_id):
    if not re.fullmatch(r'sha256:[0-9a-f]{64}', image_id):
        raise ValueError('Expected full Docker image config ID')
    for c in lock['components']:
        if not re.fullmatch('[0-9a-f]{40}', c['commit']):
            raise ValueError('Floating source reference')
    payload={'schema':1, 'lock_id':digest(lock), 'profile':lock['profile'],
             'files':files, 'image_config_id':image_id, 'scope':'isolated-demo'}
    return dict(payload, artifact_set_id=digest(payload))

def verify_gate(artifact, report, stage, now=None):
    if stage not in STAGES: raise ValueError('Unknown stage')
    body={k:v for k,v in artifact.items() if k != 'artifact_set_id'}
    if artifact['artifact_set_id'] != digest(body): raise ValueError('Artifact set was modified')
    if report.get('artifact_set_id') != artifact['artifact_set_id']: raise ValueError('Wrong artifact set')
    if report.get('profile') != artifact['profile']: raise ValueError('Wrong hardware profile')
    if report.get('policy_id') != digest(POLICY): raise ValueError('Wrong policy revision')
    now=now or dt.datetime.now(dt.timezone.utc)
    stamp=dt.datetime.fromisoformat(report['finished_at'])
    age=(now-stamp).total_seconds()
    if age < -60 or age > 86400: raise ValueError('Expired/future report')
    for suite in POLICY[stage]:
        r=report.get('suites',{}).get(suite,{})
        if (r.get('status')!='passed' or r.get('passed',0)<=0 or
                r.get('failed',0)!=0 or r.get('errors',0)!=0 or r.get('skipped',0)!=0):
            raise ValueError('Required gate did not pass: '+suite)
        if not re.fullmatch('[0-9a-f]{64}',r.get('evidence_sha256','')):
            raise ValueError('Missing evidence digest')

def promote(root, artifact, report, stage):
    root=Path(root)
    root.mkdir(parents=True,exist_ok=True)
    verify_gate(artifact,report,stage)
    aid=artifact['artifact_set_id']
    for suite in POLICY[stage]:
        r=report['suites'][suite]
        evidence=(root/r['evidence_path']).resolve()
        if root.resolve() not in evidence.parents: raise ValueError('Evidence must remain in sandbox')
        if file_sha(evidence)!=r['evidence_sha256']: raise ValueError('Evidence changed')
    for f in artifact['files']:
        path=(root/f['path']).resolve()
        if root.resolve() not in path.parents: raise ValueError('Artifact outside sandbox')
        if file_sha(path)!=f['sha256']: raise ValueError('Artifact changed')
    events=root/'promotions.jsonl'
    history=[json.loads(line) for line in events.read_text().splitlines()] if events.exists() else []
    expected={'stage':stage,'artifact_set_id':aid,'image_config_id':artifact['image_config_id'],
              'report_id':digest(report),'scope':'isolated-demo'}
    prior=STAGES.index(stage)-1
    if prior>=0 and not any(e['stage']==STAGES[prior] and e['artifact_set_id']==aid for e in history):
        raise ValueError('Previous stage missing for this artifact set')
    if any(e==expected for e in history): return expected
    with events.open('a') as f: f.write(json.dumps(expected,sort_keys=True)+'\n')
    return expected

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('stage',choices=STAGES)
    a=p.parse_args()
    print(json.dumps(promote(a.root,json.loads((a.root/'artifact-set.json').read_text()),
                            json.loads((a.root/'gate-report.json').read_text()),a.stage),indent=2))

if __name__=='__main__': main()
