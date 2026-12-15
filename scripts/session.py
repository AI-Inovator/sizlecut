"""One anonymous, short-lived music-site visit. No profile, cookies from disk or user input."""
from pathlib import Path
import asyncio
import os
import re
import hashlib
import subprocess
import tempfile
import json
from urllib.parse import urlsplit, urljoin, unquote
from playwright.async_api import async_playwright

LIMIT = 48 << 20
BARRIER = re.compile(r'(?i)(?:^|/)(?:login|auth|sign[-_]?in|signup|register|consent|checkout|captcha|challenge)(?:[/?#.]|$)|[?&](?:password|email|token|api[_-]?key|session|auth|access_token)=')
# Monitor mutations starting before the first page script. A transient prompt poisons
# this context even if it removes itself. Never click a dismiss/consent button.
GUARD = r"""
(() => {
 let stopped = false;
 const stop = why => {
   if (stopped) return;
   stopped = true;
   window.__sizlecutStop(why);
   window.stop();
 };
 const visible = e => {
   let s=getComputedStyle(e);
   return e.getClientRects().length && s.visibility!=='hidden' && s.display!=='none';
 };
 const check = () => {
  if(stopped || !document.documentElement) return;
  const danger = 'dialog[open], .modal.show, .modal.is-active, .popup.open, [aria-modal=true], [role=dialog], [role=alertdialog], input[type=password],input[type=email],input[autocomplete=username], input[autocomplete=one-time-code], input[placeholder*="email" i], [id*="consent-banner" i], [class*="cookie-banner" i], [id*="cookie-banner" i], [id*="onetrust-banner" i], iframe[src*="captcha"], [class*="paywall" i], [data-sitekey]';
  for(const el of document.querySelectorAll(danger)) if(visible(el)) return stop('visible prompt');
  let text = (document.body?.innerText||'').slice(0,120000);
  if(/verify (you are|that you are|you.re) (a )?human|checking your browser|access denied|enable cookies to continue|just a moment\.\.\.|(?:sign in|log in|join|register|create (?:an? )?account|subscribe|enter (?:your )?e[- ]?mail) (?:is required |first )?(?:to|before you can) (?:continue|download|access|unlock|proceed)|enter your e-?mail address|accept (?:all )?cookies|allow all cookies|we (?:use|value) cookies|please (?:log in|sign in|register|subscribe)|accept and continue|agree and (?:continue|download)|confirm your age|are you (?:sure|over)|complete the captcha/i.test(text)) return stop('page asks for action');
  for(const e of document.querySelectorAll('div,section,aside,form')) {
   if(!e.querySelector('input,button,[role=button]') || !visible(e)) continue;
   let s=getComputedStyle(e);
   if(s.position==='fixed' && e.getBoundingClientRect().height>80 && !e.closest('header,nav') && /cookie|consent|newsletter|subscribe|sign in|agree|confirm|allow|accept|e-?mail|continue|unlock|dismiss|verify|download|decline|choose|allow|close/i.test(e.innerText||'')) return stop('overlay');
  }
 };
 window.addEventListener('beforeunload',check);
 for (const type of ['submit','dragover','drop','beforeinstallprompt']) addEventListener(type,e=>{e.preventDefault();stop('form or upload')},true);
 for (const prop of ['alert','confirm','prompt','print','open','showOpenFilePicker','showSaveFilePicker','showDirectoryPicker'])
  try {Object.defineProperty(window,prop,{value:()=>{stop('browser prompt');return null}})}catch{}
 for(const [owner,prop] of [[window.Notification,'requestPermission'],[navigator.geolocation,'getCurrentPosition'],[navigator.geolocation,'watchPosition'],[navigator.mediaDevices,'getUserMedia'],[navigator.credentials,'get'],[navigator.credentials,'create'],[navigator.clipboard,'readText']]) if(owner)
  try {Object.defineProperty(owner,prop,{value:()=>{stop('permission request');return Promise.reject(Error('blocked'))}})}catch{}
 let scheduled=false;
 new MutationObserver(()=>{if(!scheduled){scheduled=true;queueMicrotask(()=>{scheduled=false;check()})}}).observe(document,{subtree:true,childList:true,attributes:true,characterData:true});
 addEventListener('DOMContentLoaded',check);setInterval(check,150);
 Object.defineProperty(window,'__sizlecutCheck',{value:()=>{check();return !stopped}});
})();
"""
class Skip(ValueError):
    pass

