'use strict';
const {protocol,app,BrowserWindow,dialog,ipcMain,session,shell,powerSaveBlocker,Menu} = require('electron');
const {spawn} = require('node:child_process');
const path = require('node:path');
const fs = require('node:fs');
const readline = require('node:readline');
const {pathToFileURL} = require('node:url');
const {release,digest} = require('./check.cjs');
const media=require('./media.cjs');
protocol.registerSchemesAsPrivileged([{scheme:'sizle',privileges:{standard:true,secure:true,stream:true,supportFetchAPI:true}}]);
app.enableSandbox();
app.setName('Sizlecut');
const smoke=process.argv.includes('--sizlecut-preflight');
if(smoke)app.setPath('userData',fs.mkdtempSync(path.join(app.getPath('temp'),'Sizlecut-smoke-')));
app.commandLine.appendSwitch('disable-background-networking');
app.commandLine.appendSwitch('disable-component-update');
app.commandLine.appendSwitch('disable-sync');
const entry=pathToFileURL(path.join(__dirname,'index.html')).href;
const resources=process.resourcesPath;
let win,job,root,delivered,selection=[],working=false;
function send(info){ if(win && !win.isDestroyed()) win.webContents.send('state',info); }
function approved(event) {
  return event.sender===win.webContents && event.senderFrame===win.webContents.mainFrame && event.senderFrame.url===entry;
}
async function checkFiles(){
  const manifest=JSON.parse(fs.readFileSync(path.join(resources,'runtime.json'),'utf8'));
  for (const [key,expected] of Object.entries(manifest)){
    if(await digest(path.join(resources,key))!==expected)throw Error('App files changed');
  }
}
function launch(script, payload, show){
  const executable=path.join(resources,'python/bin/python3.12');
  return new Promise((resolve,reject)=>{
    const child=spawn(executable,['-B',path.join(resources,'engine/scripts',script+'.py')],{
      cwd:root,detached:true,stdio:['pipe','pipe','pipe'],
      env:{PATH:path.join(resources,'media/bin')+':/usr/bin:/bin',HOME:app.getPath('home'),
        TMPDIR:app.getPath('temp'),LANG:'en_US.UTF-8',PYTHONUTF8:'1',PYTHONNOUSERSITE:'1',PYTHONDONTWRITEBYTECODE:'1',
        SIZLECUT_MODEL:path.join(root,'Models','large-v3-turbo-4df90f75'),SIZLECUT_BROWSER:path.join(resources,'browser/chrome-headless-shell'),
        SSL_CERT_FILE:path.join(resources,'python/lib/python3.12/site-packages/certifi/cacert.pem'),
        OPENBLAS_NUM_THREADS:'1',OMP_NUM_THREADS:'3',HF_HUB_OFFLINE:'1',HF_HUB_DISABLE_TELEMETRY:'1',
        HF_HUB_DISABLE_IMPLICIT_TOKEN:'1',DO_NOT_TRACK:'1',TOKENIZERS_PARALLELISM:'false'}
    });
    job=child;
    const watchdog=script==='preflight'?setTimeout(()=>{
      if(child.pid)try{process.kill(-child.pid,'SIGKILL');}catch{}
    },180000):null;
    let result=null;
    child.on('error',reject);
    child.stdin.on('error',()=>{});
    child.stderr.resume();
    const lines=readline.createInterface({input:child.stdout});
    lines.on('line',line=>{
      try{
        const e=JSON.parse(line);
        if(e.type==='progress' && show)send(e);
        if(['media','blocked','review','accepted','home','moments','healthy','length'].includes(e.type))result=e;
      }catch{}
    });
    child.on('close',code=>{
      clearTimeout(watchdog);job=null;
      if (code===0 && result)resolve(result);
      else reject(result?.type==='blocked'?result:Error('Local worker failed'));
    });
    child.stdin.end(JSON.stringify(payload));
  });
}
let checked=false,pending,folder='',own;
async function start(input={}){
  if(working)return;
  if(input.action==='resume'&&pending)input=pending;
  pending=input;
  working=true;delivered=null;media.revoke();
  if(input.settings&&own!==undefined)input.settings.own=own;
  if(input.options&&own)input.options.own=own;
  const awake=powerSaveBlocker.start('prevent-app-suspension');
  try{
    send({type:'progress',message:'Checking saved work'});
    if(!checked&&input.action==='new')await checkFiles();
    if(!checked&&input.action!=='new'){
      await checkFiles();
      if((await launch('model_cache',{},true)).type!=='healthy')throw Error('model check');
      if((await launch('preflight',{},false)).type!=='healthy')throw Error('tool check');
      checked=true;
    }
    pending=null;
    const event=await launch('engine',{...input,folder,episodes:selection,root},true);
    if(['review','accepted'].includes(event.type)){
      delivered=await release(root,event.directory);
      delete event.directory;
    }
    if(event.clips){
      selection=await media.decorate(root,event,delivered,launch);
      folder=event.folder;
    }
    if(event.type==='home'){selection=[];folder='';}
    own=undefined;
    send(event);
  }catch(e){
    delivered=null;
    send({type:'blocked',relax:e.relax,library:e.library,message:e.type==='blocked'?e.message:checked?
        'The current project could not be verified. No unchecked files will open.':'Built-in editor checks failed. No reel was released.'});
  }finally{working=false;powerSaveBlocker.stop(awake);}
}
function windowForApp(){
  win=new BrowserWindow({title:'Sizlecut',width:1520,height:940,minWidth:1024,minHeight:680,
    backgroundColor:'#19191e',titleBarStyle:'hiddenInset',show:false,
    webPreferences:{preload:path.join(__dirname,'preload.cjs'),contextIsolation:true,
      sandbox:true,nodeIntegration:false,webSecurity:true,devTools:false,webviewTag:false}});
  win.webContents.setWindowOpenHandler(()=>({action:'deny'}));
  win.webContents.on('will-navigate',e=>e.preventDefault());
  win.once('ready-to-show',()=>win.show());
  win.webContents.on('render-process-gone',()=>{
    dialog.showErrorBox('Sizlecut stopped','The editing window closed unexpectedly. No unchecked result will be opened.');
    app.quit();
  });
  win.loadFile(path.join(__dirname,'index.html')).then(async()=>{
    if(!smoke){if(fs.existsSync(path.join(root,'active.json'))||fs.existsSync(path.join(root,'Runs')))await start({action:'resume'});return;}
    // A developer-only cold launch. No episode, download or project is required.
    if(!await win.webContents.executeJavaScript("Boolean(window.sizlecut && typeof window.sizlecut.pick==='function' && document.querySelector('#primary').disabled && document.querySelector('#choose').onclick)"))throw Error('Renderer setup');
    await checkFiles();
    if((await launch('model_cache',{},true)).type!=='healthy')throw Error('model check');
      if((await launch('preflight',{},false)).type!=='healthy')throw Error('Worker setup');
    console.log('Sizlecut packaged preflight passed');
    app.exit(0);
  }).catch(()=>{
    if(!smoke)dialog.showErrorBox('Sizlecut is blocked','The app could not open its local editor. Your episodes are unchanged.');
    app.exit(1);
  });
  win.on('closed',()=>app.quit());
}
if(!app.requestSingleInstanceLock())app.quit();
else {
  app.on('second-instance',()=>{if(win){win.restore();win.focus();}});
  app.whenReady().then(()=>{
    root=path.join(app.getPath('userData'),'Productions');
    fs.mkdirSync(root,{recursive:true,mode:0o700});
    protocol.handle('sizle',media.stream);
    ipcMain.handle('genres',e=>approved(e)?JSON.parse(fs.readFileSync(path.join(resources,'engine/scripts/music-styles.json'),'utf8')).families:null);
    ipcMain.handle('audio',async(e,clear)=>{
      if(!approved(e)||working)return;
      if(clear){own='';return;}
      const result=await dialog.showOpenDialog(win,{title:'Add your own track',properties:['openFile'],filters:[{name:'Music',extensions:['wav','m4a','aac','mp3','ogg','flac']}]});
      const file=result.filePaths[0];
      if(result.canceled||working||!file||!fs.lstatSync(file).isFile())return;
      own=await digest(file);
      return path.basename(file);
    });
    session.defaultSession.setPermissionRequestHandler((_w,_p,cb)=>cb(false));
    session.defaultSession.setPermissionCheckHandler(()=>false);
    session.defaultSession.webRequest.onBeforeRequest({urls:['http://*/*','https://*/*','ws://*/*','wss://*/*']},(_r,cb)=>cb({cancel:true}));
    Menu.setApplicationMenu(Menu.buildFromTemplate([{label:'Sizlecut',submenu:[{role:'about'},{type:'separator'},{role:'hide'},{role:'quit'}]},{role:'editMenu'},{role:'windowMenu'}]));
    ipcMain.handle('pick',async(e,mode)=>{
      if(!approved(e)||working)return;
      const folders=mode==='folders';
      working=true;
      try{
        const result=await dialog.showOpenDialog(win,{
          title:folders?'Choose episode folders':'Choose episodes · Command-click to select several',
          buttonLabel:folders?'Use folders':'Use episodes',
          properties:[folders?'openDirectory':'openFile','multiSelections']});
        if(result.canceled)return;
        await checkFiles();
        const {accepted,skipped,...a}=await launch('monitor',{selection:result.filePaths},false);
        if(skipped.length){
          await dialog.showMessageBox(win,{type:'info',message:accepted.length+' usable episodes. '+skipped.length+' items skipped.',
            detail:skipped.join('\n'),buttons:['OK']});
        }
        if(!accepted.length)return;
        selection=accepted;
        delivered=null;media.revoke();
        folder=path.basename(path.dirname(selection[0]));
        return {...a,media:media.sources(a.media,selection),folder};
      }finally{working=false;}
    });
    ipcMain.on('action',(e,input)=>{
      if(!approved(e)||working||!input||!['start','edit','open','new','relax','approve','change','answer','resume','done','length'].includes(input.action))return;
      if(input.action==='start'&&!selection.length)return;
      if(input.action==='start'&&input.kind&&input.kind!=='variation'&&!delivered)return;
      void start(input);
    });
    ipcMain.on('show',async (e,key)=>{
      if(!approved(e))return;
      if(key==='guide'){
        try{
          const file='app/Sizlecut-Guide.pdf';
          const manifest=JSON.parse(fs.readFileSync(path.join(resources,'runtime.json'),'utf8'));
          const pdf=path.join(resources,file);
          if(await digest(pdf)!==manifest[file]||await shell.openPath(pdf))throw Error('guide');
        }catch{dialog.showErrorBox('How to use','The guide could not be verified or opened.');}
        return;
      }
      if(!delivered||working)return;
      try{const verified=await release(root,delivered.dir);if(key==='credit')shell.showItemInFolder(path.join(verified.dir,'MUSIC_LICENSE.md'));
        else if(['youtube-1080','instagram-reels'].includes(key))await shell.openPath(verified.files[key]);
        else shell.showItemInFolder(verified.files['youtube-1080']);}
      catch{delivered=null;send({type:'blocked',message:'A checked file has changed. Both videos have been withheld.'});}
    });
    windowForApp();
  }).catch(()=>{
    if(!smoke)dialog.showErrorBox('Sizlecut is blocked','The app could not open its private project folder.');
    app.exit(1);
  });
  app.on('before-quit',()=>{if(job?.pid)try{process.kill(-job.pid,'SIGTERM');}catch{}});
}
