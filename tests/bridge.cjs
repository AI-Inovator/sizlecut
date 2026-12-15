// Run after tests/variation.py against its private fixture directory.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const R=path.resolve(process.env.SIZLECUT_TEST_APP||path.join(__dirname,'../Sizlecut.app'),'Contents/Resources');
const m=require(path.join(R,'app/media.cjs'));
const root=fs.realpathSync(path.resolve(process.argv[2],'Productions'));
async function launch(script,data){
 const raw=execFileSync(process.env.SIZLECUT_TEST_PYTHON||'python3',[path.join(R,'engine/scripts',script+'.py')],{cwd:root,input:JSON.stringify(data),encoding:'utf8',maxBuffer:50000000});
 return JSON.parse(raw.trim().split('\n').pop());
}
(async()=>{
 const e=await launch('engine',{root,action:'resume'});assert.equal(e.type,'review');
 const d=await require(path.join(R,'app/check.cjs')).release(root,e.directory);
 delete e.directory;
 await m.decorate(root,e,d,launch);
 assert(e.library.length===2 && e.library.find(r=>r.id===e.key).thumb.startsWith('data:image/jpeg'));
 assert(e.wave.length===4096&&e.wave.some(v=>v>0));
 assert(e.strips.length===e.clips.length&&e.strips.every(v=>v.startsWith('data:image/jpeg')));
 for(const url of [e.song,e.media[0].url,...Object.values(e.videos).map(v=>v.url)]){
   const r=m.stream(new Request(url,{headers:{Range:'bytes=0-15'}}));
   assert.equal(r.status,206);assert.equal((await r.arrayBuffer()).byteLength,16);
 }
 assert(!JSON.stringify(e).includes(root));
 console.log('PASS packaged monitor + release guard + renderer payload, audio, two verified videos, source range playback and library thumbnail');
})().catch(e=>{console.error(e);process.exit(1)});
