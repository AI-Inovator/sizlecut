"""Exercise the optional two-copy install with isolated folders and injected failures."""
from pathlib import Path
import os,sys,tempfile,shutil,subprocess
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import mirror
def fail(f):
    try:f()
    except (ValueError,RuntimeError,OSError):return
    raise AssertionError('expected failure')
def main():
    subprocess.run(['/bin/bash','-n',ROOT/'install.sh'],check=True)
    code=(ROOT/'install.sh').read_text()
    assert all(x not in code for x in ('brew ','sudo ','pip ','curl ','rm -'))
    with tempfile.TemporaryDirectory(prefix="Test user's Mac ") as t:
        home=Path(t)
        r=home/'Sizlecut.app/Contents/Resources'
        for folder in ('scripts','references'):
            shutil.copytree(ROOT/folder,r/'engine'/folder)
        targets=[home/d/'skills/sizlecut' for d in ('.claude','.agents')]
        def check(stage):
            assert os.access(stage/'runtime',os.X_OK)
            subprocess.run(['/bin/bash','-n',stage/'runtime'],check=True)
            assert all((stage/f).is_file() for f in mirror.files(ROOT))
        mirror.deploy(home,r,check)
        assert all((p/'SKILL.md').is_file() for p in targets)
        mirror.deploy(home,r,check)
        assert all(not list(p.parent.glob('.sizlecut-*')) for p in targets)
        print('PASS first install, spaces, apostrophes, both mirrors, repeat install')
        for p in targets:
            (p/'SKILL.md').write_text('---\nname: sizlecut\n---\nold release')
            (p/'.venv').mkdir()
            (p/'.venv/keep').write_text('previous')
        def broken(stage):
            check(stage)
            if stage==targets[1]:raise RuntimeError('simulated second activation failure')
        fail(lambda:mirror.deploy(home,r,broken))
        assert all((p/'.venv/keep').read_text()=='previous' and 'old release' in (p/'SKILL.md').read_text() for p in targets)
        print('PASS rollback on second activation failure, old environments intact')
        mismatch=r/'engine/scripts/engine.py'
        mismatch.write_text('changed')
        fail(lambda:mirror.deploy(home,r,check))
        shutil.copyfile(ROOT/'scripts/engine.py',mismatch)
        user=home/'user'
        user.mkdir()
        (targets[1]/'scripts/linked').symlink_to(user)
        shutil.rmtree(targets[0]/'scripts')
        (targets[0]/'scripts').symlink_to(user)
        fail(lambda:mirror.deploy(home,r,check))
        assert not list(user.iterdir())
        (targets[0]/'scripts').unlink()
        (targets[0]/'SKILL.md').write_text('unknown')
        fail(lambda:mirror.deploy(home,r,check))
        print('PASS source mismatch, symlink and unknown destination refused')
        (targets[0]/'SKILL.md').write_text('name: sizlecut')
        mirror.deploy(home,r,check)
        for p in targets:
            old=list(p.parent.glob('.sizlecut-previous-*'))
            assert len(old)==1 and (old[0]/'.venv/keep').read_text()=='previous'
        print('PASS upgrade retains complete backups')
if __name__=='__main__':main()
