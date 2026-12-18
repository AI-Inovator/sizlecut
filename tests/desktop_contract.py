"""Positive and adversarial fixtures for the desktop contract. No live rights decisions."""
from regression import *
import feedback,rights,engine,editor
def grants():
    cases=[
    ('Mixkit','Mixkit Free License','Stock Music Free License. Edit for commercial projects, YouTube and social media. No attribution required.','/license/'),
    ('Pixabay Music','Pixabay Content License','Content License worldwide royalty-free right to download, use, copy, modify or adapt the Content for commercial or non-commercial purposes. Cannot sell or distribute alone. Combination of images, videos, audio is not Standalone.','/service/terms/'),
    ('StreamBeats','StreamBeats License','StreamBeats perpetual commercial video license. Edit and monetize videos on YouTube and Instagram. No attribution required.','/licensing/'),
    ('Open Music Archive','Public Domain','Recording and composition in public domain worldwide.','/one'),
    ('Free Music Archive','CC0 1.0','CC0 1.0','/one'),
    *[('Free Stock Music','CC BY '+v,'CC BY '+v,'/one') for v in ('2.0','2.5','3.0','4.0')]]
    for source,kind,terms,url in cases:
        row=gate.usable_catalog()[source]
        base='https://'+row['domain']
        title='A very long recording title that will not fit on a small card but is still eligible'
        item=dict(source=source,license=kind,title=title,artist='Artist',observation=title+' by Artist License: '+kind,
            terms=terms,credit=title+' by Artist',transport='direct' if row['tier']==1 else 'browser-download',
            route=row['route'],page=base+'/song',file_url=base+'/song.mp3',terms_url=base+url,sha256='a'*64)
        text=rights.license_text(item,'2026-12-14')
        gate.documented_license(text,'agent',title,item['sha256'])
        for deny in ('CC BY-NC','CC BY-SA','CC BY-ND','no editing','no trimming','Content ID registered','no commercial use','not for commercial use','commercial use is not allowed','not licensed for Instagram'):
            blocked(rights.assess,dict(item,terms=terms+' '+deny))
        blocked(rights.assess,dict(item,terms='Free'))
        blocked(rights.assess,dict(item,observation='Free'))
        blocked(rights.assess,dict(item,terms_url='https://example.org/other'))
        blocked(rights.assess,dict(item,credentials=True,route='blocked'))
        print('PASS',kind,'positive and negative evidence')
def controls():
    assert feedback.length('Use the two-minute default') is None
    for t in ('1:30','90 seconds','1.5 minutes','90'):assert feedback.length(t)==90
    for invalid in ('','sure','default','-1','7:60'):blocked(feedback.length,invalid)
    for old in ('desktop','defaulted','asked'):
        blocked(prod.intake,dict(mode='desktop',target_duration_s=120,target_duration_source=old,question=None,
                                 owner_turn=None,run_id='a',input_set='b',intake_audio=[]))
    prefs={}
    feedback.steer(prefs,{},'More upbeat, faster, less corporate, electro and country',dict(hash='a',path='b',bpm=110))
    assert prefs['directions']==['more upbeat dance'] and prefs['styles']==['country','electro']
    assert prefs['relative_tempo']['direction']=='faster' and 'corporate' in prefs['avoid']
    for t in ('increase the tempo','speed it up','slow it down','slower'):
        feedback.steer(prefs,{},t,dict(hash='a',path='b',bpm=110))
        assert prefs['relative_tempo']['direction']==('slower' if 'slow' in t else 'faster')
    assert feedback.placement({},'start at 0:18, put the peak on the reveal at 0:42, skip 0:08 through 0:12',{})==dict(
        music_start_forced=18,target_peak_s=42,excluded_sections=[[8,12]])
    print('PASS closed intake, canonical profiles, relative tempo and placement phrases')
    c=dict(source='episode',transcript='t',lo=0,hi=90,quote='q',why='a',lead=.2,tail=.2,score=1)
    assert editor.layout([c,c])[1]==177 and editor.layout([dict(c,tail=.02),c])[2]==[1]
    print('PASS silence handles and clean spoken join')
if __name__=='__main__':grants();controls()

def boundaries():
    from workflow import fixture,speech
    from unittest.mock import patch
    with tempfile.TemporaryDirectory() as d:
        root,src=fixture(Path(d))
        entry=dict(path=str(src),transcript=root/'words.json',duration=24)
        transcript=speech(None,src)
        save(entry['transcript'],transcript)
        clips=editor.candidates(entry)
        assert len(clips)==4
        for clip in clips:
            s=next(s for s in transcript['segments'] if s['text']==clip['quote'])
            assert clip['lo']/30+.1<s['start'] and clip['hi']/30-.1>s['end']
            print('CUT',clip['lo']/30,clip['hi']/30,s['start'],s['end'],s['text'])
        with patch.object(editor,'pauses',return_value=[]):
            assert not editor.candidates(entry)
        transcript['segments'][0]['words'][-1]['word']='because'
        transcript['segments'][2]['words'][-1]['word']='Dr.'
        save(entry['transcript'],transcript)
        assert not editor.candidates(entry)
        print('PASS no arbitrary gap, abbreviation or speech-only boundary accepted')

if __name__=='__main__':boundaries()
