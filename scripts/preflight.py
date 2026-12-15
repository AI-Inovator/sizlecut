"""Exercise the actual installed media stack in a private disposable folder."""
import json,os,subprocess,sys,tempfile,asyncio
from pathlib import Path
from production import require, write
from verify_music import usable_catalog
from finish_reel import finish,probe
from session import async_playwright,launch

async def browser_check():
    async with async_playwright() as pw:
        browser=await launch(pw)
        try:
            page=await browser.new_page()
            await page.set_content('<title>Ready</title>')
            require(await page.title()=='Ready','browser check failed')
        finally:await browser.close()

def media_check():
    filters=subprocess.check_output(['ffmpeg','-hide_banner','-filters'],text=True)
    enc=subprocess.check_output(['ffmpeg','-hide_banner','-encoders'],text=True)
    for name in 'drawtext subtitles scale crop acrossfade xfade amix sidechaincompress aresample alimiter tpad atrim apad'.split():
        require(' '+name+' ' in filters,'missing filter '+name)
    for name in ('aac','libx264'):require(' '+name+' ' in enc,'missing encoder '+name)
    with tempfile.TemporaryDirectory(prefix='Sizlecut preflight ') as tmp:
        p=Path(tmp).resolve()
        subprocess.run(['ffmpeg','-v','error','-nostdin','-f','lavfi','-i','testsrc2=s=320x180:r=30:d=3',
           '-f','lavfi','-i','sine=frequency=500:duration=3','-c:v','libx264','-c:a','aac','-ac','2','-ar','48000',str(p/'body.mp4')],
           check=True,timeout=45)
        (p/'one.srt').write_text('1\n00:00:00,200 --> 00:00:02,400\nSizlecut\n',encoding='utf8')
        write(p/'cfg.json',dict(intro=dict(title='Start',duration=.6),outro=dict(title='End',duration=.6),
          captions_srt='one.srt',punch_ins=[dict(start=1,end=2,zoom=1.10)]))
        finish(p/'body.mp4',p/'cfg.json',p/'test.mp4')
        meta=probe(p/'test.mp4')
        require(meta['has_audio'] and abs(meta['duration']-4.2)<.05,'failed media self-test')
        subprocess.run(['ffmpeg','-v','error','-nostdin','-xerror','-i',str(p/'test.mp4'),'-f','null','-'],check=True,timeout=30)

def main():
    from catalog import START
    require(list(START)==list(usable_catalog()) and len(START)==15 and 'NCS' not in START,'source list differs from release')
    media_check()
    asyncio.run(browser_check())
    from transcribe import load_model
    load_model()
    print(json.dumps({'type':'healthy'}),flush=True)
if __name__=='__main__':main()
