"""Isolated music retrieval. Its only input is a catalog key and a fresh output directory.
The editor never sends the browser a title, transcript, path, search phrase or URL."""
import asyncio
import json
import os
import re
import sys
import urllib.request
import ssl
from urllib.parse import urljoin, urlsplit, unquote
from pathlib import Path
from bs4 import BeautifulSoup
from session import Visit, Skip, decode, permitted, launch, async_playwright, LIMIT
from production import write, sha
from verify_music import catalog,usable_catalog

# Fixed entry pages. The release table controls domain, tier and order.
START = {
 'Mixkit':'https://mixkit.co/free-stock-music/',
 'Incompetech':'https://incompetech.com/music/royalty-free/music.html',
 'TeknoAXE':'https://teknoaxe.com/Link_Code_4.php?q=1247',
 'Scott Buckley':'https://www.scottbuckley.com.au/library/',
 'Audionautix':'https://audionautix.com/free-music/electronic',
 'Silverman Sound Studios':'https://www.silvermansound.com/free-music',
 'Pixabay Music':'https://pixabay.com/music/',
 'Free Music Archive':'https://freemusicarchive.org/music/charts/this-week',
 'StreamBeats':'https://www.streambeats.com/genre',
 'Free Stock Music':'https://www.free-stock-music.com/',
 'Purple Planet Music':'https://www.purple-planet.com/',
 'Serpent Sound Studios':'https://www.serpentsoundstudios.com/',
 'ccMixter':'https://dig.ccmixter.org/film',
 'Loyalty Freak Music':'https://www.loyaltyfreakmusic.com/',
 'Open Music Archive':'https://www.openmusicarchive.org/browse_tag.php?tag=instrumental',
}
NCS_HOLD = 'NCS terms prohibit automatic downloads. No automated request permitted.'
DENY = re.compile(r'(?i)\b(?:CC[ -]?BY[ -]?(?:NC|ND|SA)|non[ -]?commercial|no[ -]?derivatives|all rights reserved|personal use only|not for commercial|commercial use (?:not|prohibited)|no commercial use|no modifications|no video use|not permitted|noncommercial|editorial use only|no redistribution of videos|no monetiza\w*|no social media)\b')
BY = re.compile(r'(?i)(?:cc\s*by|creative commons\s*:?\s*(?:/\s*)?(?:by\s*)?(?:attribution\s*)?)\s*4\.0\b')

def flat(t):return ' '.join(t.split())

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**kw):
        raise Skip('download redirect')

