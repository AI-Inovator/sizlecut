"""Worker-level dashboard acceptance checks with actual FFmpeg and synthetic catalog evidence."""
from workflow import *
import dashboard as panel,monitor
def listed(names,root,folder):
    for name,items,why in source(names,root,folder):
        if items:
            for item in items:item['observation']+=' House'
            parent=folder/str(list(gate.catalog()).index(name))
            prod.write(parent/'observed.json',dict(source=name,completed=True,items=items))
        yield name,items,why
def test(home):
    root,src=fixture(home)
    def call(action,**payload):
        with contextlib.chdir(root):return engine.process(root,dict(action=action,**payload))
    def checked_reel(event):
        subprocess.run(['node','-e',"require(process.argv[1]).release(process.argv[2],process.argv[3]).catch(e=>{console.error(e);process.exit(1)})",
              str(scripts.parent/'desktop/check.cjs'),str(root),event['directory']],check=True)
    with patch.object(engine.transcribe,'load_model',return_value=object()),patch.object(engine.transcribe,'transcribe',side_effect=speech),patch.object(engine,'browse',side_effect=listed),patch.object(engine,'instrumental',return_value=True):
        if not (root/'active.json').exists():
            e=call('start',episodes=[str(src)],length='15.3 seconds',settings={'genre':'Auto','platform':'both'})
            p=Path(load(root/'active.json')['path'])
            assert not (p/'MOMENTS.json').exists()
            assets=monitor.generate(root,dict(paths=[str(src)],clips=e['clips']))
            assert len(assets['strips'])==2 and all(assets['strips']) and max(assets['wave']) and assets['media'][0]['thumb']
            print('PASS local thumbnails, real filmstrips and audio peaks',flush=True)
            e=call('approve',turn='Approve these moments',manifest=e['manifest'])
        else:
            p=Path(load(root/'active.json')['path'])
            e=call('resume')
        if e['type']=='review' and e['round']==1:
            checked_reel(e)
            opts=dict(genre='House',tempo='faster',placement='center',highlight='#70FFD5',font_size=22,cues={'1':'A bright green caption.'},platform='youtube')
            e=call('answer',round=1,delivery_id=e['delivery_id'],door='Apply my changes',options=opts,
               answers={k:dict(happy=k not in ('captions','music'),notes='') for k in review_module.QUESTION_KEYS})
        if e['type']=='review':
            checked_reel(e)
            assert e['round']==2 and e['cues'][0]['text']=='A bright green caption.'
            assert e['settings']['highlight']=='#70FFD5' and e['settings']['placement']=='center'
            assert e['settings']['platform']=='youtube' and e['settings']['font_size']==22
            assert e['chosen']=='House' and e['bpm']>120
            print('PASS caption color, size and position, House selection and platform in reverified round',flush=True)
            e=call('answer',round=e['round'],delivery_id=e['delivery_id'],door='Happy with everything',options={'platform':'instagram'},
                answers={k:dict(happy=True) for k in review_module.QUESTION_KEYS})
        checked_reel(e)
        assert e['settings']['platform']=='instagram'
        state=load(p/'project_state.json')
        assert load(root/'Preferences'/state['scope'])['platform']=='instagram'
        v1=panel.library(root)[0]
        assert v1['status']=='Ready' and 'Updated captions' in v1['changes']
        assert call('new')['type']=='home'
        assert call('open',key=v1['id'])==e
        blocked(lambda:call('open',key='../'))
        assert call('resume')==e
        print('PASS library switch, saved settings and verified reopen',flush=True)
        with contextlib.chdir(p):
            graph=monitor.generate(root,dict(rows=state['episodes'],song=load('MUSIC_STATUS.json')['track']['file'],offset=e['musicStart'],duration=e['duration'],clips=e['clips'],output=str(Path(e['directory'])/'youtube-1080.mp4'),key=v1['id']))
            assert max(graph['wave']) and len(graph['wave'])==4096
            item=load('transfer.json')['recording']
            wrong=dict(state['music_preferences'],genre='Techno',styles=['electronic'])
            blocked(panel.check_track,item,wrong)
            blocked(panel.check_track,item,dict(state['music_preferences'],excluded_tracks=[item['sha256']]))
            assert prod.read('MUSIC_VERIFICATION.json')['pass']
        result=call('start',kind='copy',origin=1,episodes=[str(src)],length='15.3 seconds',replaceSong=True)
        p2=p.parent/'v2'
        assert result['clips']==e['clips']
        assert load(p/'transfer.json')['recording']['sha256'] in load(p2/'project_state.json')['music_preferences']['excluded_tracks']
        for op in [[dict(id=1),dict(id=0)],[dict(id=0,left=2),dict(id=1,right=3)],[dict(id=0)]]:
            old=result['manifest']
            with contextlib.chdir(p2):calc=panel.recut(load('edit_manifest.json'),op)
            d=round(5+calc['body_frames']/30,3)
            result=call('edit',manifest=old,clips=op,length=str(d)+' seconds')
            assert result['manifest']!=old and result==call('resume') and not (p2/'MOMENTS.json').exists()
            blocked(lambda:call('approve',manifest=old,turn='Approve these moments'))
        assert len(result['clips'])==1 and load(p2/'INTAKE.json')['target_duration_s']==d
        before=prod.fingerprints([p/'project_state.json',p/'REVIEW.json',p/'MUSIC_VERIFICATION.json'])
        rendered=call('approve',manifest=result['manifest'],turn='Approve these moments',settings={'genre':'Auto'})
        assert rendered['type']=='review' and rendered['version']==2
        checked_reel(rendered)
        prod.unchanged(before)
        blocked(lambda:call('start',kind='copy',origin=2,episodes=[str(src)],length=str(d)+' seconds',delivery_id='stale'))
        print('PASS authorized copy, different music, reorder, trim, drop, revised duration and stale approval rejection')
        assert len(panel.library(root))==2
        draft=call('start',kind='copy',origin=2,episodes=[str(src)],length=str(d)+' seconds',delivery_id=rendered['delivery_id'])
        assert draft['type']=='moments' and draft['version']==3 and draft['clips']==rendered['clips']
        assert not (p2/'ACCEPTED.json').exists()
        for style in panel.FAMILY:
            a=dict(caption_preferences={},music_preferences={})
            panel.apply(a,{'genre':style})
            mp=a['music_preferences']
            panel.check_track(dict(observation=style,sha256='test'),mp)
            blocked(panel.check_track,dict(observation='Piano instrumental',sha256='test'),mp)
        blocked(panel.apply,a,{'genre':'not in taxonomy'})
        print('PASS 139 style bindings and 139 off-style refusals')
