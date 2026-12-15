"""Offline negative production tests. No network, real episodes, media or credentials."""
import io,json,sys,tempfile,contextlib,os
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import engine,production,transcribe
from verify_music import usable_catalog
from rights import assess
def expect_block(fn):
    try:fn()
    except (ValueError,KeyError,FileNotFoundError):return
    raise AssertionError('unsafe success')
def exhaustion():
    visited=[]
    def nothing(group,root,folder):
        for k in group:
            visited.append(k)
            yield k,[],'live page showed a prompt'
    with tempfile.TemporaryDirectory() as td,contextlib.chdir(td):
        root=Path(td)
        with patch.object(engine,'browse',side_effect=nothing),patch.object(engine,'assemble',side_effect=AssertionError('render attempted')) as render:
            expect_block(lambda:engine.select_music({},None,root,dict(iteration=1,music_preferences={})))
            assert visited==list(usable_catalog()) and "NCS" not in visited and not render.called
        assert production.read(root/'MUSIC_STATUS.json')['state']=='BLOCKED'
        assert not (root/'READY.json').exists()
        expect_block(lambda:engine.fresh(root,[],{'length':'20 seconds'}))
        expect_block(lambda:engine.fresh(root,['absent.mp4'],{'length':'20 seconds'}))
        print('PASS 15 eligible sources exhausted, NCS excluded, missing inputs, no release')

def receipt():
    sample=dict(title='Test',artist='Kevin MacLeod',source='Incompetech',
        route='direct',transport='direct',page='https://incompetech.com/test',
        terms_url='https://incompetech.com/test',file_url='https://incompetech.com/test.mp3',
        terms='CC BY 4.0',license='CC BY 4.0',credit='Test by Kevin MacLeod',
        observation='Test Attribution Code Kevin MacLeod (incompetech.com) CC BY 4.0 https://creativecommons.org/licenses/by/4.0/')
    assert 'Edited and mixed' in assess(sample)
    for key,bad in [('terms','CC BY-NC 4.0'),('terms','CC BY 4.0 no modifications'),
                    ('observation','free'),('source','NCS'),('source','Unknown'),('route','live'),
                    ('file_url','https://someone@incompetech.com/test'),('terms_url','https://example.org'),
                    ('credit',''),('title','Some other file'),('artist','Someone else')]:
        expect_block(lambda:assess({**sample,key:bad}))
    print('PASS incompatible terms, unlisted source, wrong route, origin, credit and identity')
def local():
    for event in ['socket.getaddrinfo','socket.connect','socket.sendto','socket.bind']:
        try:transcribe.offline(event,())
        except PermissionError:continue
        raise AssertionError(event)
    try:transcribe.offline('import',('onnxruntime',))
    except ImportError:pass
    else:raise AssertionError('VAD import allowed')
    print('PASS offline audit-hook decision for sockets and excluded VAD runtime')
if __name__=='__main__':exhaustion();receipt();local()
