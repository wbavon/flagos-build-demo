#!/usr/bin/env python3
"""Print the source DAG; opt in to executing it in the experiment container."""
import argparse
from graphlib import TopologicalSorter
import json
from pathlib import Path
import subprocess

p=argparse.ArgumentParser()
p.add_argument('--lock',type=Path,default=Path('input-lock.json'))
p.add_argument('--container')
a=p.parse_args()
lock=json.loads(a.lock.read_text())
graph={c['name']:c['depends_on'] for c in lock['components']}
assert all(dep in graph for deps in graph.values() for dep in deps), 'Unknown dependency'
order=list(TopologicalSorter(graph).static_order())
print(json.dumps({'profile':lock['profile'],'order':order},indent=2),flush=True)
if a.container:
    if 'flagos22' not in a.container or 'builder' not in a.container:
        raise SystemExit('Only an explicitly named flagos22 experiment builder is accepted')
    for name in order:
        subprocess.run(['docker','exec',a.container,'python3','/work/scripts/build.py',name],check=True)
