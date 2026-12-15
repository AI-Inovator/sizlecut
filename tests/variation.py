"""Complete the extra version proposed by workflow.py. No live pages or owner material."""
from workflow import *
import dashboard
def exercise_variation(home):
    root,src=fixture(home)
    if not (root/'active.json').exists():exercise(home)
    def call(action,**kw):
        with contextlib.chdir(root):return engine.process(root,dict(action=action,**kw))
    p=Path(load(root/'active.json')['path'])
    assert p.name=='v2'
    first=p.parent/'v1'
    original=prod.sha(first/'project_state.json')
    with patch.object(engine.transcribe,'load_model',return_value=object()),patch.object(engine.transcribe,'transcribe',side_effect=speech),patch.object(engine,'browse',side_effect=source),patch.object(engine,'instrumental',return_value=True):
        event=call('resume')
        if event['type']=='moments':
            # The only unused eligible recording in this fixture is the 145 BPM instrumental.
            audio(str(home/'preferred.wav'),145)
            with wave.open(str(home/'preferred.wav'),'rb') as inp:pcm=np.frombuffer(inp.readframes(inp.getnframes()),'<i2')
            with wave.open(str(home/'preferred.wav'),'wb') as out:
                out.setparams((1,2,48000,0,'NONE',''))
                out.writeframes(np.clip(pcm*1.45,-32000,32000).astype('<i2').tobytes())
            settings=dict(event['settings'],own=prod.sha(home/'preferred.wav'))
            event=call('approve',manifest=event['manifest'],turn='Approve these moments',settings=settings)
        assert event['version']==2
        assert event['ownMatched'] and event['type']=='review'
        assert event['credit'] and load(p/'MUSIC_VERIFICATION.json')['pass']
        second=load(p/'REVIEW.json')['rounds'][0]
        for prev in load(first/'REVIEW.json')['rounds']:
            assert prev['track_sha256']!=second['track_sha256']
            assert prev['captions'][0]!=second['captions'][0]
        assert not any(engine.editor.overlap(a,b) for a in load(first/'edit_manifest.json')['picked'] for b in load(p/'edit_manifest.json')['picked'])
        assert original==prod.sha(first/'project_state.json')
        print('PASS version 2 rendered with distinct recording, captions and clips, positive optional exact-file match, untouched version 1')
if __name__=='__main__':
    if len(sys.argv)>1:exercise_variation(Path(sys.argv[1]).resolve())
    else:
        with tempfile.TemporaryDirectory() as tmp:exercise_variation(Path(tmp).resolve())
