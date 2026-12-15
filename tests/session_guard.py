"""Network-free browser tests. Fake track pages are served only by interception."""
from pathlib import Path
import sys,asyncio,tempfile,subprocess
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from session import Visit,Skip,launch,async_playwright,permitted
import catalog
DOMAIN='music-session.invalid'
PAGE='https://'+DOMAIN+'/track'
async def main():
    assert not any(permitted(s,'mixkit.co') for s in ('https://alice@mixkit.co/test',
       'http://mixkit.co/', 'https://mixkit.co.evil.invalid','https://mixkit.co/%6cogin',
       'https://mixkit.co/file?email=foo','https://mixkit.co:4430/'))
    print('PASS origin, credentials, HTTPS, login, email and port')
    assert 'NCS' not in catalog.START
    assert not permitted('https://ncs.io/','ncs.io')
    assert not permitted('https://www.ncs.io/','ncs.io')
    try:await catalog.fetch(None,'NCS',None)
    except Skip as e:assert str(e)==catalog.NCS_HOLD
    else:raise AssertionError('live NCS request possible')
    print('PASS NCS blocked before network or browser context')
    data=subprocess.check_output(['ffmpeg','-v','error','-f','lavfi','-i','sine=frequency=283:duration=3',
        '-c:a','libmp3lame','-b:a','160k','-f','mp3','-'])
    async with async_playwright() as pw:
        browser=await launch(pw)
        async def scenario(label,html,after='',response=data):
            with tempfile.TemporaryDirectory() as td:
                path=Path(td)/'track.audio'
                async def fake(r):
                    if r.request.url==PAGE:
                        return await r.fulfill(content_type='text/html',body=html+f'<a id="download" href="/fixture.mp3" onclick="{after}">Free Download</a>')
                    if r.request.url=='https://'+DOMAIN+'/fixture.mp3':
                        return await r.fulfill(headers={'Content-Disposition':'attachment; filename="fixture.mp3"'},
                            content_type='audio/mpeg',body=response)
                    await r.abort()
                try:
                    async with Visit(browser,DOMAIN) as v:
                        await v.context.route('**/*',fake)
                        await v.open(PAGE)
                        await v.click(v.page.locator('#download'),path)
                    raise AssertionError('unexpected success '+label)
                except Skip as e:
                    assert not path.exists(),(label,e)
                    print('PASS',label,'abandoned',str(e)[:55])
        try:
            await scenario('email form','<form><input type=email></form>')
            await scenario('sign-in wall','Log in to download')
            await scenario('cookie question','<button>Accept all cookies</button>')
            await scenario('JS prompt','',"prompt('Continue?');return false")
            await scenario('permission','',"Notification.requestPermission();return false")
            await scenario('late modal','',"setTimeout(()=>document.body.innerHTML=\'<dialog open>Choice</dialog>\',50)")
            await scenario('form submit','<form id="gate"><button>Continue</button></form>',"document.forms[0].requestSubmit();return false")
            await scenario('HTML disguised as audio','',response=b'<html>wrong</html>'+data)
            await scenario('short response','',response=data[:120])
        finally:await browser.close()
if __name__=='__main__':asyncio.run(main())