def direct(url,domain,path):
    if not permitted(url,domain):raise Skip('unapproved audio host')
    # No cookies, auth handlers, credentials, redirects, POSTs or site-supplied headers.
    proxy=os.getenv('HTTPS_PROXY')
    proxy={'https':proxy} if proxy and urlsplit(proxy).username is None else {}
    op=urllib.request.build_opener(urllib.request.ProxyHandler(proxy),NoRedirect,
         urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    with op.open(url,timeout=22) as r:
        if r.status!=200 or r.headers.get_content_type() not in (
                'audio/mpeg','audio/mp3','audio/x-mp3','audio/wav','audio/x-wav','audio/flac',
                'application/octet-stream','application/force-download','application/download'):
            raise Skip('not an audio response')
        data=r.read(LIMIT+1)
        if len(data)>LIMIT or int(r.headers.get('Content-Length',len(data)))!=len(data):
            raise Skip('incomplete or oversized transfer')
        path.write_bytes(data)
    return dict(decode(path),file_url=url,transport='direct')

async def direct_visit(visit,name,url,path):
    # A thread in a blocking HTTP read can outlive a refusal. Give the request a
    # killable worker and race it against the same page's cancellation event.
    visit.check()
    work=await asyncio.create_subprocess_exec(sys.executable,'-B',str(Path(__file__).resolve()),
        '--direct',name,url,str(path),stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL)
    read=asyncio.create_task(work.communicate())
    guard=asyncio.create_task(visit.cancelled.wait())
    try:
        done,_=await asyncio.wait([read,guard],return_when=asyncio.FIRST_COMPLETED,timeout=85)
        visit.check()
        if read not in done or work.returncode:raise Skip('direct transfer failed')
        return json.loads(read.result()[0])
    finally:
        if work.returncode is None:
            try:work.kill()
            except ProcessLookupError:pass
        guard.cancel()
        await asyncio.gather(read,guard,return_exceptions=True)
        if visit.reason or work.returncode:path.unlink(missing_ok=True)

async def collect(name,visit,folder):
    row=catalog()[name]
    if name=='NCS':raise Skip(NCS_HOLD)
    url=START[name]
    terms_url=terms=None
    if name in ('Mixkit','Pixabay Music','StreamBeats'):
        terms_url={'Mixkit':'https://mixkit.co/license/','Pixabay Music':'https://pixabay.com/service/terms/',
                   'StreamBeats':'https://www.streambeats.com/licensing/'}[name]
        terms=flat(await visit.open(terms_url))
        if name=='Mixkit':
            # Read the published music license text, without opening or dismissing a modal.
            soup=BeautifulSoup(await visit.page.content(),'html.parser')
            blocks=[flat(e.get_text(' ',strip=True)) for e in soup.select('section,article,div')
                    if 'stock music' in e.get_text(' ',strip=True).lower() and len(e.get_text())<8000]
            valid=[x for x in blocks if re.search(r'YouTube|online videos',x,re.I) and 'sound effects' not in x.lower()]
            if not valid:raise Skip('missing separate stock music terms')
            terms=min(valid,key=len)
        if name=='StreamBeats' and re.search(r'used as.is|no derivatives|no (?:editing|trimming)',terms,re.I):
            raise Skip('no clear permission to trim the recording')
        if name=='Pixabay Music':
            m=re.search(r'Subject to the Prohibited Uses described below.*?(?=You may|[0-9]+[.] [A-Z]|$)',terms,re.I)
            if not m:raise Skip('license section missing')
            terms=m[0]
    text=await visit.open(url)
    page=visit.page
    results=[]
    async def take(title,artist,observation,terms_url,terms,control,credit='',kind='CC BY 4.0'):
        await visit.inspect()
        source_page=page.url
        if len(flat(observation))>32000 or len(flat(terms))>64000:raise Skip('unscoped evidence')
        path=folder/f'{len(results):02}.audio'
        if row['tier']==1:
            data=await direct_visit(visit,name,visit.guarded(urljoin(source_page,control)),path)
        else:
            data=await visit.click(control,path)
        await visit.inspect()
        record=dict(source=name,route=row['route'],page=source_page,title=flat(title),artist=flat(artist),
                    observation=flat(observation),license=kind,terms_url=terms_url,terms=flat(terms),
                    credit=flat(credit),file=path.name,**data)
        results.append(record)
    if name=='Incompetech':
        # The official catalog renders the title, instruments, per-item credit and
        # download button from pieces.json. Use only URLs actually rendered.
        await page.locator('.item .js-download').first.wait_for(state='attached',timeout=17000)
        for _ in range(3):
            more=page.locator('#show-more')
            if not await more.is_visible():break
            await visit.inspect()
            await more.click()
        soup=BeautifulSoup(await page.content(),'html.parser')
        pool=[]
        for item in soup.select('.item'):
            btn=item.select_one('.js-download[data-url]')
            if not btn:continue
            title=item.select_one('.title').get_text(strip=True)
            bpm=re.search(r'\d+',item.select_one('.bpm').get_text())
            duration=item.select_one('.length').get_text(strip=True)
            obs=flat(item.get_text(' ',strip=True))
            if not bpm or not 104<=int(bpm[0])<=154 or not re.fullmatch(r'[2-6]:\d\d',duration): continue
            if not BY.search(obs) or DENY.search(obs) or re.search(r'vocal|choir|meditation|horror|novelty|holiday|christmas|ukulele|drone|sleep|relaxation|singing|lyrics',obs,re.I):continue
            if not re.search('synth|electric|drums|percussion',obs,re.I):continue
            score=(3 if re.search('synth',obs,re.I) else 0)+(3 if re.search('drums|percussion',obs,re.I) else 0)
            score+=2 if re.search('groov|driv|beat',obs,re.I) else 0
            score-=abs(int(bpm[0])-124)/20
            pool.append((score,title,obs,btn['data-url']))
        for _,title,obs,link in sorted(pool,reverse=True)[:3]:
            await take(title,'Kevin MacLeod',obs,url,obs,link,
                       f'"{title}" Kevin MacLeod (incompetech.com) Licensed under Creative Commons: By Attribution 4.0 License https://creativecommons.org/licenses/by/4.0/')
    elif name=='Open Music Archive':
        link=page.locator('a[href$=".mp3"]:visible').first
        href=await link.get_attribute('href')
        first=flat(text).split('Other tags')[0]
        if not re.search(r'License:\s*Public Domain',first,re.I):raise Skip('unclear record status')
        title=unquote(Path(href).stem).replace('_',' ')
        if title.lower() not in first.lower():raise Skip('mismatched recording')
        await take(title, first.split('instrumental')[-1].split(title)[0].strip(),first,page.url,first,link,
                   kind='Public Domain')
    elif name=='Free Music Archive':
        # Use public chart links, then a matching per-track CC statement. Never
        # extract hidden files, preview URLs or links from a download dialog.
        links=await page.locator('a[href*="/music/"]:visible').evaluate_all('(els)=>els.map(x=>x.href)')
        pages=[u for u in dict.fromkeys(links) if re.fullmatch('https://freemusicarchive[.]org/music/[^/]+/[^/]+/[^/]+/',u)
               and not re.search('christmas|holidays|/fma/|episode|meditation|ambient|winter|frozen',u,re.I)]
        for u in pages[:3]:
            info=flat(await visit.open(u))
            if re.search(r'(?i)CC0|publicdomain/zero',info) and await page.locator('a[rel="license"][href*="publicdomain/zero/1.0"]').count():
                zero=re.search(r'Favorites [0-9,.K]+ ([^<>]{1,100}?) by ([^<>]{1,60}?) is licensed under (?:a )?CC0',info,re.I)
                if zero and 'Instrumental Yes' in info:
                    await take(zero[1],zero[2],info,page.url,info,page.locator('a.js-download[title="Download"]:visible').first,kind='CC0 1.0')
                    break
            m=re.search(r'Favorites [0-9,.K]+ ([^<>]{1,100}?) by ([^<>]{1,60}?) is licensed under an? Attribution 4\.0 International License',info)
            if (not m or 'Instrumental Yes' not in info or not await page.locator('a[rel="license"][href="https://creativecommons.org/licenses/by/4.0"]').count()):continue
            title=re.split(r'Favorites \d+ |Downloads \d+ ',m[1])[-1].strip()
            artist=m[2].strip()
            if title+' Track '+artist+' ' not in info:continue
            controls=page.locator('a.js-download[title="Download"]:visible')
            if not await controls.count():continue
            extra=re.search(r'WITH attribution to "([^"]+)"',info,re.I)
            credit=title+' by '+artist+(' ('+extra[1]+')' if extra else '')
            await take(title,artist,info+' CC BY 4.0',page.url,info+' CC BY 4.0',controls.first,credit)
            break
    elif name=='Free Stock Music':
        el=page.locator('a.recent-download-card[href$=".html"]:visible').first
        await visit.inspect()
        visit.guarded(urljoin(page.url,await el.get_attribute('href')))
        await el.click()
        await page.wait_for_load_state('domcontentloaded')
        await visit.inspect()
        info=flat(await page.locator('body').inner_text())
        m=re.search(r'You are free to use (.+?) \(music track\).{1,500}?copy & paste\): (.+?) by (.+?) \| (.+?) (https://creativecommons.org/licenses/by/[34]\.0/\S*)',info,re.I)
        if not m or m[1]!=m[2]:raise Skip('ambiguous track or credit')
        await take(m[1],m[3],m[0],page.url,m[0],page.locator('a.downloadSingle.mp3-file'),
                   m[0].split('paste):')[-1],'CC BY 4.0' if '/4.0/' in m[5] else 'CC BY 3.0')
    elif name=='Silverman Sound Studios':
        items=BeautifulSoup(await page.content(),'html.parser').select('article.ssp-card')
        for art in items:
            if len(results)==3:break
            if re.search(r'ukulele|christmas|holiday|meditat|sleep|chill|festive|pirate|drone|clap',art.get_text(),re.I):continue
            a=art.select_one('a[href*="/free-music/"]')
            if not a:continue
            t=flat(await visit.open(urljoin(url,a['href'])))
            m=re.search(r'Music: (.+?) by Shane Ivers - https://www.silvermansound.com',t)
            el=page.locator('a[download][href*=".mp3"]').first
            if (not m or not BY.search(t) or 'personal or commercial' not in t or
                not await el.count()):continue
            await take(m[1],'Shane Ivers',t[:1800],page.url,t[:1800],await el.get_attribute('href'),m[0])
    else:
        await discover(visit,name,take,text,terms_url,terms)
    await visit.inspect()
    if not results:raise Skip('no unambiguous track and download on the approved route')
    return results

async def discover(visit,name,take,text,terms_url,terms):
    """Fail closed on layout changes. No guessing file URLs or external hosts."""
    p=visit.page
    if name=='Mixkit':
        # Direct URL, artist and title must be on the same music card.
        cards=BeautifulSoup(await p.content(),'html.parser').select('.item-grid-card, .music-item, .item-card, [data-controller~="audio-player"]')
        pool=[]
        for c in cards:
            a=c.select_one('.item-grid-card__title, .music-item__title, h2, h3')
            by=c.select_one('[class*="author"], [class*="artist"]')
            ref=re.search(r'https://assets\.mixkit\.co/music/\d+/\d+\.mp3',str(c))
            if ref and a and by:pool.append((a.get_text(strip=True),by.get_text(strip=True),c.get_text(' ',strip=True),ref[0]))
        if not pool:raise Skip('no matching Mixkit recording')
        # A directly downloadable asset alone establishes no permission.
        scope=re.search(r'(?i)(?:mixkit (?:free |stock music (?:free )?)?license)',text)
        if not scope:raise Skip('no Mixkit license on catalog page')
        for title,artist,obs,link in pool[:1]:
            await take(title,artist,obs+' '+scope[0],terms_url,terms,link,kind='Mixkit Free License')
        return
    if name=='TeknoAXE':
        el=p.locator('a[href*="direct_download.php?file="]').first
        href=await el.get_attribute('href')
        title=flat(text).split('This work is licensed')[0].strip()
        if not title or not BY.search(text):raise Skip('missing title or grant')
        await take(title,'TeknoAXE',text,p.url,text,href,f'{title} by TeknoAXE')
        return
    if name=='StreamBeats':
        for selector in ['a[href="/genre/edm"]','a[href^="/album/"]']:
            nav=p.locator(selector+':visible').first
            if not await nav.count():raise Skip('no catalog link')
            await visit.open(urljoin(p.url,await nav.get_attribute('href')))
    patterns={
        'Scott Buckley':'a[href*="/library/"][rel=bookmark], article h2 a, article h3 a',
        'Pixabay Music':'a[href^="/music/"][href*="-"][href$="/"]',
        'Free Music Archive':'a[href*="/music/"][href*="/"]:not([href*="genre"])',
        'StreamBeats':'a[href^="/genre/"]',
        'Purple Planet Music':'a[href*="track"], a[href*="/upbeat"]',
        'Serpent Sound Studios':'a[href*="/music/"], a[href*="/track/"]',
        'Loyalty Freak Music':'a[href*="/album/"], a[href*="/music/"]',
        'ccMixter':'a[href*="/files/"]',
    }
    # Navigate through exposed track controls only. Never submit forms.
    for _ in range(2):
        link=p.locator('a[href*=".mp3"]:visible,a[href*=".wav"]:visible,button[aria-label*="Download"]:visible,a[download]:visible')
        if await link.count():break
        if name not in patterns or name=='StreamBeats':raise Skip('no track control')
        nav=p.locator(patterns[name]).first
        if not await nav.count() or not await nav.is_visible():raise Skip('no catalog link')
        await visit.inspect()
        visit.guarded(urljoin(p.url,await nav.get_attribute('href')))
        await nav.click(timeout=5500)
        await p.wait_for_load_state('domcontentloaded')
        await asyncio.sleep(.45)
        await visit.inspect()
    if not await link.count():raise Skip('no visible download')
    # Require a single, scoped credit. Never attribute the first of many
    # thumbnails or related songs to the main track.
    area=link.first.locator('xpath=ancestor::*[self::article or self::main or @itemtype="https://schema.org/MusicRecording"][1]')
    if not await area.count():raise Skip('track is not scoped')
    card=flat(await area.inner_text())
    credit=re.search(r'([^|]{1,85}?) (?:by|[-–]) ([\w .-]{2,65})(?= [|(/©]|https?://| CC BY| Creative Commons)',card)
    if not credit or DENY.search(card):raise Skip('no unambiguous commercial grant')
    if await area.locator('a[href*=".mp3"],a[href*=".wav"],a[download],button[aria-label*="Download"]').count()!=1:raise Skip('ambiguous media')
    link=link.first
    if catalog()[name]['tier']==1:link=await link.get_attribute('href')
    from rights import standard,PROPRIETARY
    kind=standard(card)
    if kind:await take(credit[1],credit[2],card,p.url,card,link,credit[0],kind)
    elif name in PROPRIETARY:
        if await area.locator('[title*="Content ID" i],[aria-label*="Content ID" i]').count():raise Skip('possible claim')
        await take(credit[1],credit[2],card,terms_url,terms,link,credit[0],PROPRIETARY[name][0])
    else:raise Skip('no scoped grant')

async def fetch(browser,name,out):
    if name=='NCS':raise Skip(NCS_HOLD)
    d=out/str(list(catalog()).index(name))
    d.mkdir(mode=0o700)
    try:
        async with asyncio.timeout(170):
            async with Visit(browser,catalog()[name]['domain']) as v:
                items=await collect(name,v,d)
        for item in items:
            if sha(d/item['file'])!=item['sha256']:raise Skip('changed transfer')
        write(d/'observed.json',dict(source=name,completed=True,items=items))
        return d
    except BaseException:
        for f in d.glob('*.audio'):f.unlink(missing_ok=True)
        raise

async def main():
    if list(usable_catalog())!=list(START):raise Skip('catalog order changed')
    names=json.load(sys.stdin)
    if not isinstance(names,list) or len(names)>4 or len(set(names))!=len(names):raise Skip('invalid group')
    if "NCS" in names:raise Skip(NCS_HOLD)
    if not names or not all(name in START for name in names):raise Skip('not in the usable catalog')
    async with async_playwright() as pw:
        browser=await launch(pw)
        for name in names:
            try:
                await fetch(browser,name,Path.cwd())
                print(name,'download complete',flush=True)
            except Exception as exc:
                why=str(exc)[:100] if isinstance(exc,Skip) else type(exc).__name__
                write('skip-'+str(list(catalog()).index(name))+'.json',dict(source=name,reason=why))
                print(name,why,flush=True)
        await browser.close()

if __name__=='__main__':
    if sys.argv[1:2]==['--direct']:
        _,_,name,url,dst=sys.argv
        row=catalog()[name]
        if name=='NCS' or row['tier']!=1:raise Skip('not a direct route')
        path=Path(dst)
        if (path.resolve().parent!=Path.cwd()/str(list(catalog()).index(name)) or path.exists()
              or not re.fullmatch(r'[0-9]{2}\.audio',path.name)):raise Skip('invalid staging file')
        print(json.dumps(direct(url,row['domain'],path)))
    else:asyncio.run(main())
