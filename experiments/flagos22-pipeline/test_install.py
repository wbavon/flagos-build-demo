import ctypes
import importlib.metadata as md
import json
from pathlib import Path
import pytest
import torch
import triton
import flag_gems

@pytest.mark.parametrize('name,version',[
    ('flagtree','0.7.0+metax3.6'),('flag-gems','5.4.0'),('vllm-plugin-fl','0.3.0')])
def test_installed_version(name,version):
    assert md.version(name)==version

def test_compiler_is_rebuilt_version():
    assert any('e54122f9d89fa257b203458fc507a262cbbae492' in u
               for u in md.metadata('flagtree').get_all('Project-URL'))

def test_native_communication_library():
    lib=ctypes.CDLL('/opt/flagos-demo/lib/libflagcx.so')
    value=ctypes.c_int()
    assert lib.flagcxGetVersion(ctypes.byref(value))==0
    assert value.value>0

def test_source_lock_shipped():
    lock=json.loads(Path('/opt/flagos-demo/provenance/input-lock.json').read_text())
    assert len(lock['components'])==4
    assert all(len(c['commit'])==40 for c in lock['components'])
