"""Offline installer simulation for Linux. Never run system package managers."""
from pathlib import Path
import os, sys, tempfile, subprocess, json, re, shlex, platform
assert platform.system()=="Linux"
assert not any(Path(prefix+"/bin/brew").exists() for prefix in ["/usr/local","/opt/homebrew"])
root=Path(__file__).resolve().parents[1]
manifest=re.search(r"RELEASE_FILES=\((.*?)\)",(root/"install.sh").read_text(),re.S)[1].split()
assert sorted(s for s in manifest if s.endswith(".py"))==sorted("scripts/"+p.name for p in (root/"scripts").glob("*.py"))
def executable(path,code):
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_text("#!/bin/bash\nset -e\n"+code+"\n")
    path.chmod(0o755)
with tempfile.TemporaryDirectory() as tmp:
    home=Path(tmp)
    env=dict(os.environ,HOME=tmp,PATH=str(home/"bin")+":"+os.environ["PATH"],PYTHONDONTWRITEBYTECODE="1")
    for name in ("claude","brew"):
        executable(home/"bin"/name,"exit 0")
    for name in ("curl","git"):
        executable(home/"bin"/name,"exit 99")
    executable(home/"bin/uname",'if [[ "$1" == -s ]]; then echo Darwin; else echo arm64; fi')
    executable(home/"bin/python3",'''[[ "$1" == "-m" && "$2" == "venv" ]]
mkdir -p "$3/bin"
cp "$HOME/bin/pythonstub" "$3/bin/python"''')
    executable(home/"bin/pythonstub",'''if [[ "$1" == -m && "$2" == pip ]]; then exit 0; fi
exec '''+shlex.quote(sys.executable)+' "$@"')
    dirs=[home/part/"skills/sizlecut" for part in (".claude",".agents")]
    for mode in ("clean","upgrade from simulated older layout","repeat"):
        if mode.startswith("upgrade"):
            for d in dirs:
                for f in ("production","review"):
                    (d/"scripts"/(f+".py")).unlink()
                (d/"SKILL.md").write_text("---\nname: sizlecut\n---\nVersion 2.6\n")
                (d/".venv/keep").write_text("retain")
        subprocess.run(["bash",str(root/"install.sh")],env=env,check=True,capture_output=True)
        for d in dirs:
            assert all((d/f).read_bytes()==(root/f).read_bytes() for f in manifest)
            if mode!="clean":
                assert (d/".venv/keep").read_text()=="retain"
                assert any("2.6" in old.read_text() for old in d.glob(".release-backup.*/SKILL.md"))
            vocab=json.loads(subprocess.check_output([str(d/".venv/bin/python"),str(d/"scripts/production.py"),"profiles"],env=env))
            manual=(d/"SCRIPT_REFERENCE.md").read_text().split("**Profile vocabulary")[1].split("**Owner-supplied")[0]
            for name in vocab["canonical"]+list(vocab["aliases"]):
                assert "`"+name+"`" in manual,name
            print("PASS",mode,d.relative_to(home),len(manifest),"runtime files",len(vocab["canonical"]),"profiles",len(vocab["aliases"]),"aliases")
