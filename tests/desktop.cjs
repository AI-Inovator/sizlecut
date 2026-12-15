'use strict';
const test=require('node:test'), assert=require('node:assert/strict');
const fs=require('node:fs'), path=require('node:path'), os=require('node:os');
const {release,digest}=require('../desktop/check.cjs');
test('show only the exact checked pair',async t=>{
 const root=fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(),'sizlecut-')));
 t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
 const set='a'.repeat(64),run=path.join(root,'Runs',set,'v2'), dir=path.join(run,'exports','round-10001');
 fs.mkdirSync(dir,{recursive:true});
 const put=(base,name,obj)=>fs.writeFileSync(path.join(base,name),JSON.stringify(obj));
 const report={master_sha256:'fixture',pass:true,run_id:'demo',delivery_ready:true,checks:[{pass:true}],track_sha256:'track',exports:[]};
 const receipt={master_sha256:'fixture',round:10001,files:{},delivery_id:'pair',run_id:'demo',track_sha256:'track'};
 for (const [key,dimensions] of [['youtube-1080',[1920,1080]],['instagram-reels',[1080,1920]]]) {
   const file=path.join(dir,key+'.mp4');
   fs.writeFileSync(file,'test only '+key);
   const h=receipt.files[key]=await digest(file);
   report.exports.push({platform:key,dimensions,bed:{pass:true},sha256:h});
   put(dir,key+'.mp4.source.json',{master_sha256:'fixture',platform:key,candidate:false,delivery_id:'pair',export_sha256:h});
 }
 put(root,'active.json',{path:run});
 put(run,'project_state.json',{run_id:'demo',input_set:set,version:2});
 put(run,'REVIEW.json',{status:'prepared',current_round:10001,rounds:[...Array(10000).fill({}),{status:'prepared',delivery_id:'pair'}]});
 put(dir,'MUSIC_LICENSE.md','Test receipt');
 receipt.license_sha256=await digest(path.join(dir,'MUSIC_LICENSE.md'));
 put(run,'MUSIC_VERIFICATION.json',report);
 receipt.report_sha256=await digest(path.join(run,'MUSIC_VERIFICATION.json'));
 put(dir,'DELIVERY.json',receipt);
 put(run,'MUSIC_STATUS.json',{state:'VERIFIED'});
 put(run,'PAIR_STATUS.json',{verified_sha256:receipt.report_sha256});
 await assert.rejects(release(root,dir));
 put(run,'READY.json',{project:await digest(path.join(run,'project_state.json')),
   review:await digest(path.join(run,'REVIEW.json')),status:await digest(path.join(run,'MUSIC_STATUS.json')),
   report:receipt.report_sha256,delivery:await digest(path.join(dir,'DELIVERY.json'))});
 assert.equal(Object.keys((await release(root,dir)).files).length,2);
 for (const f of ['instagram-reels.mp4','youtube-1080.mp4','instagram-reels.mp4.source.json','MUSIC_LICENSE.md','DELIVERY.json','../../REVIEW.json','../../project_state.json','../../PAIR_STATUS.json','../../MUSIC_STATUS.json','../../MUSIC_VERIFICATION.json']){
   const file=path.resolve(dir,f),before=fs.readFileSync(file);
   fs.writeFileSync(file,'{}');
   await assert.rejects(release(root,dir),f);fs.writeFileSync(file,before);
 }
 const file=path.join(dir,'youtube-1080.mp4');
 fs.renameSync(file,file+'.original');fs.symlinkSync(file+'.original',file);
 await assert.rejects(release(root,dir));
 await assert.rejects(release(root,path.dirname(dir)));
});
