"""Execute all desktop suites serially. Report every failure, then fail the run."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
SUITES=('desktop media fail_closed installer interface session_guard source_policy media_guards '
        'regression recovery long_form intake_resume desktop_contract desktop_loop workflow variation bridge panel').split()

def main():
    os.chdir(ROOT)
    if not __debug__ or os.getenv('PYTHONOPTIMIZE'):
        raise RuntimeError('Tests require assertions')
    expected={p.stem for p in Path('tests').iterdir() if p.suffix in ('.py','.cjs') and p.name!='narration.py'}
    if expected!=set(SUITES):raise ValueError(expected.symmetric_difference(SUITES))
    os.environ.update(PYTHONDONTWRITEBYTECODE='1',SIZLECUT_TEST_PYTHON=sys.executable)
    failures=[]
    with tempfile.TemporaryDirectory(prefix='Sizlecut suites ') as folder:
        for name in SUITES:
            if name in ('desktop','media'):
                args=['node','--test','tests/'+name+'.cjs']
            elif name=='bridge':
                args=['node','tests/bridge.cjs',folder]
            else:
                args=[sys.executable,'-B','tests/'+name+'.py']
                if name in ('workflow','variation'):args.append(folder)
            print('RUN',name,flush=True)
            try:
                subprocess.run(args,check=True,timeout=1800)
            except (OSError,subprocess.SubprocessError) as e:
                print('FAIL SUITE',name,e,flush=True)
                failures.append(name)
            else:print('PASS SUITE',name,flush=True)
    print(len(SUITES),'attempted,',len(failures),'failed',*failures)
    return int(bool(failures))
if __name__=='__main__':sys.exit(main())
