"""Local desktop transitions, no network or model downloads."""
from workflow import *
def test(home):
    root,src=fixture(home)
    def call(action,**payload):
        with contextlib.chdir(root):return engine.process(root,dict(action=action,**payload))
    with patch.object(engine.transcribe,'load_model',return_value=object()),patch.object(engine.transcribe,'transcribe',side_effect=speech) as trans:
        blocked(lambda:call('start',episodes=[str(src)],length=''))
        assert not (root/'active.json').exists()
        blocked(lambda:call('start',episodes=[str(src)],length='Use the two-minute default'))
        p=Path(load(root/'active.json')['path'])
        intake=prod.read(p/'INTAKE.json')
        assert intake['target_duration_source']=='defaulted' and intake['owner_turn']=='Use the two-minute default' and intake['target_duration_s']==120
        e=call('length',length='15.3 seconds')
        assert e['type']=='moments'
        assert prod.read(p/'INTAKE.json')['target_duration_source']=='asked'
        assert prod.read(p/'project_state.json')['owner_turn']=='15.3 seconds'
        m=call('change',manifest=e['manifest'],swap=[0],note='children')
        assert m['manifest']!=e['manifest'] and m==call('resume')
        assert not (p/'MOMENTS.json').exists()
        assert trans.call_count==1
        print('PASS silence blocked, explicit default, length change after insufficient material, one swap, one transcription')
        with contextlib.chdir(p):
            req=dict(options={},answers={k:dict(happy=k not in ('overall','captions','music','music_clipping_placement'),notes='') for k in review_module.QUESTION_KEYS})
            state=load('project_state.json')
            save('MUSIC_PLAN.json',dict(track_peak_at_reel_s=10,reel_duration_s=15.3))
            changes=engine.feedback.revisions(state,req,dict(round=1),dict(hash='abc',path='x',bpm=135))
            assert changes['caption_preferences']['placement']=='lower_third' and changes['repick']
            assert changes['music_preferences']['placement']['target_peak_s']<10 and changes['treatment']==1
            print('PASS autonomous revision for all four faults with no additional steering')
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:test(Path(tmp).resolve())
