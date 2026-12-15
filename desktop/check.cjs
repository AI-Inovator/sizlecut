'use strict';
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
async function digest(file) {
  const hash = crypto.createHash('sha256');
  for await (const data of fs.createReadStream(file)) hash.update(data);
  return hash.digest('hex');
}
async function release(root, candidate) {
  if (typeof candidate !== 'string') throw Error('No release');
  const dir = fs.realpathSync(candidate);
  if(dir!==candidate)throw Error('Aliased delivery path');
  const base = fs.realpathSync(path.join(root, 'Runs'));
  const rel = path.relative(base, dir).split(path.sep);
  if(rel.length!==4 || !/^[a-f0-9]{64}$/.test(rel[0]) || !/^v[1-9]\d*$/.test(rel[1]) ||
     rel[2]!=='exports' || !/^round-\d{4,}$/.test(rel[3]))throw Error('Unexpected folder');
  const run = path.dirname(path.dirname(dir));
  const local = (p) => {
    if (fs.realpathSync(p)!==p || !fs.lstatSync(p).isFile()) throw Error('Non-local result');
    return p;
  };
  const read = (p) => JSON.parse(fs.readFileSync(local(p),'utf8'));
  const evidence = (p) => path.join(run,p);
  const output = (p) => path.join(dir,p);
  const report = read(evidence('MUSIC_VERIFICATION.json'));
  const receipt = read(output('DELIVERY.json'));
  const review=read(evidence('REVIEW.json'));
  const state=read(evidence('project_state.json'));
  const last=review.rounds.at(-1);
  if(read(path.join(fs.realpathSync(root),'active.json')).path!==run || state.run_id!==receipt.run_id ||
     state.input_set!==rel[0] || 'v'+state.version!==rel[1] ||
     !Number.isSafeInteger(receipt.round) || receipt.round<1 || rel[3]!=='round-'+String(receipt.round).padStart(4,'0') ||
     receipt.round!==review.current_round || review.rounds.length!==receipt.round ||
     last.delivery_id!==receipt.delivery_id || last.status!==review.status ||
     !['prepared','awaiting_answers','complete'].includes(last.status))throw Error('Inactive delivery');
  const ready = read(evidence('READY.json'));
  const snapshot = await digest(evidence('MUSIC_VERIFICATION.json'));
  if (ready.project!==await digest(evidence('project_state.json')) ||
      ready.review!==await digest(evidence('REVIEW.json')) || ready.status!==await digest(evidence('MUSIC_STATUS.json')) ||
      ready.report !== snapshot || receipt.report_sha256 !== snapshot ||
      read(evidence('PAIR_STATUS.json')).verified_sha256 !== snapshot ||
      ready.delivery !== await digest(output('DELIVERY.json')) ||
      read(evidence('MUSIC_STATUS.json')).state !== 'VERIFIED' ||
      !report.master_sha256 || report.master_sha256!==receipt.master_sha256 ||
      report.run_id !== receipt.run_id || report.pass !== true || report.delivery_ready !== true ||
      !report.checks.length || !report.checks.every(c=>c.pass===true) ||
      report.exports.length!==2 || report.track_sha256!==receipt.track_sha256 ||
      await digest(local(output('MUSIC_LICENSE.md'))) !== receipt.license_sha256) throw Error('Invalid report');
  const files={};
  for (const [key,shape] of [['youtube-1080','1920,1080'],['instagram-reels','1080,1920']]) {
    const item=report.exports.find(v=>v.platform===key);
    const file=local(output(key+'.mp4'));
    const meta=read(file+'.source.json');
    if (!item || item.dimensions.join()!==shape || item.bed.pass!==true || meta.candidate!==false ||
        meta.master_sha256!==report.master_sha256 || meta.delivery_id!==receipt.delivery_id || meta.platform!==key || meta.export_sha256!==item.sha256 ||
        receipt.files[key]!==item.sha256 || await digest(file)!==item.sha256) throw Error('Invalid video');
    files[key]=file;
  }
  if (receipt.files['youtube-1080']===receipt.files['instagram-reels']) throw Error('Duplicate');
  return {dir,files};
}
module.exports={release,digest};
