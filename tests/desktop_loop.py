"""Exercise the actual desktop PCM gain path with a shorter instrumental and a nonzero offset."""
from workflow import *
def short_tracks(names,root,folder):
    for name,items,why in source(names,root,folder):
        if items:
            items=items[:1]
            item=items[0]
            parent=folder/str(list(gate.catalog()).index(name))
            f=parent/item['file']
            with wave.open(str(f),'rb') as inp:
                inp.setpos(int(8.25*48000))
                raw=inp.readframes(12*48000)
            with wave.open(str(f),'wb') as out:
                out.setparams((1,2,48000,0,'NONE',''))
                out.writeframes(raw)
            item.update(sha256=prod.sha(f),bytes=f.stat().st_size)
            prod.write(parent/'observed.json',dict(source=name,completed=True,items=items))
        yield name,items,why
def exercise_loop(home):
    root,src=fixture(home)
    with contextlib.chdir(root),patch.object(engine.transcribe,'load_model',return_value=object()),patch.object(engine.transcribe,'transcribe',side_effect=speech),patch.object(engine,'browse',side_effect=short_tracks),patch.object(engine,'instrumental',return_value=True):
        e=engine.process(root,dict(action='start',episodes=[str(src)],length='15.3 seconds'))
        p=Path.cwd()
        try:
            result=engine.process(root,dict(action='approve',manifest=e['manifest'],turn='Approve these moments'))
        except Exception:
            print(load(p/'SEARCH.json')['rejected'])
            print((p/'run.log').read_text()[-900:])
            raise
        plan=load(p/'MUSIC_PLAN.json')
        assert plan['section']['loops'] and plan['music_start_s']>0 and plan['reel_duration_s']>12
        assert result['type']=='review' and load(p/'MUSIC_VERIFICATION.json')['pass']
        print('PASS desktop loop, 12 s bed, planned offset',plan['music_start_s'],'duration',plan['reel_duration_s'])
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as t:exercise_loop(Path(t).resolve())
