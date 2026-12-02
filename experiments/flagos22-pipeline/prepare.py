#!/usr/bin/env python3
"""Download immutable source snapshots into a new experiment workspace."""
import concurrent.futures
import hashlib
import json
import pathlib
import subprocess
import sys

root = pathlib.Path(sys.argv[1]).resolve()
lock = json.loads((root / 'input-lock.json').read_text())

def download(item):
    dest = root / 'cache' / item['name']
    dest.parent.mkdir(exist_ok=True)
    if not dest.exists():
        subprocess.run(['curl', '-fL', '--retry', '2', '--connect-timeout', '15',
                        '-o', str(dest) + '.part', item['url']], check=True)
        pathlib.Path(str(dest) + '.part').rename(dest)
    digest = hashlib.sha256()
    with dest.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    h = digest.hexdigest()
    print(item['name'], h, flush=True)
    return dict(item, sha256=h, size=dest.stat().st_size)

items = list(lock['prebuilt_downloads'])
for c in lock['components']:
    repo = c['repo'].removesuffix('.git').removeprefix('https://github.com/')
    items.append({'name': c['name']+'.tar.gz',
                  'url': f'https://codeload.github.com/{repo}/tar.gz/{c["commit"]}'})
    for sub in c.get('submodules', []):
        repo=sub['repo'].removesuffix('.git').removeprefix('https://github.com/')
        items.append({'name':sub['archive'],'url':f'https://codeload.github.com/{repo}/tar.gz/{sub["commit"]}'})
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
    downloads = list(pool.map(download, items))
(root / 'downloads.json').write_text(json.dumps(downloads, indent=2)+'\n')
for c in lock['components']:
    target = root / 'sources' / c['name']
    if target.exists():
        assert (target/'.source-commit').read_text().strip()==c['commit'], f'Unexpected source: {target}'
    else:
        target.mkdir(parents=True)
        subprocess.run(['tar', '-xzf', str(root/'cache'/(c['name']+'.tar.gz')),
                        '-C', str(target), '--strip-components=1'], check=True)
        (target / '.source-commit').write_text(c['commit']+'\n')
    for sub in c.get('submodules', []):
        dest=target/sub['path']
        dest.mkdir(parents=True,exist_ok=True)
        if not (dest/'.source-commit').exists():
            subprocess.run(['tar','-xzf',str(root/'cache'/sub['archive']),'-C',str(dest),'--strip-components=1'],check=True)
            (dest/'.source-commit').write_text(sub['commit']+'\n')
