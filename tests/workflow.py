"""Offline desktop production exercise. Only speech and catalog responses are fixtures."""
from regression import *
import engine, contextlib, review as review_module
from unittest.mock import patch

def speech(model,path):
    phrases=['Nobody realized the mountain village had hidden an entire railway station underground.',
             'Every bright summer morning the children collected shells along the quiet beach.',
             'Our biggest discovery changed how scientists understood the ancient bronze tools.',
             'The orchestra started playing just as the evening rain stopped falling outside.']
    parts=[]
    for j,text in enumerate(phrases):
        w=text.split()
        t=j*6+.3
        words=[dict(start=t+4.9*i/len(w),end=t+4.9*(i+1)/len(w),word=x,probability=.96) for i,x in enumerate(w)]
        parts.append(dict(start=t,end=t+4.9,text=text,words=words))
    return dict(segments=parts,duration=24,language='en')

def source(names,root,folder):
    for name in names:
        if name!='Incompetech':
            yield name,[],'fixture unavailable'
            continue
        dst=folder/str(list(gate.catalog()).index(name))
        dst.mkdir()
        items=[]
        for i,bpm in enumerate((120,135,145)):
            f=dst/f'{i:02}.audio'
            audio(str(f),bpm)
            if i:
                with wave.open(str(f),"rb") as inp:pcm=np.frombuffer(inp.readframes(inp.getnframes()),"<i2")
                with wave.open(str(f),"wb") as out:
                    out.setparams((1,2,48000,0,"NONE",""))
                    out.writeframes(np.clip(pcm*1.45,-32000,32000).astype("<i2").tobytes())
            title='Test instrumental '+str(bpm)+' with a particularly long descriptive name for the test recording'
            items.append(dict(title=title,artist='Kevin MacLeod',source=name,file=f.name,sha256=prod.sha(f),bytes=f.stat().st_size,
                page='https://incompetech.com/test-fixture',file_url='https://incompetech.com/test-fixture.mp3',
                terms_url='https://incompetech.com/test-fixture',terms='CC BY 4.0',license='CC BY 4.0',route='direct',
                transport='direct',credit=title+' by Kevin MacLeod',
                observation=title+' drums synth dance Attribution Code Kevin MacLeod (incompetech.com) CC BY 4.0 https://creativecommons.org/licenses/by/4.0/'))
        prod.write(dst/'observed.json',dict(source=name,completed=True,items=items))
        yield name,items,None

def fixture(home):
    root=home/'Productions'
    root.mkdir(exist_ok=True)
    src=home/'Show Episode 1.mp4'
    if not src.exists():
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=384x216:rate=10:duration=24',
          '-f','lavfi','-i','flite=text=We travel around the world looking for good stories. This week we met an amazing family who changed our minds. Join us today to hear their story.',
          '-af','aresample=48000,volume=0.65,aloop=loop=-1:size=300000','-t','24','-ac','2','-metadata','show=Travel',str(src)],check=True)
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=purple:size=128x128','-frames:v','1',str(home/'logo.png')],check=True)
    return root,src

