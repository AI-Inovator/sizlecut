"""Reproduce the rights decision from a completed acquisition and the saved page text."""
import re
from datetime import date
from pathlib import Path
import production as prod
from session import permitted
from catalog import BY, DENY
from verify_music import catalog,usable_catalog

CC='https://creativecommons.org/licenses/by/4.0/'
STANDARD={**{'CC BY '+v:'https://creativecommons.org/licenses/by/'+v+'/' for v in ('2.0','2.5','3.0','4.0')},
          'CC0 1.0':'https://creativecommons.org/publicdomain/zero/1.0/'}
PROPRIETARY={'Mixkit':('Mixkit Free License','/license/'),
             'Pixabay Music':('Pixabay Content License','/service/terms/'),
             'StreamBeats':('StreamBeats License','/licensing/')}
def license_url(item):
    return STANDARD.get(item['license'],item['terms_url'])

def standard(text):
    matches=set()
    for m in re.finditer(r'(?i)(?:\bcc[ -]*by|creative commons\s*:?\s*(?:/\s*)?(?:by\s*)?(?:attribution\s*)?|creativecommons.org/licenses/by/)\s*(2\.0|2\.5|3\.0|4\.0)\b',text):
        if not re.search(r'(?i)\b(?:by|attribution)\b',m[0]):continue
        matches.add('CC BY '+m[1])
    if re.search(r'(?i)\bCC0(?: 1\.0)?\b|creativecommons.org/publicdomain/zero/1.0/',text):matches.add('CC0 1.0')
    return next(iter(matches)) if len(matches)==1 else None

def grant(item):
    from urllib.parse import urlsplit
    obs,terms,name,kind=(item[k] for k in ('observation','terms','source','license'))
    prod.require(prod.words(terms) and len(terms)<=64000 and len(obs)<=32000,'missing or oversized terms')
    combined=obs+' '+terms
    # A grant covering both commercial and noncommercial use is affirmative.
    checked=re.sub(r'(?i)commercial or non-commercial purposes','commercial purposes',combined)
    prod.require(not DENY.search(checked) and not re.search(
        r'(?i)\b(?:no (?:commercial|social|edits?|adaptation|attribution[- ]free|derivative|monetization|advertising)|'
        r'(?:not|never|cannot|may not|must not|prohibited to) (?:be )?(?:use[d]? (?:for|on|in) (?:commercial|videos?|youtube|instagram|social|ads)|commercial|licensed|monetiz\w*|trim\w*|edit\w*)|'
        r'(?:commercial|instagram|youtube|sync|monetization|editing|advertising)(?: use)? (?:requires?|is not|prohibited|excluded|forbidden)|'
        r'(?:used as.is|no derivatives|must remain unmodified|no remix|as.is only|without modification|may not modify|share[ -]?alike|no[ -]?derivs?|rights reserved|licen[cs]e fee required|additional license required|only in (?:the )?UK))\b',checked),
        'conflicting or restricted grant')
    prod.require(not re.search(r'(?i)\b(?:CC[- ]?BY[- ]?(?:NC|ND|SA)|no (?:youtube|instagram)|not (?:in the )?public domain|must (?:be )?use[d]? as.is|cannot be modified|no commercial reproduction|prohibited for commercial|not approved for commercial|not allowed on|excluding (?:instagram|youtube))\b',checked),'incompatible grant')
    if kind in STANDARD:
        prod.require(standard(obs)==kind==standard(terms),'no matching unambiguous standard grant')
        if kind.startswith('CC BY'):
            prod.require(prod.words(item.get('credit')) and item['title'] in item['credit'] and
                    item['artist'] in item['credit'],'incomplete credit')
        return
    if kind=='Public Domain':
        prod.require(name=='Open Music Archive' and re.search(r'license:\s*public domain',obs,re.I) and
          all(re.search(q,terms,re.I) for q in (r'public domain',r'worldwide|all jurisdictions',r'recording',r'composition|underlying work'))
          and not re.search('unclear|may be|check your|depending on|territor|UK only|not worldwide',combined,re.I),
          'both works must be unambiguously public domain worldwide')
        return
    expected,urlpath=PROPRIETARY.get(name,(None,None))
    prod.require(expected and kind==expected and (not urlpath or urlsplit(item['terms_url']).path.rstrip('/')==urlpath.rstrip('/')),
                 'wrong terms page')
    prod.require(not re.search(r'(?i)(?:content id|registered with|third.party clearance|requires? attribution|additional permission)',obs),
                 'unresolved claim or credit condition')
    def has(text,*patterns):
        prod.require(all(re.search(q,text,re.I) for q in patterns),'missing explicit '+kind+' grant')
    if name=='Pixabay Music':
        has(obs,'Pixabay Content License')
        has(terms,'content license','worldwide','royalty-free right to download, use, copy, modify or adapt the content for commercial',
            'combination of images, videos, audio','not standalone','cannot sell or distribute')
    elif name=='Mixkit':
        has(obs,'Mixkit (?:Free |Stock Music (?:Free )?)?License')
        has(terms,'stock music','free licen[cs]e',r'commercial (?:projects|use)|online (?:advertis|ads)',r'YouTube|online videos',
            r'social media|Instagram',r'modify|adapt|edit|incorporat|part of (?:a|an|your) (?:larger|end|video)',r'no attribution|attribution (?:is )?not required|don.t have to credit')
    elif name=='StreamBeats':
        has(obs,'StreamBeats')
        has(terms,'StreamBeats','perpetual','commercial','moneti[sz]',r'synchroni[sz]|videos?',r'\b(?:edit|trim|modify|adapt)(?:ting|ming|ing)?\b',
            'YouTube',r'Instagram|all social media',r'no attribution|attribution (?:is )?not required')
    prod.require(not standard(obs),'competing license')