if __name__=='__main__':
    if len(sys.argv)>1:test(Path(sys.argv[1]).resolve())
    else:
        with tempfile.TemporaryDirectory() as t:test(Path(t).resolve())

def picker_test():
    from types import SimpleNamespace
    assert monitor.cloud_only(Path('.sample.mp4.icloud'),SimpleNamespace(st_flags=0))
    assert monitor.cloud_only(Path('sample.mp4'),SimpleNamespace(st_flags=0x40000000))
    with tempfile.TemporaryDirectory() as d:
        base=Path(d).resolve()
        root=base/'Productions'
        root.mkdir()
        folder=base/'shows'
        folder.mkdir()
        paths=[]
        for j,name in enumerate(['one.mp4','two.MP4','three.cut.Mp4','four temp.mp4']):
            f=folder/name
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=s=240x120:r=15:d=1','-f','lavfi','-i',
                            f'sine=frequency={370+j*20}:duration=1','-c:a','aac','-c:v','libx264',str(f)],check=True)
            paths.append(str(f))
        (folder/'.waiting.mp4.icloud').touch()
        (folder/'broken.mp4').write_bytes(b'bad video')
        (folder/'alias.mp4').symlink_to(paths[0])
        for selection in (paths,[str(folder)]):
            result=monitor.pick(root,selection)
            assert sorted(result['accepted'])==sorted(paths) and len(result['media'])==4
            assert all(m['name']==Path(f).name for m,f in zip(result['media'],result['accepted']))
        assert all(any(k in warning for warning in result['skipped']) for k in ['waiting','broken','alias'])
        print('PASS placeholders, mixed extensions, compound names, four valid MP4s retained with bad neighbors')
if __name__=='__main__':picker_test()
