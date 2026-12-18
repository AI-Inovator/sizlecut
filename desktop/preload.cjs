const {contextBridge,ipcRenderer}=require('electron');
contextBridge.exposeInMainWorld('sizlecut',{
  pick:mode=>ipcRenderer.invoke('pick',mode),
  genres:()=>ipcRenderer.invoke("genres"),audio:clear=>ipcRenderer.invoke("audio",clear),
  act:data=>ipcRenderer.send('action',data),
  show:key=>ipcRenderer.send('show',key),
  observe:fn=>{ipcRenderer.on('state',(_e,state)=>fn(state));}
});
