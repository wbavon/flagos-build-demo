import os
import subprocess

def test_two_rank_allreduce():
    env=dict(os.environ, OMPI_ALLOW_RUN_AS_ROOT='1',OMPI_ALLOW_RUN_AS_ROOT_CONFIRM='1')
    env['LD_LIBRARY_PATH']='/opt/flagos-demo/lib:/opt/maca/ompi/lib:'+env.get('LD_LIBRARY_PATH','')
    r=subprocess.run(['/opt/maca/ompi/bin/mpirun','--bind-to','none','-n','2',
                      '/opt/flagos-demo/tests/test_allreduce'],env=env,text=True,
                     stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
    print(r.stdout)
    assert r.returncode==0, r.stdout
    for n in [1,257,65536]:
        assert f'PASS allreduce ranks=2 count={n} repeats=3' in r.stdout
