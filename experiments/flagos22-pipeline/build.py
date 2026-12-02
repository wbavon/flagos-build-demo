#!/usr/bin/env python3
"""Small source-build DAG; each native project keeps its own build system."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path('/work')
LOCK = json.loads((ROOT / 'input-lock.json').read_text())

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def command(args, cwd, env):
    print('+', ' '.join(map(str, args)), flush=True)
    subprocess.run(args, cwd=cwd, env=env, check=True)

def run(name):
    c = next(c for c in LOCK['components'] if c['name'] == name)
    source = ROOT / 'sources' / name
    assert (source / '.source-commit').read_text().strip() == c['commit']
    for dep in c['depends_on']:
        assert (ROOT / 'results' / (dep + '-build.json')).exists(), dep
    start = time.time()
    env = dict(os.environ, MAX_JOBS='4', CMAKE_BUILD_PARALLEL_LEVEL='4',
               PIP_INDEX_URL='https://mirrors.aliyun.com/pypi/simple')
    out = ROOT / 'wheels' / name
    out.mkdir(exist_ok=True)
    if name == 'FlagTree':
        cmake_file=source/'third_party/metax/lib/Dialect/TritonGPU/IR/CMakeLists.txt'
        if '  McTleTableGen\n' not in cmake_file.read_text():
            command(['patch','-p1','-i',str(ROOT/'scripts/metax-tablegen.patch')],source,env)
        (Path('/root/.flagtree/metax')).mkdir(parents=True, exist_ok=True)
        for f in LOCK['prebuilt_downloads']:
            target = '/root/.triton' if f['name'].startswith('build-deps') else '/root/.flagtree/metax'
            Path(target).mkdir(parents=True, exist_ok=True)
            marker = {'metax-llvm':'/root/.flagtree/metax/metax-llvm19/lib/cmake/llvm/LLVMConfig.cmake',
                      'metaxTriton':'/root/.flagtree/metax/metaxTritonPlugin.so',
                      'build-deps':'/root/.triton/json/include/nlohmann/json.hpp'}
            if any(f['name'].startswith(k) and Path(v).exists() for k,v in marker.items()):
                continue
            args = ['tar','-xzf',str(ROOT/'cache'/f['name']),'-C',target]
            if f['name'].startswith('build-deps'):
                args.append('--strip-components=1')
            command(args, source, env)
        env.update(FLAGTREE_BACKEND='metax', FLAGTREE_WHEEL_VERSION='0.7.0+metax3.6',
                   FLAGTREE_WHEEL_NAME='flagtree', TRITON_APPEND_CMAKE_ARGS='-DCMAKE_BUILD_TYPE=Release')
        cfg='[metadata]\nproject_urls =\n    Source-Commit = '+c['repo'].removesuffix('.git')+'/commit/'+c['commit']+'\n'
        if (source/'setup.cfg').exists():
            assert (source/'setup.cfg').read_text()==cfg, 'Unexpected source metadata'
        (source/'setup.cfg').write_text(cfg)
        command(['python3','-m','pip','wheel','.', '--no-build-isolation','--no-deps','-w',str(out),'-v'],source,env)
        # Remove the base's vendor Triton before installing the rebuilt compiler.
        command(['python3','-m','pip','uninstall','-y','triton'],source,env)
        command(['python3','-m','pip','install','--no-deps',*map(str,out.glob('*.whl'))],source,env)
    elif name == 'FlagCX':
        command(['make','-j4','USE_METAX=1','USE_BOOTSTRAP=1'],source,env)
        command(['cp',str(source/'build/lib/libflagcx.so'),str(out/'libflagcx.so')],source,env)
    elif name == 'FlagGems':
        env['SETUPTOOLS_SCM_PRETEND_VERSION_FOR_FLAG_GEMS'] = '5.4.0'
        command(['python3','-m','pip','wheel','.', '--no-build-isolation','--no-deps','-w',str(out),'-v'],source,env)
        command(['python3','-m','pip','install','--no-deps',*map(str,out.glob('*.whl'))],source,env)
    elif name == 'vllm-plugin-FL':
        # Plugin packaging requires a newer setuptools than FlagGems.
        command(['python3','-m','pip','download','--no-deps','-d',str(ROOT/'cache/build-tools'),
                 'setuptools==80.9.0','scikit-build-core==0.11.6'],source,env)
        command(['python3','-m','pip','install','--no-index','--find-links',str(ROOT/'cache/build-tools'),
                 'setuptools==80.9.0','scikit-build-core==0.11.6'],source,env)
        env['SETUPTOOLS_SCM_PRETEND_VERSION_FOR_VLLM_PLUGIN_FL'] = '0.3.0'
        command(['python3','-m','pip','wheel','.', '--no-build-isolation','--no-deps','-w',str(out),'-v'],source,env)
    files = [{'path':str(p.relative_to(ROOT)), 'sha256':sha(p), 'size':p.stat().st_size}
             for p in sorted(out.iterdir()) if p.is_file()]
    assert files, f'No artifacts for {name}'
    result = {'component':name, 'source_commit':c['commit'], 'seconds':round(time.time()-start,2),
              'files':files, 'status':'passed'}
    (ROOT/'results'/(name+'-build.json')).write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result),flush=True)

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('component', choices=[c['name'] for c in LOCK['components']])
    run(p.parse_args().component)
