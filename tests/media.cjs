const {test}=require('node:test'),fs=require('node:fs'),os=require('node:os'),path=require('node:path'),assert=require('node:assert/strict');
const m=require('../desktop/media.cjs');
test('opaque local URLs, range requests, changes and revocation',async t=>{
 const d=fs.mkdtempSync(path.join(os.tmpdir(),'monitor-')),file=path.join(d,'episode.mp4');
 t.after(()=>fs.rmSync(d,{recursive:true,force:true}));
 fs.writeFileSync(file,'0123456789');
 const url=m.sources([{}],[file])[0].url;
 assert(!url.includes('episode'));
 const r=m.stream(new Request(url,{headers:{Range:'bytes=2-4'}}));
 assert.equal(r.status,206);assert.equal(await r.text(),'234');
 fs.appendFileSync(file,'0');assert.equal(m.stream(new Request(url)).status,410);
 m.revoke();assert.equal(m.stream(new Request(url)).status,404);
});