def assess(item):
    name=item['source']
    row=usable_catalog().get(name)
    prod.require(row and name!='NCS','source unavailable for automated licensing')
    for key in ('page','file_url','terms_url'):
        prod.require(permitted(item[key],row['domain']),'unapproved origin')
    prod.require(row['route']==item['route'] and item['transport']==('browser-download' if row['tier']==2 else 'direct'),
                 'missing required acquisition route')
    obs=item['observation']
    terms=item['terms']
    prod.require(all(prod.words(item[k]) and len(item[k])<=220 and not re.search(r'[\r\n\x00]',item[k]) for k in ('title','artist')),
                 'missing track identity')
    prod.require(item['title'].casefold() in obs.casefold() and
        (item['artist'].casefold() in obs.casefold() or name=='TeknoAXE' and item['artist']=='TeknoAXE'),
        'artist or title not on the track page')
    grant(item)
    prod.require(not re.search(r'[\r\n\x00]',item.get('credit','')),'malformed credit')
    prod.require(not re.search(r'(?:content id registered|registered (?:in|with) content id|usage (?:is )?restricted|permission (?:is )?required|claim[- ]?release required|no (?:editing|trimming|synchronization))',terms+' '+obs,re.I),
                 'unresolved extra restrictions')
    if name=='Incompetech':
        prod.require('creativecommons.org/licenses/by/4.0/' in obs and 'Attribution Code' in obs
                     and 'Kevin MacLeod (incompetech.com)' in obs,'unrecognized credit')
    credit=item.get('credit') or (item['title']+' by '+item['artist'])
    return credit+' | '+item['page']+' | '+license_url(item)+' | Edited and mixed with dialogue for this video.'

def license_text(item,day):
    credit=assess(item)
    fields={'Track':item['title'],'Track SHA-256':item['sha256'],'Artist':item['artist'],
            'Source':item['source'],'Track URL':item['page'],'License':item['license'],
            'License URL':license_url(item),'Date checked':day,'Attribution':credit,
            'Monetization':'Commercial video use under '+item['license']+' subject to the recorded conditions',
            'Content ID':'No claim immunity. Do not register the music. Preserve this evidence.',
            'Restrictions':'Preserve credit, source, license and edit notice. No endorsement, extra restrictions or standalone redistribution.'}
    fields.update({key:'permitted' for key in ('Synchronization','Trimming','Commercial promotional use','YouTube','Instagram')})
    return ''.join(f'{k}: {v}\n' for k,v in fields.items())

def verify_receipt(p,state,track,sel,fields,files):
    path=(p/sel['acquisition']).resolve()
    prod.require(p.resolve() in path.parents and files.digest(path)==sel['acquisition_sha256'],
                 'missing or altered acquisition')
    rec=files.json(path)
    item=rec['recording']
    prod.require(rec['run']==state['run_id'] and rec['completed'] is True and rec['prompted'] is False
          and rec['owner_action'] is False and rec['credentials'] is False and rec['checked']==fields['date checked']
          and date.fromisoformat(rec['checked'])<=date.today() and item['bytes']==(p/track['file']).stat().st_size
          and item['sha256']==sel['track_sha256'] and all(item[k]==track[k] for k in ('source','title','artist'))
          and item['page']==fields['track url'] and item['license']==fields['license']
          and fields['artist']==item['artist'] and fields['license url']==license_url(item) and fields['attribution']==assess(item),
          'transfer evidence, credit and selected audio must agree')
    expected=license_text(item,rec['checked'])
    prod.require(all(fields.get(k.lower())==v for k,v in (line.split(': ',1) for line in expected.splitlines())),
                 'rights fields changed')
    if state.get('mode')=='desktop':
        from dashboard import check_track
        check_track(item,state.get('music_preferences',{}))
        prod.require(rec.get('screened_instrumental') is True and rec.get('pool_sources',0)>=1,'missing automatic screening or pool')

        # Bind the actual successful session, visited pool and raw download
        # to the same named selection. Never substitute a cached music file.
        listing=p/sel.get('search_file','SEARCH.json')
        prod.require(prod.sha(listing)==sel['search_sha256'],'search history changed')
        entries=prod.read(listing)['attempts']
        order=list(catalog())
        prod.require([o['source'] for o in entries]==order[:len(entries)] and
                     len(entries)<=len(order),'unexpected source order')
        complete={o['source']:o['completed'] for o in entries if type(o['completed'])==int and o['completed']>0}
        prod.require(len(complete)==rec['pool_sources'] and item['source'] in complete and
                     'NCS' not in complete,'invalid pool')
        if len(complete)==1:
            prod.require(len(entries)==len(order) and all(o['completed'] or prod.words(o.get('reason')) for o in entries),
                         'single source requires exhausted catalog and recorded failures')
        for name,count in complete.items():
            folder=listing.parent/'music'/str(order.index(name))
            observed=prod.read(folder/'observed.json')
            prod.require(observed['source']==name and observed['completed'] is True and
                         len(observed['items'])==count and not folder.is_symlink(),'incomplete session')
            if name==item['source']:
                prod.require(item in observed['items'] and (folder/item['file'])==(p/track['file']) and
                             not (p/track['file']).is_symlink(),'selected file missing from session')
