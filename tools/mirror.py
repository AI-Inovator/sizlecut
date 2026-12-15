"""Stage and preflight both optional, local agent installs before switching either."""
from pathlib import Path
import fcntl, os, shutil, tempfile, subprocess, sys, uuid, json, hashlib, shlex
ROOT=Path(__file__).resolve().parents[1]

def files(src):
    return [Path(k) for k in ['SKILL.md','README.md','AGENTS.md','SCRIPT_REFERENCE.md','SECURITY.md','LICENSE']]+[
      f.relative_to(src) for folder in ('scripts','references') for f in sorted((src/folder).iterdir()) if f.suffix in ('.py','.md','.json')]

def preflight(stage):
    subprocess.run([str(stage/'runtime'),str(stage/'scripts/preflight.py')],check=True,timeout=180)
    for name,command in [('production','profiles'),('production','sources'),('verify_music','--help'),('review','--help')]:
        subprocess.run([str(stage/'runtime'),str(stage/('scripts/'+name+'.py')),command],
                       stdout=subprocess.DEVNULL,check=True,timeout=45)

def deploy(home,resources,check=preflight,src=ROOT):
    targets=[home/d/'skills'/'sizlecut' for d in ('.claude','.agents')]
    resources=resources.resolve(strict=True)
    for target in targets:
        for f in (target.parent.parent,target.parent,target,target/'scripts',target/'references'):
            if f.is_symlink() or f.exists() and not f.is_dir():raise ValueError('Unexpected installation path '+str(f))
        if target.exists() and (not (target/'SKILL.md').is_file() or 'name: sizlecut' not in (target/'SKILL.md').read_text().splitlines()):
            raise ValueError('Unrecognized existing folder '+str(target))
    entries=files(src)
    if 'Version: 3.0' not in (src/'SKILL.md').read_text().splitlines():raise ValueError('Release version mismatch')
    for f in entries:
        if not (src/f).is_file() or (src/f).is_symlink():raise ValueError('Incomplete release')
        if f.parts[0] in ('scripts','references') and (src/f).read_bytes()!=(resources/'engine'/f).read_bytes():
            raise ValueError('App and source versions differ')
    wrapper='''#!/bin/bash
set -eu
r='''+shlex.quote(str(resources))+'''
export SIZLECUT_MODEL="$r/model"
if [ ! -f "$SIZLECUT_MODEL/model.bin" ]; then
  export SIZLECUT_MODEL="$HOME/Library/Caches/Sizlecut/large-v3-turbo-4df90f75"
fi
export SIZLECUT_BROWSER="$r/browser/chrome-headless-shell"
export SSL_CERT_FILE="$r/python/lib/python3.12/site-packages/certifi/cacert.pem"
export PATH="$r/media/bin:/usr/bin:/bin" PYTHONUTF8=1 PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
export HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 HF_HUB_DISABLE_IMPLICIT_TOKEN=1 DO_NOT_TRACK=1
unset PYTHONPATH PYTHONHOME
exec "$r/python/bin/python3.12" -B "$@"
'''
    stages=[];backups=[];activated=[]
    try:
        for target in targets:
            target.parent.mkdir(parents=True,exist_ok=True)
            stage=Path(tempfile.mkdtemp(prefix='.sizlecut-new-',dir=target.parent))
            stages.append(stage)
            for f in entries:
                (stage/f).parent.mkdir(exist_ok=True)
                shutil.copy2(src/f,stage/f)
            (stage/'runtime').write_text(wrapper)
            (stage/'runtime').chmod(0o700)
            check(stage)
            if not all((stage/f).read_bytes()==(src/f).read_bytes() for f in entries):raise ValueError('Copy check failed')
        for stage,target in zip(stages,targets):
            if target.exists():
                if all((target/f).is_file() and not (target/f).is_symlink() and (stage/f).read_bytes()==(target/f).read_bytes()
                       for f in entries+[Path('runtime')]) and os.access(target/'runtime',os.X_OK):
                    check(target)
                    continue
                backup=target.with_name('.sizlecut-previous-'+uuid.uuid4().hex)
                target.rename(backup)
                backups.append((target,backup))
            stage.rename(target);activated.append((target,stage))
            check(target)
    except BaseException:
        for target,stage in reversed(activated):target.rename(stage)
        for target,backup in reversed(backups):backup.rename(target)
        raise
    finally:
        for stage in stages:
            if stage.is_dir():shutil.rmtree(stage)
    for _,backup in backups:print('Previous install retained at',backup)

if __name__=='__main__':
    if sys.platform!='darwin':sys.exit('macOS required')
    with (Path.home()/'.sizlecut-install.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        deploy(Path.home(),Path(sys.argv[1]))
    print('Both local agent runtimes passed preflight.')
