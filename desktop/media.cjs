'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {Readable}=require('node:stream');
const {digest}=require('./check.cjs');
const ids=new Map();
function grant(file,kind='video/mp4'){
 const id=crypto.randomUUID();ids.set(id,{file,kind,info:fs.statSync(file)});return 'sizle://local/'+id;
}
function revoke(){ids.clear();}
function stream(req){
 const rec=ids.get(req.url.replace(/^sizle:\/\/local\//,''));
 if(!rec)return new Response(null,{status:404});
 const {file,info,kind}=rec;
 let stat;
 try{stat=fs.lstatSync(file);}catch{return new Response(null,{status:410});}
 if(!stat.isFile()||stat.ino!==info.ino||stat.mtimeMs!==info.mtimeMs||stat.ctimeMs!==info.ctimeMs||stat.size!==info.size)return new Response(null,{status:410});
 const range=req.headers.get('range'),size=info.size,m=range?.match(/^bytes=(\d*)-(\d*)$/);
 const start=m?(m[1]?Number(m[1]):Math.max(0,size-Number(m[2]))):0;
 const end=m&&m[1]&&m[2]?Math.min(size-1,Number(m[2])):size-1;
 if(start>end||(range&&!m))return new Response(null,{status:416});
 const headers={'Content-Type':kind,'Accept-Ranges':'bytes','Cache-Control':'no-store','Content-Length':String(end-start+1)};
 if(m)headers['Content-Range']='bytes '+start+'-'+end+'/'+size;
 return new Response(req.method==='HEAD'?null:Readable.toWeb(fs.createReadStream(file,{start,end})),{status:m?206:200,headers});
}
function read(f){return JSON.parse(fs.readFileSync(f,'utf8'));}
function sources(media,paths){
 return media.map((row,i)=>({...row,url:grant(paths[i],({'.mov':'video/quicktime','.webm':'video/webm','.mkv':'video/x-matroska'})[path.extname(paths[i]).toLowerCase()])}));
}
async function decorate(root,event,delivered,launch){
 const run=read(path.join(root,'active.json')).path;
 const state=read(path.join(run,'project_state.json'));
 const rows=state.episodes,paths=rows.map(x=>x.path);
 const data={rows,key:event.key,clips:event.clips};
 if(delivered){
  const status=read(path.join(run,'MUSIC_STATUS.json')),receipt=read(path.join(delivered.dir,'DELIVERY.json'));
  const track=path.resolve(run,status.track.file);
  if(!track.startsWith(run+path.sep)||fs.realpathSync(track)!==track||await digest(track)!==receipt.track_sha256)throw Error('Track changed');
  Object.assign(data,{song:track,offset:event.musicStart,duration:event.duration,output:delivered.files['youtube-1080']});
  event.videos={};
  for(const [key,f] of Object.entries(delivered.files))event.videos[key]={url:grant(f),bytes:fs.statSync(f).size};
  const fd=fs.openSync(track,'r'),b=Buffer.alloc(12);
  try{fs.readSync(fd,b);}finally{fs.closeSync(fd);}
  event.song=grant(track,b.toString('ascii',0,4)==='RIFF'?'audio/wav':b.toString('ascii',4,8)==='ftyp'?'audio/mp4':b.toString('ascii',0,4)==='OggS'?'audio/ogg':b.toString('ascii',0,4)==='fLaC'?'audio/flac':'audio/mpeg');
 }
 const a=await launch('monitor',data,false);
 for(const r of event.library||[])if(r.id===event.key)r.thumb=a.thumb;
 Object.assign(event,{media:sources(a.media,paths),strips:a.strips,wave:a.wave,folder:read(path.join(run,'request.json')).folder||path.basename(path.dirname(paths[0]))});
 return paths;
}
module.exports={decorate,stream,sources,revoke};
