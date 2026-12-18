'use strict';
const api=window.sizlecut,$=id=>document.getElementById(id),video=$('player'),audio=$('audio');
function el(tag,cls='',text=''){const v=document.createElement(tag);v.className=cls;v.textContent=text;return v;}
function button(text,fn,cls='',title=''){const b=el('button',cls,text);b.onclick=fn;if(title)b.title=title;return b;}
function row(...a){const r=el('div','row');r.append(...a);return r;}
function img(src){const v=el('img');v.alt='';if(src)v.src=src;return v;}
function icon(path,size=17){
 const s=document.createElementNS('http://www.w3.org/2000/svg','svg'),p=document.createElementNS(s.namespaceURI,'path');
 for(const [k,v] of Object.entries({viewBox:'0 0 24 24',width:size,height:size,fill:'none',stroke:'currentColor','stroke-width':1.7,'stroke-linejoin':'round','stroke-linecap':'round'}))s.setAttribute(k,v);
 p.setAttribute('d',path);s.append(p);return s;
}
const paths={back:'M5 5v14M19 5 8 12l11 7Z',prev:'M6 5v14M18 6l-7 6 7 6',play:'M6 4 20 12 6 20Z',pause:'M8 5v14m8-14v14',next:'M18 5v14M6 6l7 6-7 6',forward:'M19 5v14M5 5l11 7-11 7Z',
 sound:'M3 9h4l5-4v14l-5-4H3ZM16 8q4 4 0 8m3-11q6 7 0 14',mute:'M3 9h4l5-4v14l-5-4H3ZM16 9l6 6m0-6-6 6',expand:'M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6',
 folder:'M2 6V4h8l2 3h10v13H2ZM2 10h20',film:'M3 4h18v16H3ZM7 4v16M17 4v16M3 9h4M3 15h4m10 0h4M17 9h4M10 9l4 3-4 3Z'};
for(const id of ['sound','expand','back','prev','play','next','forward'])$(id).append(icon(paths[id],id==='play'?24:17));
const pad=n=>String(n).padStart(2,'0');
function mm(t){return Math.floor(t/60)+':'+pad(Math.floor(t%60));}
function tc(t){let f=Math.max(0,Math.round(t*30));return [Math.floor(f/108000),Math.floor(f/1800)%60,Math.floor(f/30)%60,f%30].map(pad).join(':');}
function paint(v){v.style.setProperty('--pct',100*(v.value-v.min)/(v.max-v.min)+'%');}
function notify(msg){clearTimeout(notify.timer);$('toast').hidden=false;$('toast').textContent=msg;notify.timer=setTimeout(()=>$('toast').hidden=true,4500);}
const basics={platform:'both',genre:'Auto',direction:'',placement:'bottom',font_size:17,highlight:'#FFE34D',density:'standard'};
let data={},pool=[],library=[],folder='',tab='Reel',ratio='youtube',custom=false,selected=0,source=0,
 settings={},genres={},draft={},total=0,head=0,sequence=false,work=[],answers={},notes={},changes={},pendingAction='',localName='',busy=false,playingSource=false;