def exercise(home):
    root,src=fixture(home)
    def call(action,**opts):
        with contextlib.chdir(root):return engine.process(root,dict(action=action,**opts))
    def reply(event,changes=(),**options):
        return call('answer',round=event['round'],delivery_id=event['delivery_id'],door='Apply my changes' if changes else 'Happy with everything',
              answers={key:dict(happy=key not in changes,notes='') for key in review_module.QUESTION_KEYS},options=options)
    with patch.object(engine.transcribe,'load_model',return_value=object()),patch.object(engine.transcribe,'transcribe',side_effect=speech) as trans,patch.object(engine,'browse',side_effect=source),patch.object(engine,'instrumental',return_value=True):
        if not (root/'active.json').exists():
            e=call('start',episodes=[str(src)],length='15.3 seconds')
            assert e['type']=='moments' and len(e['clips'])==2
            assert call('resume')==e
            p=Path(load(root/'active.json')['path'])
            assert not (p/'MOMENTS.json').exists() and not (p/'work/body.mp4').exists()
            blocked(lambda:call('approve',manifest='wrong',turn='Approve these moments'))
            assert prod.read(p/'edit_manifest.json')['clean']==[]
            print('PASS genuine intake, pause, resume, stale approval, speech-safe fade')
            # Interrupt at three boundaries, relaunching through the same active marker.
            with patch.object(engine,'cut',side_effect=KeyboardInterrupt):
                try:call('approve',manifest=e['manifest'],turn='Approve these moments')
                except KeyboardInterrupt:pass
                else:raise AssertionError('no cut interruption')
            selected=prod.sha(p/'selection.json')
            with patch.object(engine,'browse',side_effect=AssertionError('re-sourced')),patch.object(engine,'mix',side_effect=KeyboardInterrupt):
                try:call('resume')
                except KeyboardInterrupt:pass
                else:raise AssertionError('no mix interruption')
            saved=prod.fingerprints([p/'work/body.mp4',p/'work/pre.mp4',p/'MOMENTS.json'])
            with patch.object(engine,'cut',side_effect=AssertionError('recut')),patch.object(engine,'deliver',side_effect=KeyboardInterrupt):
                try:call('resume')
                except KeyboardInterrupt:pass
                else:raise AssertionError('no delivery interruption')
            with patch.object(engine,'mix',side_effect=AssertionError('remixed')):
                e=call('resume')
            prod.unchanged(saved)
            assert prod.sha(p/'selection.json')==selected
            print('PASS interruption after selection, premix and master with unchanged verified artifacts')
        else:
            p=Path(load(root/'active.json')['path'])
            e=call('resume')
        if e.get('round')==1:
            assert e==call('resume') and e['type']=='review'
            from types import SimpleNamespace
            blocked(review_module.advance,p,SimpleNamespace(command='check'))
            with change(p/'exports/round-0001/instagram-reels.mp4',b'corrupt'):
                blocked(call,'resume')
            assert e==call('resume')
            assert len(e['questions'])==4
            # The exact reviewed files must also pass the independent desktop process.
            if shutil.which('node'):
                subprocess.run(['node','-e',"require(process.argv[1]).release(process.argv[2],process.argv[3]).catch(e=>{console.error(e);process.exit(1)})",
                   str(scripts.parent/'desktop/check.cjs'),str(root),e['directory']],check=True)
            print('PASS altered delivered video refused on resume and open review cannot close')
            assert len(load(p/'SEARCH.json')['attempts'])==16
            assert load(p/'branding.json')['logo']
            assert len(e['credit'])>64 and 'Test instrumental' not in str(load(p/'work/finish.json'))
            print('PASS single-source exhaustion, long credit, actual pair, restored review')
            e=reply(e,['captions'],placement='top',density='dense',cues={'1':'These are my exact words.'})
        if e.get('round')==2:
            assert e['cues'][0]['text']=='These are my exact words.'
            prior=e
            e=reply(e,['music'],tempo='faster',styles=['dance'])
            assert prior['bpm']<e['bpm'] and prior['cues']==e['cues']
            print('PASS caption overrides, faster measurement, preserved approved captions')
        if e.get('round')==3:
            prior=e
            e=reply(e,['music_clipping_placement'],move='earlier')
            assert e['track']==prior['track'] and e['peak']<prior['peak']
            print('PASS same-track placement revision')
        if e.get('round')==4:
            accepted=reply(e)
            assert accepted['type']=='accepted'
            if shutil.which('node'):
                subprocess.run(['node','-e',"require(process.argv[1]).release(process.argv[2],process.argv[3]).catch(e=>{console.error(e);process.exit(1)})",
                   str(scripts.parent/'desktop/check.cjs'),str(root),accepted['directory']],check=True)
            assert call('resume')['type']=='accepted'
            assert load(p/'REVIEW.json')['status']=='complete'
            prior_hash=prod.sha(p/'project_state.json')
            assert call('done')['type']=='home'
            e=call('start',episodes=[str(src)],length='15.3 seconds')
            assert e['type']=='moments' and e['version']==2
            assert trans.call_count<=1
            p2=p.parent/'v2'
            state=load(p2/'project_state.json')
            assert state['caption_preferences']['placement']=='top' and state['music_preferences']['styles']==['dance']
            assert all(not engine.editor.overlap(a,b) for a in state['excluded'] for b in load(p2/'edit_manifest.json')['picked'])
            assert prod.sha(p/'project_state.json')==prior_hash
            print('PASS closure, separate v2, preferences, cached speech, no repeated moments')
            (root/'active.json').unlink()
            assert call('resume')==e
            print('PASS missing active pointer rebuilt from unique unfinished project')
if __name__=='__main__':
    if len(sys.argv)>1:exercise(Path(sys.argv[1]).resolve())
    else:
        with tempfile.TemporaryDirectory() as t:exercise(Path(t).resolve())
