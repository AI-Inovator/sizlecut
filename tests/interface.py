"""Packaged dashboard, real local media and a small substitute for the Electron bridge."""
from workflow import *
import dashboard,monitor,base64
import time
from playwright.sync_api import expect, sync_playwright
def check(home):
    root,src=fixture(home)
    with patch.object(engine.transcribe,'load_model',return_value=object()),patch.object(engine.transcribe,'transcribe',side_effect=speech),contextlib.chdir(root):
        moments=engine.process(root,dict(action='start',episodes=[str(src)],length='15.3 seconds'))
    graph=monitor.generate(root,dict(paths=[str(src)],clips=moments['clips']))
    graph.pop('type')
    graph['folder']='My episodes'
    def url(p):return 'data:video/mp4;base64,'+base64.b64encode(p.read_bytes()).decode()
    graph['media'][0]['url']=url(src)
    v={k:dict(bytes=src.stat().st_size,url=url(src)) for k in ('instagram-reels','youtube-1080')}
    review=dict(moments,type='review',round=8,delivery_id='eight',track='Test',artist='Artist',license='CC BY',credit='x'*800,
       duration=15.3,bpm=120,peak=11,tone='reflective',timing=[.2,.1],questions=review_module.QUESTIONS,
       cues=[dict(text='Old',time=2,end=6)],chosen='Instrumental',musicStart=0)
    library=[dict(id='sample',thumb=graph['media'][0]['thumb'],version=1,name='Reel',length=15.3,changes='Automatic edit',status='Ready',date=1797296040000)]
    entry=(Path(os.environ.get('SIZLECUT_TEST_APP',scripts.parent/'Sizlecut.app')).resolve()/'Contents/Resources/app/index.html').as_uri()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ['SIZLECUT_BROWSER'],headless=True)
        for w,h in [(1480,900),(1024,680)]:
            p=browser.new_page(viewport={'width':w,'height':h});p.set_default_timeout(4500)
            errors=[];p.on('pageerror',lambda x:errors.append(str(x)))
            p.add_init_script("""window.sizlecut={observe:fn=>window.send=fn,act:d=>window.request=d,genres:async()=>("""+json.dumps(dashboard.FAMILIES)+"""),audio:async()=> 'my track.mp3', pick:async mode=>{window.picked=mode;return window.assets},show:key=>window.opened=key}""")
            p.goto(entry)
            p.evaluate('([a,v,l])=>{window.assets=a;window.files=v;window.reels=l}',[graph,v,library])
            def send(event):
                p.evaluate('e=>send({...assets,...e,videos:files,library:reels})',event)
                assert p.evaluate('document.body.scrollWidth<=innerWidth')
                assert p.evaluate("""[...document.querySelectorAll('#tabs button')].every(x=>x.scrollWidth<=x.clientWidth && x.scrollHeight<=x.clientHeight && x.getBoundingClientRect().right<=innerWidth)""")
            def click(t,sel='body'):p.locator(sel).get_by_text(t,exact=True).first.click()
            def tab(t):click(t,'#tabs')
            def button(t):click(t,'#actions')
            def menu():
                s=p.get_by_label('Music style',exact=True)
                assert s.input_value()=='Auto' and s.locator('optgroup').count()==14 and s.locator('option').count()==140
                assert s.locator('option').all_text_contents()==['Auto',*dashboard.FAMILY]
                return s
            assert p.locator('#primary').is_disabled()
            click('How to use');assert p.evaluate("window.opened==='guide'")
            p.locator('#choose').click()
            assert p.evaluate("window.picked==='files'")
            p.locator('#folders').click()
            assert p.evaluate("window.picked==='folders'")
            assert p.locator('#folder').inner_text()=='My episodes' and p.locator('#primary').is_disabled()
            assert p.locator('#controls .active').first.inner_text()=='Both'
            click('Use the two-minute default');assert p.locator('#primary').is_enabled()
            click('1:00');assert p.get_by_label('Reel length',exact=True).input_value()=='1:00'
            p.get_by_label('Reel length',exact=True).fill('15.3 seconds')
            p.locator('#primary').click()
            req=p.evaluate('request')
            assert req['length']=='15.3 seconds' and req['settings']['genre']=='Auto' and req['settings']['platform']=='both'
            send(dict(type='progress',message='Transcribing episode 1 of 2',elapsed=30,eta=120))
            assert 'elapsed' in p.locator('#empty').inner_text() and 'left in this episode' in p.locator('#empty').inner_text()
            send(moments);click('Approve these moments')
            assert p.evaluate('request.manifest')==moments['manifest']
            send(review)
            assert 'music included' in p.locator('#monitor').inner_text()
            click('Show in Finder');assert p.evaluate("window.opened==='folder'")
            click('Edit this reel','#controls');click('Keep 15.3 seconds')
            assert p.evaluate("request.kind==='copy' && request.delivery_id==='eight'")
            send(review)
            for i in range(4):p.get_by_text('Happy',exact=True).nth(i).click()
            click('Happy with everything')
            assert p.evaluate('request.round===8 && Object.values(request.answers).every(x=>x.happy)')
            print('PASS',w,'automatic owner steps without Customize',flush=True)
            send(moments);button('Customize it myself')
            click('Trim start');p.locator('#commit button').first.click();assert p.evaluate('request.clips[0].left===1')
            send(moments);click('→','#tools');p.locator('#commit button').first.click();assert p.evaluate('request.clips[0].id===1')
            send(moments);click('Drop','#tools');p.locator('#commit button').first.click();assert p.evaluate('request.clips.length===1')
            send(moments);tab('Music');menu().select_option('Smooth jazz');click('＋ Match a song on this Mac')
            click('Approve these moments');assert p.evaluate("request.settings.genre==='Smooth jazz'")
            send(review);tab('Music');menu()
            # Poll via the automation protocol. wait_for_function uses in-page eval.
            player=p.locator('#player')
            deadline=time.monotonic()+4.5
            while player.evaluate('video => video.readyState')<2:
                if time.monotonic()>=deadline:
                    raise AssertionError('The checked reel did not load a video frame')
                time.sleep(.05)
            p.locator('#play').click()
            expect(player).to_have_js_property('paused',False,timeout=4500)
            p.locator('#play').click();p.locator('#next').click()
            assert p.locator('#picture .clip img').count()==2
            assert p.evaluate("document.querySelector('#wave canvas').getContext('2d').getImageData(0,0,500,150).data.some(x=>x>0)")
            for k,n in [('16:9',16/9),('9:16',9/16)]:
                click(k);box=p.locator('#frame').bounding_box()
                assert abs(box['width']/box['height']-n)<.01,box
            if os.getenv('SCREEN'):p.screenshot(path=os.getenv('SCREEN')+str(w)+'.png')
            tab('Review')
            click('Happy','#controls')
            for i in range(1,4):p.get_by_text('Change it',exact=True).nth(i).click()
            menu().select_option('House');click('Faster')
            click('Change exact words');click('Large');click('Middle')
            p.get_by_role('button',name='Mint').click()
            p.locator('textarea').first.fill('My exact words!')
            click('Continue review');click('Apply my changes')
            options=p.evaluate('request.options')
            assert options['tempo']=='faster' and options['genre']=='House' and options['cues']['1']=='My exact words!' and options['highlight']=='#70FFD5' and options['font_size']==22 and options['placement']=='center'
            send(dict(review,type='accepted'));button('Different variation')
            assert p.locator('#primary').is_disabled()
            click('3:00');p.locator('#primary').click();assert p.evaluate("request.kind==='variation'&&request.length==='3:00'")
            send(dict(review,type='accepted'));button('Customize it myself');click('Keep 15.3 seconds');assert p.evaluate("request.kind==='copy'")
            send(dict(review,type='accepted'));button('Run it again');click('5:00');p.locator('#primary').click()
            assert p.evaluate("request.kind==='again'")
            send(moments);p.locator('#items').get_by_text('Play',exact=True).click();assert p.evaluate("request.action==='open'")
            send(dict(type='blocked',message='Hold'));click('Resume')
            assert p.evaluate("request.action==='resume'") and not errors,errors
            print('PASS',w,h,'unclipped labels, monitor, transport, library, edits, menus, answers, settings, versions')
            p.close()
        browser.close()
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as t:check(Path(t).resolve())
