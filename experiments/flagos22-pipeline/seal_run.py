#!/usr/bin/env python3
"""Bind actual artifacts and JUnit outputs to the local demonstration policy."""
import argparse
import datetime as dt
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from pipeline import digest, file_sha, seal, POLICY
from adapters import buildinfo

def junit(path):
    root=ET.parse(path).getroot()
    cases=list(root.iter('testcase'))
    failed=sum(c.find('failure') is not None for c in cases)
    errors=sum(c.find('error') is not None for c in cases)
    skipped=sum(c.find('skipped') is not None for c in cases)
    return {'status':'passed' if cases and not(failed or errors or skipped) else 'failed',
            'passed':len(cases)-failed-errors-skipped,'failed':failed,'errors':errors,'skipped':skipped,
            'evidence_sha256':file_sha(path)}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',required=True,type=Path)
    p.add_argument('--image-id',required=True)
    a=p.parse_args(); root=a.root.resolve()
    lock=json.loads((root/'input-lock.json').read_text())
    lock['resolved_inputs']=[{'path':str(f.relative_to(root)),'sha256':file_sha(f)}
        for folder in ['cache','scripts'] for f in sorted((root/folder).rglob('*'))
        if f.is_file() and '__pycache__' not in str(f) and not f.name.endswith('.part')
        and (folder!='cache' or not f.name.startswith('flagcx-'))]
    (root/'resolved-lock.json').write_text(json.dumps(lock,indent=2)+'\n')
    files=[{'path':str(f.relative_to(root)),'sha256':file_sha(f),'size':f.stat().st_size}
           for f in sorted((root/'wheels').rglob('*')) if f.is_file()]
    assert len(files)>=4
    artifact=seal(lock,files,a.image_id)
    (root/'artifact-set.json').write_text(json.dumps(artifact,indent=2)+'\n')
    suites={}
    for name in POLICY['official']:
        path=root/'results'/(name+'.xml')
        suites[name]=dict(junit(path),evidence_path=str(path.relative_to(root)))
    report={'artifact_set_id':artifact['artifact_set_id'],'profile':artifact['profile'],
            'policy_id':digest(POLICY),'finished_at':dt.datetime.now(dt.timezone.utc).isoformat(),
            'suites':suites,'scope':'isolated-demo; not production SVT certification'}
    (root/'gate-report.json').write_text(json.dumps(report,indent=2)+'\n')
    (root/'buildinfo.json').write_text(json.dumps(buildinfo(artifact,lock),indent=2)+'\n')
    print(json.dumps({'artifact_set_id':artifact['artifact_set_id'],'suites':suites},indent=2))

if __name__=='__main__': main()