def permitted(url, domain):
    try:
        u=urlsplit(url)
        host=u.hostname or ''
        if host=='ncs.io' or host.endswith('.ncs.io'):return False
        return (u.scheme=='https' and u.username is None and u.password is None and
                u.port in (None,443) and (host==domain or host.endswith('.'+domain)) and
                not re.search(r'[\s\\\x00-\x1f]',url) and not BARRIER.search(unquote(u.path+'?'+u.query)))
    except (ValueError,TypeError):
        return False

def decode(path):
    """No playlists, HTML, error responses, network references or truncated audio."""
    if not 16384 <= path.stat().st_size <= LIMIT:
        raise Skip('empty or oversized response')
    with path.open('rb') as f: head=f.read(4096).lower()
    if any(x in head for x in (b'<html',b'<!doctype',b'<form',b'#extm3u',b'<?xml',b'<script')):
        raise Skip('web response instead of audio')
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-protocol_whitelist','file',
            '-show_format','-show_streams','-of','json',str(path)],timeout=18,stderr=subprocess.DEVNULL))
    streams=[s for s in info['streams'] if s['codec_type']=='audio']
    if (info['format']['format_name'] not in ('mp3','wav','flac','ogg') or len(streams)!=1 or
        not 1 < float(info['format'].get('duration',0)) <= 1200):
        raise Skip('not one bounded music recording')
    subprocess.run(['ffmpeg','-nostdin','-v','error','-xerror','-protocol_whitelist','file',
        '-i',str(path),'-map','0:a:0','-f','null','-'],timeout=45,check=True,stderr=subprocess.DEVNULL)
    return {'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'duration':float(info['format']['duration']),'codec':streams[0]['codec_name']}

class Visit:
    def __init__(self, browser, domain):
        self.browser=browser
        self.domain=domain
        self.reason=None
        self.downloading=False
        self.clicked=None
        self.transfers=[]
        self.context=None
        self.cancelled=asyncio.Event()

    def stop(self, why):
        if self.reason is None:
            self.reason=why
            self.cancelled.set()
            if self.context:
                self.close_task=asyncio.create_task(self.context.close())
        return False

    def check(self):
        if self.reason: raise Skip(self.reason)

    def guarded(self,url):
        if not permitted(url,self.domain):
            self.stop('unapproved navigation or authentication')
        self.check()
        return url

    async def route(self,r):
        q=r.request
        if self.reason: return await r.abort()
        if q.resource_type=='document' and (not permitted(q.url,self.domain) or q.method!='GET'):
            self.stop('off-site, form or sign-in navigation')
            return
        if BARRIER.search(unquote(urlsplit(q.url).path+'?'+urlsplit(q.url).query)) and q.resource_type in ('fetch','xhr'):
            self.stop('authentication or consent request')
            return
        if q.method!='GET' or not permitted(q.url,self.domain) or q.resource_type in ('font','image','media','websocket','eventsource'):
            return await r.abort()
        if 'authorization' in q.headers or 'proxy-authorization' in q.headers:
            self.stop('credentialed request')
            return
        await r.continue_()

    def response(self,r):
        if r.status in (401,403,407,429) or 'www-authenticate' in r.headers:
            self.stop('site refused access')
        if r.status in (301,302,303,307,308) and not permitted(urljoin(r.url,r.headers.get('location','')),self.domain):
            self.stop('unapproved redirect')
        if r.request.resource_type=='document':
            if not permitted(r.url,self.domain) or r.status>=400:
                self.stop('unavailable page or unsafe redirect')
            if r.status in (301,302,303,307,308) and not permitted(urljoin(r.url,r.headers.get('location','')),self.domain):
                self.stop('off-site redirect')
            if int(r.headers.get('content-length') or 0)>LIMIT:
                self.stop('response too large')

    def transfer(self,d):
        if not self.downloading or self.transfers or not permitted(d.url,self.domain):
            self.stop('unsolicited or external download')
        else:
            self.transfers.append(d)

    async def __aenter__(self):
        c=self.context=await self.browser.new_context(accept_downloads=True,service_workers='block',
                       permissions=[],locale='en-US',viewport={'width':1360,'height':900})
        c.set_default_timeout(16000)
        await c.expose_binding('__sizlecutStop',lambda src,why:self.stop(str(why)[:55]))
        await c.add_init_script(GUARD)
        await c.route('**/*',self.route)
        await c.route_web_socket('**/*',lambda s:s.close())
        c.on('response',self.response)
        c.on('dialog',lambda d:self.stop('dialog'))
        self.page=await c.new_page()
        self.page.on('filechooser',lambda f:self.stop('file request'))
        self.page.on('download',self.transfer)
        c.on('page',lambda p:self.stop('popup'))
        return self

    async def __aexit__(self,typ,val,tb):
        if hasattr(self,'close_task'): await asyncio.gather(self.close_task,return_exceptions=True)
        else: await self.context.close()
        if self.reason: raise Skip(self.reason) from None

    async def inspect(self):
        self.check()
        if not await self.page.evaluate('window.__sizlecutCheck?.() === true'):
            self.stop('prompt or unobservable page')
        self.guarded(self.page.url)

    async def open(self,url):
        r=await self.page.goto(self.guarded(url),wait_until='domcontentloaded',timeout=26000)
        if not r or not r.ok:
            self.stop('page failed')
        await asyncio.sleep(.6)
        await self.inspect()
        return await self.page.locator('body').inner_text()

    async def click(self,locator,path):
        """The page's own visible control must complete a native browser download."""
        await self.inspect()
        l=locator.first
        if not await l.is_visible(): raise Skip('no visible download')
        href=await l.get_attribute('href')
        if href and href!='javascript:;' and not href.startswith('#'): self.guarded(urljoin(self.page.url,href))
        self.downloading=True
        try:
            async with self.page.expect_download(timeout=26000) as event:
                # A plain, labeled media link may target an inline player.
                # Option-click is the browser's native Save Link gesture. The
                # click still fires the original handlers and all guards remain.
                save_link=(self.domain=='openmusicarchive.org' and
                           (href or '').lower().endswith('.mp3') and
                           (await l.inner_text()).strip()=='Download MP3' and
                           await l.get_attribute('target')=='_blank')
                await l.click(timeout=7000,modifiers=['Alt'] if save_link else [])
            d=await event.value
            self.guarded(d.url)
            await asyncio.wait_for(d.save_as(path),timeout=65)
            if await d.failure() or self.transfers!=[d]:raise Skip('incomplete download')
            await asyncio.sleep(.45)
            await self.inspect()
            info=await asyncio.to_thread(decode,path)
            self.check()
            return dict(info,file_url=d.url,transport='browser-download')
        except BaseException:
            self.stop(self.reason or 'download did not complete')
            path.unlink(missing_ok=True)
            raise
        finally:
            self.downloading=False

async def launch(p):
    kwargs=dict(headless=True,chromium_sandbox=(os.sys.platform=='darwin'))
    if os.getenv('SIZLECUT_BROWSER'): kwargs['executable_path']=os.environ['SIZLECUT_BROWSER']
    proxy=os.getenv('HTTPS_PROXY')
    if proxy and urlsplit(proxy).username is None and urlsplit(proxy).scheme in ('https','http'):
        kwargs['proxy']={'server':proxy}
    return await p.chromium.launch(**kwargs)
