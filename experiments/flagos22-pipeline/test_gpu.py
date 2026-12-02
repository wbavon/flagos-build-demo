"""CPU references versus direct FlagGems kernels on the rebuilt FlagTree."""
import ctypes
import importlib.metadata as md
import os
from pathlib import Path
import pytest
import torch
import triton
import triton.language as tl
import flag_gems

@triton.jit
def affine_relu(X, Y, N: tl.constexpr, BLOCK: tl.constexpr):
    i=tl.program_id(0)*BLOCK+tl.arange(0,BLOCK)
    x=tl.load(X+i,i<N,other=0)
    tl.store(Y+i,tl.maximum(x*1.25-0.5,0),i<N)

def test_source_compiler_provenance():
    assert md.version('flagtree') == '0.7.0+metax3.6'
    urls=md.metadata('flagtree').get_all('Project-URL') or []
    assert any('e54122f9d89fa257b203458fc507a262cbbae492' in x for x in urls)
    assert triton.__file__.startswith('/opt/conda/')
    assert torch.cuda.is_available()
    assert torch.cuda.device_count() == 1

@pytest.mark.parametrize('n',[1,257,65539])
def test_compiler_executes_native_kernel(n):
    x=torch.linspace(-3,3,n,device='cuda',dtype=torch.float32)
    y=torch.empty_like(x)
    affine_relu[(triton.cdiv(n,256),)](x,y,n,256)
    torch.testing.assert_close(y.cpu(),torch.relu(x.cpu()*1.25-0.5),rtol=1e-5,atol=1e-6)

@pytest.mark.parametrize('dtype',[torch.float32,torch.float16])
@pytest.mark.parametrize('shape',[(257,),(17,129),(4,32,65)])
@pytest.mark.parametrize('op',['add','mul','relu','sum'])
def test_gems(op,shape,dtype):
    torch.manual_seed(42)
    x=torch.randn(shape,dtype=dtype)
    y=torch.randn(shape,dtype=dtype)
    dx,dy=x.cuda(),y.cuda()
    # Direct entrypoints ensure dispatcher fallbacks cannot disguise coverage.
    if op=='add': actual=flag_gems.add(dx,dy); expected=x+y
    elif op=='mul': actual=flag_gems.mul(dx,dy); expected=x*y
    elif op=='relu': actual=flag_gems.relu(dx); expected=torch.relu(x)
    else: actual=flag_gems.sum(dx); expected=x.float().sum().to(dtype)
    torch.testing.assert_close(actual.cpu(),expected,rtol=2e-3,atol=2e-3)

@pytest.mark.parametrize('shape',[(17,32,19),(64,64,64)])
def test_matrix_multiply(shape):
    m,k,n=shape
    torch.manual_seed(7)
    a=torch.randn(m,k,dtype=torch.float16)
    b=torch.randn(k,n,dtype=torch.float16)
    actual=flag_gems.mm(a.cuda(),b.cuda())
    torch.testing.assert_close(actual.cpu(),(a.float()@b.float()).half(),rtol=3e-3,atol=3e-3)

def test_flagcx_load_and_version():
    lib=ctypes.CDLL('/opt/flagos-demo/lib/libflagcx.so')
    v=ctypes.c_int()
    lib.flagcxGetVersion.argtypes=[ctypes.POINTER(ctypes.c_int)]
    lib.flagcxGetVersion.restype=ctypes.c_int
    assert lib.flagcxGetVersion(ctypes.byref(v))==0
    assert v.value>0

def test_plugin_entrypoint_packaged():
    assert md.version('vllm-plugin-fl')=='0.3.0'
    eps=md.distribution('vllm-plugin-fl').entry_points
    assert any(e.group=='vllm.platform_plugins' and e.value=='vllm_fl:register' for e in eps)

def test_compiler_cache_was_populated():
    cache=Path(os.environ['TRITON_CACHE_DIR'])
    assert list(cache.rglob('*.json')), 'No generated JIT cache metadata'