const finished=()=>['review','accepted'].includes(data.type),hasEdit=()=>data.type==='moments',reviewing=()=>data.type==='review',ready=()=>data.type==='accepted';
function act(action,props={}){
 if(busy)return;
 busy=true;video.pause();audio.pause();api.act({action,...props});
}
function switchTab(t){
 if(busy)return;
 if(t==='Moments'&&!data.clips)t='Reel';
 if(t==='Review'&&!finished())t='Reel';
 tab=t;inspector();actions();tools();
}
function showEmpty(title,message,btn=null){
 const target=$('empty');target.hidden=false;target.replaceChildren(busy?el('div','spin'):icon(paths.film,42),el('h2','',title),el('p','',message));
 if(btn)target.append(btn);
}
async function pick(mode){
 if(busy||!['home','draft'].includes(data.type))return;
 busy=true;showEmpty('Reading episodes','Preparing your media pool…');
 try{
   const a=await api.pick(mode==='folders'?'folders':'files');
   if(!a){busy=false;return draw();}
   if(!a.media.length){receive({type:'home'});return notify('No episodes found in that selection.');}
   const previous=draft,prior={...settings};
   receive({...a,type:'draft',settings:{...a.defaults,...Object.fromEntries(Object.entries(prior).filter(([k,v])=>basics[k]!==v))},library});
   draft.length=previous.length;draft.theme=previous.theme;inspector();
 }catch{receive({type:'home'});notify('Could not read that selection. Choose episodes with picture and sound.');}
}
$('guide').onclick=()=>api.show('guide');
$('folders').onclick=()=>pick('folders');$('choose').onclick=()=>pick('files');$('new').onclick=()=>act('new');
let speechTimer;
function receive(e){
 clearInterval(speechTimer);
 if(e.library)library=e.library;
 busy=e.type==='progress';
 for(const id of ['controls','commit','actions','tools','pool','tabs','tracks','ratios'])$(id).inert=busy;
 if(busy){
   video.pause();audio.pause();$('new').disabled=true;$('choose').disabled=true;
   if(Number.isFinite(e.elapsed)){
     $('status').textContent='Transcribing';
     const since=performance.now();
     const update=()=>{
       const seconds=Math.floor((performance.now()-since)/1000);
       const eta=e.eta==null?'Estimating time…':e.eta<=seconds?'Updating estimate…':'About '+mm(e.eta-seconds)+' left in this episode';
       showEmpty(e.message,mm(e.elapsed+seconds)+' elapsed · '+eta);
     };
     update();speechTimer=setInterval(update,1000);return;
   }
   $('status').textContent='Building';showEmpty(e.message,e.music||'Your project stays on this Mac.');return;
 }
 for(const v of [video,audio]){v.pause();v.removeAttribute('src');v.load();}
 data=e;pool=e.media||[];folder=e.folder||'';settings={...basics,...e.settings};
 if(!e.requested||finished())localName='';
 if(hasEdit()&&e.requested&&!localName)localName='Local track';
 draft={length:'',theme:'',swap:new Set(),cues:{},tempo:'same'};
 changes={};answers={};notes={};custom=false;source=selected=0;playingSource=false;sequence=false;head=0;
 work=(e.clips||[]).map((c,id)=>({...c,id,left:0,right:0}));
 tab=reviewing()?'Review':hasEdit()?'Moments':'Reel';
 ratio=settings.platform==='youtube'||settings.platform==='both'&&!finished()?'youtube':'instagram';
 const next=pendingAction;pendingAction='';
 if(hasEdit()&&next==='customize')custom=true;
 draw();
 if(hasEdit()&&next==='customize')notify(e.rebuilt?'Older cut points were checked again. Review the new selection before approving.':'Change moments here, length under Reel, or the song under Music.');
 if(next==='play'&&finished())play();
 if(next==='open'&&finished())openFile();
 if(next==='variation'&&finished())variation();
}
function draw(){
 $('new').disabled=busy;$('choose').disabled=busy||!['home','draft'].includes(data.type);
 $('folders').disabled=$('choose').disabled;
 $('choose').textContent=pool.length?'Change':'Choose episodes';
 $('status').textContent=({home:'On this Mac',draft:'Ready to start',moments:'Your approval',review:'Waiting for your review',accepted:'✓ Reel ready',blocked:'Paused',length:'Choose a length'})[data.type]||'';
 $('version').textContent=data.version?'Version '+data.version+(data.round?' · Round '+data.round:''):'';
 mediaPool();inspector();actions();loadMonitor();timeline();
}
function mediaPool(){
 $('count').textContent=pool.length||'';
 $('folder').replaceChildren(icon(paths.folder),el('span','',folder||'Episodes'));
 $('media').replaceChildren();
 if(!pool.length)$('media').append(el('p','hint','Command-click several videos, or choose a folder. If a video is grey, try its folder to see why.'));
 pool.forEach((m,i)=>{
   const b=button('',()=>{source=i;loadMonitor(true);mediaPool();timeline();},source===i?'on':'');
   const desc=el('span','truncate',m.name);desc.title=m.name;
   const [a,bp]=String(m.rate).split('/');
   desc.append(el('small','',mm(m.duration)+'  ·  '+m.width+' × '+m.height),el('small','',(Number(a)/Number(bp||1)).toFixed(2)+' fps'));
   b.append(img(m.thumb),desc);$('media').append(b);
 });
 if(playingSource&&data.clips)$('media').prepend(button('← Back to reel',()=>{loadMonitor();mediaPool();timeline();},'mini'));
 $('library').querySelector('span').textContent=library.length||'';
 $('items').replaceChildren();
 if(!library.length)$('items').append(el('p','hint','Your reels will appear here.'));
 for(const r of library){
   const item=el('div','project'+(data.key===r.id?' on':''));
   const desc=el('div','truncate',r.name+' · v'+r.version);desc.title=desc.textContent;
   desc.append(el('small','',new Date(r.date).toLocaleDateString(undefined,{month:'short',day:'numeric',year:'numeric'})+' · '+mm(r.length)),el('small','',r.status),el('small','',r.changes));
   if(r.thumb)item.append(img(r.thumb));item.append(desc);
   function open(next){pendingAction=next;act('open',{key:r.id});}
   item.append(r.status==='Building'?button('Resume',()=>open('')):row(button('Play',()=>open('play')),button('Open file',()=>open('open')),button('Make another version',()=>open('variation'))));
   $('items').append(item);
 }
}
function ratios(){
 $('frame').classList.toggle('portrait',ratio==='instagram');
 $('ratios').replaceChildren();
 for(const [k,v] of [['instagram','9:16'],['youtube','16:9']]){
  const b=button(v,()=>{ratio=k;const saved=head;loadMonitor(playingSource);seek(saved);},ratio===k?'active':'',k==='instagram'?'Instagram':'YouTube');
  $('ratios').append(b);
 }
}
function loadMonitor(showSource=false){
 playingSource=showSource;sequence=hasEdit()&&!showSource;video.pause();audio.pause();
 $('monitor').textContent=showSource||(!finished()&&!sequence)?'Original episode · no added music':sequence?'Moments · music added after approval':'Checked reel · music included';
 ratios();$('empty').hidden=true;total=0;head=0;
 if(finished()&&!showSource){
   total=data.duration;video.src=data.videos[ratio==='youtube'?'youtube-1080':'instagram-reels'].url;
   if(data.song)audio.src=data.song;
 }else if(sequence){total=work.at(-1).at+work.at(-1).duration+3;}
 else if(pool.length&&!['blocked','length'].includes(data.type)){video.src=pool[source].url;total=pool[source].duration;}
 else if(data.type==='blocked'||data.type==='length')showEmpty('Reel paused',data.message,button('Resume',()=>act('resume'),'primary'));
 else showEmpty('Make a highlight reel','Choose your episodes, set a length and review the moments. Sizlecut handles the rest.',button('Choose episodes',pick,'primary'));
 $('seek').max=total||1;
 for(const id of ['play','back','next','forward','prev','sound','seek','expand'])$(id).disabled=!total;
 $('length').textContent=mm(total);seek(sequence?2:finished()&&!showSource?Math.min(total/2,3):0);
}
function cursor(){
 $('seek').value=head;paint($('seek'));$('readout').textContent=$('tc').textContent=tc(head);
 const n=$('needle');if(n)n.style.left=100*head/(total||1)+'%';
 const o=$('overlay');o.replaceChildren();
 const cue=(data.cues||[]).find(c=>head>=c.time&&head<c.end);
 if(finished()&&!playingSource&&(!changes.caption||!cue))return;
 if(!total)return;
 let text=cue&&!playingSource?(draft.cues[data.cues.indexOf(cue)+1]??cue.text):sequence?work[selected].quote.split(' ').slice(0,6).join(' '):'Preview your captions';
 const index=text.match(/[\p{L}\p{N}]+/gu)?.sort((a,b)=>b.length-a.length)[0];
 if(!index)return;
 const i=text.indexOf(index),accent=el('span','',index);accent.style.color=settings.highlight;
 o.append(document.createTextNode(text.slice(0,i)),accent,document.createTextNode(text.slice(i+index.length)));
 const place={top:12,center:50,bottom:85,lower_third:70}[settings.placement];
 o.style.top=(ratio==='instagram'?50+(place-50)*.3164:place)+'%';
 o.style.fontSize=(settings.font_size/17*3.2)+'cqw';o.style.background=finished()&&!playingSource?'#151519ed':'none';
}
function seek(t){
 if(!total){head=0;cursor();return;}
 head=Math.max(0,Math.min(t,total));let time=head;
 if(sequence){
   let i=Math.max(0,work.findLastIndex(c=>c.at<=head));const c=work[i];selected=i;const url=pool[c.media].url;
   if(video.getAttribute('src')!==url)video.src=url;
   time=c.start+Math.max(0,Math.min(head-c.at,c.duration-.01));head=c.at+time-c.start;
 }
 if(video.src)video.currentTime=time;cursor();mark();
}
function play(){
 if(!total)return;audio.pause();
 if(!video.paused)return video.pause();
 if(head>=total-.04)seek(sequence?2:0);
 video.play().catch(()=>notify('Playback unavailable for this clip.'));
}
video.onplay=()=>{$('play').replaceChildren(icon(paths.pause,23));$('play').title='Pause';};
video.onpause=()=>{$('play').replaceChildren(icon(paths.play,23));$('play').title='Play';};
video.ontimeupdate=()=>{
 if(!total)return;
 if(sequence){
   const c=work[selected];if(!c)return;
   head=c.at+Math.max(0,video.currentTime-c.start);
   if(!video.paused&&video.currentTime>=c.start+c.duration-.01){
     if(selected+1===work.length){video.pause();seek(2);}
     else {seek(work[selected+1].at);if(video.paused)play();}
   }
 }else head=video.currentTime;
 cursor();mark();
};
$('play').onclick=play;$('seek').oninput=e=>seek(+e.target.value);
$('sound').onclick=()=>{video.muted=!video.muted;$('sound').replaceChildren(icon(paths[video.muted?'mute':'sound']));$('sound').title=video.muted?'Unmute':'Mute';};
$('expand').onclick=()=>document.fullscreenElement?document.exitFullscreen():$('stage').requestFullscreen();
$('back').onclick=()=>seek((playingSource?null:work.findLast(c=>c.at<head-.15)?.at)||0);
$('forward').onclick=()=>seek((playingSource?null:work.find(c=>c.at>head+.06)?.at)||total);
$('prev').onclick=()=>{video.pause();seek(head-1/30);};
$('next').onclick=()=>{video.pause();seek(head+1/30);};
document.onkeydown=e=>{if(e.target.closest('button,input,select,textarea,summary')||busy)return;if(e.code==='Space'){e.preventDefault();play();}if(e.key==='ArrowLeft')$('prev').click();if(e.key==='ArrowRight')$('next').click();};
function section(title){
 const box=el('section');if(title)box.append(el('h3','',title));$('controls').append(box);return box;
}
function input(label,value,fn,large=false){
 const wrap=el('label','',label),v=el(large?'textarea':'input');v.value=value||'';v.oninput=()=>fn(v.value);wrap.append(v);return wrap;
}
function select(label,list,value,fn){
 const wrap=el('label','',label),v=el('select');v.setAttribute('aria-label',label);
 for(const [k,t] of Object.entries(list))v.append(new Option(t,k));
 v.value=value;v.onchange=()=>fn(v.value);wrap.append(v);return wrap;
}
function group(list,value,fn){
 const bar=el('div','segment');
 for(const [k,name] of Object.entries(list)){
   const b=button(name,()=>{for(const x of bar.children)x.classList.toggle('active',x===b);fn(k);},k===String(value)?'active':'');bar.append(b);
 }
 return bar;
}
function musicStyle(){
 const wrap=el('label','','Music style'),v=el('select');v.setAttribute('aria-label','Music style');v.append(new Option('Auto','Auto'));
 for(const [family,names] of Object.entries(genres)){const g=el('optgroup');g.label=family;for(const n of names)g.append(new Option(n,n));v.append(g);}
 v.value=settings.genre;v.onchange=()=>{settings.genre=v.value;change('music');};wrap.append(v);return wrap;
}
function change(k){
 if(k==='captions'){
   changes.caption=true;
   if(finished()&&!playingSource&&!data.cues.some(c=>head>=c.time&&head<c.end))seek(data.cues[0].time+.02);
   cursor();
 }
 if(reviewing()){answers[k]=false;commit();}
 if(ready()){changes[k]=true;commit();}
}
function platform(){
 const b=section('Platform');
 b.append(group({instagram:'Instagram',both:'Both',youtube:'YouTube'},settings.platform,k=>{
   settings.platform=k;ratio=k==='both'?ratio:k;changes.platform=true;
   const t=head;loadMonitor(playingSource);seek(t);commit();actions();
 }),el('small','','Instagram Reel 9:16  ·  YouTube 16:9'));
}
function durationControls(){
 const box=section('Reel length'),slider=el('input'),label=el('input');
 slider.type='range';slider.min=10;slider.max=600;slider.step=1;slider.setAttribute('aria-label','Length in seconds');
 label.setAttribute('aria-label','Reel length');label.placeholder='2:00';label.style.flex='1';
 const value=draft.length==='Use the two-minute default'?120:seconds(draft.length)||data.target||120;
 slider.value=value;paint(slider);label.value=draft.length==='Use the two-minute default'?'2:00':draft.length||(data.target?mm(data.target):'');
 function set(n,def=false){draft.length=def?'Use the two-minute default':mm(n);label.value=mm(n);slider.value=n;paint(slider);commit();}
 slider.oninput=()=>set(+slider.value);
 label.oninput=()=>{draft.length=label.value;slider.value=seconds(label.value)||120;paint(slider);commit();};
 box.append(row(slider,label),row(...[60,120,180,300].map(n=>button(mm(n),()=>set(n)))),button('Use the two-minute default',()=>set(120,true),'mini'));
 if(hasEdit())box.append(el('small','','Changes are applied before the cut.'));
 if(!hasEdit())box.append(input('Focus on a topic (optional)',draft.theme,t=>draft.theme=t));
}
function seconds(s){
 if(s==='Use the two-minute default')return 120;
 const a=s.trim().match(/^(\d+):(\d{1,2}(?:\.\d+)?)$/);
 if(a)return +a[2]<60?60*Number(a[1])+Number(a[2]):0;
 const b=s.trim().match(/^(\d+(?:\.\d+)?)\s*(m(?:in(?:ute)?s?)?|s(?:ec(?:ond)?s?)?)?$/i);
 return b?Number(b[1])*(/^m/i.test(b[2])?60:1):0;
}
function capControls(){
 const b=section('Caption placement');
 function set(k,v){settings[k]=v;change('captions');}
 b.append(group({top:'Top',center:'Middle',bottom:'Bottom'},settings.placement,v=>set('placement',v)),
 group({17:'Regular',22:'Large'},settings.font_size,v=>set('font_size',+v)));
 const sw=row();for(const [k,c] of Object.entries({Yellow:'#FFE34D',Mint:'#70FFD5',Pink:'#FFA1CE',Blue:'#A3D8FF',Peach:'#FFB075',White:'#FFFFFF'})){
   const x=button('',()=>{for(const f of sw.children)f.classList.toggle('chosen',x===f);set('highlight',c);},'swatch'+(settings.highlight===c?' chosen':''),k);
   x.style.backgroundColor=c;x.setAttribute('aria-label',k);sw.append(x);
 }
 b.append(el('small','','Highlight colour'),sw,select('Caption density',{standard:'Regular',dense:'More captions',sparse:'Fewer captions'},settings.density,v=>set('density',v)));
 if(!reviewing())return;
 const edit=section('Your words win');
 edit.append(input('Find phrase',draft.find,v=>{draft.find=v;change('captions');}),input('Replace with',draft.replace,v=>{draft.replace=v;change('captions');}));
 const check=el('input');check.type='checkbox';check.checked=!!draft.standing;check.onchange=()=>draft.standing=check.checked;
 const remember=el('label','','Remember this replacement');remember.prepend(check);edit.append(remember);
 data.cues.forEach((cue,i)=>{
   const v=input(mm(cue.time)+' · Caption '+(i+1),draft.cues[i+1]??cue.text,t=>{draft.cues[i+1]=t;change('captions');},true);
   v.lastChild.onfocus=()=>{if(playingSource)loadMonitor();seek(cue.time+.02);};edit.append(v);
 });
}
const directions={'':'Let Sizlecut choose','more upbeat dance':'Upbeat','calmer lighter':'Calm','more cinematic':'Dramatic','more energy bigger':'More energy','funkier groovier':'Groovier','more modern electronic':'Modern electronic','more classic organic':'Classic and organic'};
function songControls(){
 if(data.track){
   const b=section(data.track);b.append(el('small','',data.artist+' · '+data.chosen+' · '+Math.round(data.bpm)+' BPM'));
   const playSong=button('Play track',()=>{if(!audio.paused){audio.pause();return;}video.pause();audio.currentTime=data.musicStart||0;audio.play().catch(()=>notify('Track preview could not play.'));});
   audio.onpause=()=>playSong.textContent='Play track';audio.onplay=()=>playSong.textContent='Pause';
   b.append(row(playSong,button('Try a different track',()=>{
     if(ready()){changes.music=true;copy();return;}
     change('music');switchTab('Music');notify('Answer the other review questions to start a new search.');
   })));
   if(data.requested)b.append(el('p','',data.ownMatched?'Verified a matching copy of your track.':'Your file did not qualify. Sizlecut used a verified alternative.'));
 }
 const b=section('');
 b.append(musicStyle(),select('Direction',directions,settings.direction,v=>{settings.direction=v;change('music');}));
 if(reviewing())b.append(el('small','','Tempo'),group({slower:'Slower',same:'Just right',faster:'Faster'},draft.tempo,k=>{draft.tempo=k;if(k!=='same')change('music');}));
 b.append(el('p','','Auto matches the pace of your episodes. A style choice limits the search to that sound.'));
 const own=button(localName?'Remove · '+localName:'＋ Match a song on this Mac',async()=>{
   if(localName){await api.audio(true);localName='';}
   else {const name=await api.audio(false);if(!name)return;localName=name;}
   change('music');inspector();
 });b.append(own,el('p','','Optional. We look for the exact song in the approved catalog. If it is unavailable, we try another verified song.'));
 if(reviewing()){
   const s=section('Music timing');
   s.append(select('Peak',{'':'Choose automatically',earlier:'Earlier',later:'Later'},draft.move||'',v=>{draft.move=v;change('music_clipping_placement');}));
   for(const [k,v] of Object.entries({start:'Start track at',peak:'Peak in reel',skipFrom:'Skip from',skipTo:'Skip until'}))s.append(input(v+' (m:ss)',draft[k],t=>{draft[k]=t;change('music_clipping_placement');}));
 }
}
function moments(){
 const b=section(work.length+' moments · '+mm(data.target));
 b.append(el('p','','Tap a moment to preview it. Drop it or ask for a replacement.'));
 work.forEach((c,i)=>{
   const x=button('',()=>focusClip(i),'moment'+(i===selected?' on':''));
   const text=el('span','',c.quote);text.prepend(el('small','',c.episode+' · '+mm(c.start)+' · '+c.duration.toFixed(1)+'s'));text.append(el('small','',c.why));
   x.append(img(pool[c.media].thumb),text);b.append(x);
   if(hasEdit())b.append(row(button(draft.swap.has(i)?'Keep':'Replace',()=>{draft.swap.has(i)?draft.swap.delete(i):draft.swap.add(i);inspector();},'mini'),button('Drop',()=>{selected=i;edit('drop');},'mini')));
 });
 if(hasEdit()){
   b.append(input('What should change?',draft.note,t=>draft.note=t),button('Find replacements',()=>act('change',{manifest:data.manifest,swap:[...draft.swap],note:draft.note||'',settings})));
 }
}
function evidence(){
 const b=section('Your reel · '+mm(data.duration));
 for(const [key,label] of [['instagram-reels','Instagram · 1080 × 1920'],['youtube-1080','YouTube · 1920 × 1080']]){
  if(settings.platform!=='both'&&!key.startsWith(settings.platform))continue;
  b.append(button(label+' · '+(data.videos[key].bytes/1e6).toFixed(1)+' MB',()=>api.show(key)));
 }
 b.append(button('Show in Finder',()=>api.show('folder')),el('small','',data.track+' · '+data.artist));
 const d=el('details');d.append(el('summary','','Music credit and timing'),
 el('p','',data.credit+' · '+data.license),el('p','',data.chosen+' for a '+data.tone+'. Music peaks at '+mm(data.peak)+'. Average distance to the beat '+data.timing.map(t=>Number(t).toFixed(2)+'s').join(' → ')+'.'),button('Show music credit',()=>api.show('credit'),'mini'));
 b.append(d);
}
function reviewControls(){
 section('Make changes').append(button('Edit this reel',copy,'primary'),el('p','','Keep this version and edit a copy. Change moments, length or music, then approve to render again.'));
 evidence();
 if(ready()){section('Review complete').append(el('p','','This reel is saved. Make another version or customize a copy.'));return;}
 data.questions.forEach(([k,q],i)=>{
   const b=section(['Overall reel','Caption wording, size and position','Music style and tempo','Music start, section and peak'][i]);
   b.append(el('p','',q),group({yes:'Happy',no:'Change it'},k in answers?answers[k]?'yes':'no':'',v=>{
     answers[k]=v==='yes';if(answers[k]){delete notes[k];if(k==='captions'){changes.caption=false;cursor();}}
     const scroll=$('controls').scrollTop;inspector();$('controls').scrollTop=scroll;
   }));
   if(answers[k]===false){
     b.append(input('Your direction (optional)',notes[k],v=>notes[k]=v));
     if(k==='music'){
       b.append(musicStyle(),select('Direction',directions,settings.direction,v=>settings.direction=v),el('small','','Tempo'),
        group({slower:'Slower',same:'Just right',faster:'Faster'},draft.tempo,k=>draft.tempo=k));
     }
     if(k==='overall')for(const [a,n] of Object.entries({title:'Title',tagline:'Opening line',outro:'Closing line'}))b.append(input(n,draft[a],t=>draft[a]=t));
     if(k!=='overall')b.append(button(k==='captions'?'Change exact words':'Music controls',()=>switchTab(k==='captions'?'Captions':'Music'),'mini'));
   }
 });
}
function inspector(){
 $('controls').replaceChildren();$('controls').scrollTop=0;
 const tabs=['Reel',...(data.clips?['Moments']:[]),'Captions','Music',...(finished()?['Review']:[])];
 $('tabs').replaceChildren(...tabs.map(k=>button(k,()=>switchTab(k),tab===k?'active':'')));
 document.querySelector('nav').replaceChildren(...['Reel','Moments','Captions','Music','Review'].map(k=>{
   const b=button(k,()=>switchTab(k),tab===k?'on':'');b.disabled=!tabs.includes(k);return b;
 }));
 if(tab==='Reel'){
  platform();
  if(!finished()&&data.type!=='blocked')durationControls();
  if(finished())evidence();
  if(hasEdit())section('').append(button('Review moments',()=>switchTab('Moments')));
  if(data.type==='blocked')section('Why the reel paused').append(el('p','',data.message));
  if(data.relax)section('Music search').append(button('Try Auto instead',()=>act('relax')));
 }else if(tab==='Moments')moments();
 else if(tab==='Captions')capControls();
 else if(tab==='Music')songControls();
 else reviewControls();
 commit();
}
function sendReview(door){
 const options={platform:settings.platform};
 if(!answers.captions){
   Object.assign(options,{cues:draft.cues,find:draft.find,replace:draft.replace,standing:draft.standing},
    Object.fromEntries(['density','placement','highlight','font_size'].filter(k=>settings[k]!==data.settings[k]).map(k=>[k,settings[k]])));
   if(!data.cues.some((c,i)=>(draft.cues[i+1]??c.text).trim()))return notify('Keep at least one caption.');
 }
 if(!answers.music)Object.assign(options,{genre:settings.genre,direction:settings.direction,tempo:draft.tempo});
 for(const k of ['title','tagline','outro','start','peak','skipFrom','skipTo','move'])if(draft[k])options[k]=draft[k];
 if(!answers.music_clipping_placement&&([options.start,options.peak,options.skipFrom,options.skipTo].some(t=>t&&!/^\d+(?::[0-5]\d){0,2}(?:\.\d+)?$/.test(t))||!!options.skipFrom!==!!options.skipTo))return notify('Use times like 0:18. Enter both ends of a section.');
 act('answer',{delivery_id:data.delivery_id,round:data.round,door,options,answers:Object.fromEntries(data.questions.map(([k])=>[k,{happy:answers[k],notes:notes[k]||''}]))});
}
function commit(){
 const b=$('commit');b.replaceChildren();
 if(reviewing()){
  if(tab!=='Review')b.append(button('Continue review',()=>switchTab('Review'),'primary'));
  else if(Object.keys(answers).length<4)b.append(el('small','',Object.keys(answers).length+' of 4 answered'));
  else if(Object.values(answers).every(Boolean))b.append(button('Happy with everything',()=>sendReview('Happy with everything'),'primary'));
  else b.append(button('Decide for me',()=>sendReview('Decide for me')),button('Apply my changes',()=>sendReview('Apply my changes'),'primary'));
 }else if(ready()){
   b.append(button('Edit this reel · '+mm(data.target),copy,'primary'));
 }else if(hasEdit()&&!draft.length){
   const approve=button('Approve these moments',()=>act('approve',{turn:'Approve these moments',manifest:data.manifest,settings}),'primary');
   approve.disabled=draft.swap.size>0;b.append(approve);
 }else if(data.type!=='blocked'){
   const changeLength=hasEdit()||data.type==='length';
   const start=button(changeLength?'Update length':'Find moments',()=>act(changeLength?'length':'start',{length:draft.length,settings,theme:draft.theme,kind:draft.kind,origin:draft.origin}),'primary');
   start.id='primary';start.disabled=!(seconds(draft.length)>0)||(!pool.length&&!changeLength);b.append(start);
 }
}
function openFile(){api.show(settings.platform==='youtube'?'youtube-1080':'instagram-reels');}
function variation(){
 if(reviewing()){switchTab('Review');notify('Finish the four questions to make a different variation.');return;}
 version('variation');
}
function version(kind){
 const origin=data.version;
 receive({type:'draft',settings,media:pool,folder,library});
 draft.kind=kind;draft.origin=origin;notify('Choose the length for this version.');
}
function copy(){
 if(!finished())return;
 const length=data.target+' seconds';
 const b=$('commit');b.replaceChildren(button('Keep '+length,()=>{
   pendingAction='customize';
   act('start',{kind:'copy',origin:data.version,delivery_id:data.delivery_id,length,settings,replaceSong:!!changes.music});
 },'primary'),button('Cancel',commit));
 notify('Confirm the length for the editable copy. You can trim it before approval.');
}
function actions(){
 const a=$('actions');a.replaceChildren();
 if(finished()){
  a.append(button(reviewing()?'Review reel':'Open file',()=>reviewing()?switchTab('Review'):openFile(),'accent'),
     button('Different variation',variation,'primary'),button('Customize it myself',()=>{
      custom=true;
      copy();
     }));
  if(ready())a.append(button('Run it again',()=>version('again')));
  if(reviewing())a.append(button('Run it again',()=>{change('overall');switchTab('Review');notify('Overall marked for change. Answer the remaining questions.');}));
 }else if(hasEdit()){
  a.append(button('Review moments',()=>switchTab('Moments'),'accent'),button(custom?'Close editing tools':'Customize it myself',()=>{custom=!custom;actions();tools();}));
 }else if(data.type==='blocked')a.append(button('Resume',()=>act('resume'),'primary'));
 else a.append(el('span','hint',pool.length?'Choose a length to find highlights automatically.':'Your episodes stay on this Mac.'));
}
function focusClip(i){
 if(playingSource){loadMonitor();mediaPool();timeline();}
 selected=i;seek(work[i].at+.03);mark();tools();
}
function mark(){
 if(!work.length||playingSource)return;
 if(!sequence)selected=Math.max(0,work.findLastIndex(c=>c.at<=head));
 document.querySelectorAll('#picture .clip').forEach((b,i)=>b.classList.toggle('selected',i===selected));
 document.querySelectorAll('.moment').forEach((b,i)=>b.classList.toggle('on',i===selected));
}
function edit(op,n=0){
 if(!hasEdit())return;
 const seq=work.map(c=>({id:c.id,left:0,right:0}));
 let i=selected;
 if(op==='drop'){
   if(seq.length<2)return notify('Keep at least one moment.');
   seq.splice(i,1);
 }else if(op==='up'||op==='down'){
   const j=i+(op==='up'?-1:1);if(!seq[j])return;
   [seq[i],seq[j]]=[seq[j],seq[i]];
 }else{
   if(!Number.isInteger(n)||n<1||Math.round(work[i].duration*30)-n<45)return notify('Keep at least 1.5 seconds of this moment.');
   const safe=work[i][op==='left'?'trimLeft':'trimRight']||0;
   if(n>safe)return notify(safe?'Trim up to '+safe+' frames here to keep the whole thought.':'No spare pause here. You can replace or drop this moment.');
   seq[i][op]=n;
 }
 let frames=150;
 for(const [j,x] of seq.entries()){
   const c=work[x.id];frames+=Math.round(c.duration*30)-x.left-x.right;
   if(j&&c.fadeIn&&work[seq[j-1].id].fadeOut)frames-=3;
 }
 const length=+(frames/30).toFixed(3)+' seconds';
 $('commit').replaceChildren(button('Use '+length,()=>{
   pendingAction='customize';act('edit',{manifest:data.manifest,clips:seq,length,settings});
 },'primary'),button('Cancel',commit));
 notify('Confirm the new running time. You will see the updated sequence before approval.');
}
function tools(){
 const t=$('tools');t.replaceChildren();
 if(!data.clips||playingSource)return;
 if(hasEdit()&&custom){
   const amount=el('input');amount.type='number';amount.min='1';amount.step=1;amount.value='1';amount.title='Frames to trim';amount.setAttribute('aria-label',amount.title);
   t.append(button('←',()=>edit('up'),'','Move earlier'),button('→',()=>edit('down'),'','Move later'),
   button('Trim start',()=>edit('left',+amount.value)),amount,button('Trim end',()=>edit('right',+amount.value)),button('Drop',()=>edit('drop')),el('small','','frames · length follows edit'));
 }else if(ready())t.append(button('Edit a copy · '+mm(data.target),copy));
 else if(hasEdit())t.append(button('Edit clips',()=>{custom=true;actions();tools();}));
 else t.append(button('Edit captions',()=>switchTab('Captions')),button('Music timing',()=>switchTab('Music')));
}
function timeline(){
 tools();const lanes=$('lanes');lanes.replaceChildren();$('heads').replaceChildren(el('div'));
 const ruler=el('div');ruler.id='ruler';lanes.append(ruler);
 const items=[['V1','Video','picture','Moments'],['A1',finished()?'Music':'Audio','wave','Music'],['CC','Captions','text','Captions']];
 for(const [id,name,cls,target] of items){
   const track=el('div','lane');track.id=cls;lanes.append(track);
   const b=button('',()=>switchTab(target),'icon','Edit '+name.toLowerCase());b.append(icon('M3 6h5m4 0h9M3 12h11m4 0h3M3 18h3m4 0h11M8 4v4m8 2v4M7 16v4',15));
   $('heads').append(row(el('b','',id),el('span','fill',name),b));
 }
 const needle=el('div');needle.id='needle';lanes.append(needle);
 const end=total||120,scale=+$('zoom').value;lanes.style.width=(scale*100)+'%';
 const marks=Math.max(2,Math.floor($('scroll').clientWidth*scale/95));
 const step=[1,2,5,10,15,20,30,60,120,300,600].find(x=>end/x<=marks)||Math.ceil(end/marks);
 ruler.style.setProperty('--tick',(step/end*10)+'%');
 for(let t=0;t<end;t+=step){const x=el('span','',mm(t));x.style.left=t/end*100+'%';ruler.append(x);}
 lanes.onclick=e=>{const r=lanes.getBoundingClientRect();seek((e.clientX-r.left)/r.width*total);};
 function place(v,t,d){v.style.left=t/end*100+'%';v.style.width=d/end*100+'%';return v;}
 if(work.length&&!playingSource){
   for(const [name,t,d] of [['Intro',0,2],['End',end-3,3]])$('picture').append(place(button(name,e=>{e.stopPropagation();seek(t);},'track card'),t,d));
   work.forEach((c,i)=>{
     const b=place(button('',e=>{e.stopPropagation();focusClip(i);},'track clip',c.quote),c.at,c.duration);
     b.append(el('div','name',c.episode),img(data.strips[i]||pool[c.media].thumb));$('picture').append(b);
   });
   const cues=data.cues||work.map(c=>({time:c.at,end:c.at+c.duration,text:c.quote}));
   cues.forEach((c,i)=>{
     const b=button(c.text,e=>{e.stopPropagation();seek(c.time+.01);switchTab('Captions');if(reviewing())$('controls').querySelectorAll('textarea')[i]?.focus();},'track cue',c.text);
     $('text').append(place(b,c.time,c.end-c.time));
   });
   const canvas=el('canvas');$('wave').append(canvas);
   if(!finished())Object.assign(canvas.style,{marginLeft:2/end*100+'%',width:(end-5)/end*100+'%'});
   const wave=data.wave;canvas.width=Math.min(16000,Math.max(500,Math.round(canvas.clientWidth*2)));canvas.height=150;
   const ctx=canvas.getContext('2d'),max=wave.reduce((a,b)=>Math.max(a,b),1);
   ctx.fillStyle='#55d9ab';
   for(let x=0;x<canvas.width;x++){
     const a=Math.floor(x*wave.length/canvas.width),b=Math.ceil((x+1)*wave.length/canvas.width);
     const h=70*Math.pow(Math.max(...wave.slice(a,b))/max,.8);ctx.fillRect(x,75-h,1,2*h+1);
   }
   mark();
 }else{
   $('picture').append(el('span','hint',pool.length?'The sequence appears after you find moments.':'Choose episodes to start a sequence.'));
   $('wave').classList.add('vacant');
 }
 cursor();
}
$('zoom').oninput=()=>{$('zoomN').value=$('zoom').value;paint($('zoom'));timeline();};
$('zoomN').onchange=()=>{$('zoom').value=$('zoomN').value;$('zoom').oninput();};
window.onresize=()=>timeline();
api.observe(receive);api.genres().then(a=>{genres=a;inspector();});paint($('zoom'));receive({type:'home'});
