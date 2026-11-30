'use strict';

const { app, BrowserWindow, WebContentsView, dialog, ipcMain, protocol, session, Menu, nativeTheme } = require('electron');
const fs = require('node:fs/promises');
const path = require('node:path');
const { randomUUID } = require('node:crypto');
const { safeWebUrl, navigationTarget, cleanTitle, sanitizeStore, WALLPAPERS, THEMES, validAccent, validBookmarkIcon } = require('./lib/navigation.cjs');
const { openAssistantTerminal, openProfileWindow } = require('./lib/desktop-launch.cjs');
const { listModels, chat } = require('./lib/ollama.cjs');
const { requestTabClose, canCloseTab } = require('./lib/tab-close.cjs');

const UI_URL = 'kernova://app/index.html';
const UI_ROOT = path.join(__dirname, 'ui');
const WINDOWS_TITLE_BAR = {
  dark: { color: '#171c1b', symbolColor: '#f0f5f2', height: 40 },
  light: { color: '#dce7df', symbolColor: '#1b3027', height: 40 },
};
const REMOTE_PREFERENCES = Object.freeze({ nodeIntegration:false, nodeIntegrationInSubFrames:false, nodeIntegrationInWorker:false, contextIsolation:true, sandbox:true, webSecurity:true, allowRunningInsecureContent:false, webviewTag:false, safeDialogs:true, navigateOnDragDrop:false });
const MAX_TABS = 20;
app.setName('KERNOVA Browser');
app.enableSandbox();
protocol.registerSchemesAsPrivileged([{scheme:'kernova',privileges:{standard:true,secure:true,supportFetchAPI:true}}]);

let win;
let browserSession;
let storePath;
let stored = sanitizeStore({});
let activeTabId = '';
let panelOpen = false;
let notice = null;
let viewport = {x:0,y:0,width:0,height:0};
let aiController = null;
let emitTimer = null;
let saveChain = Promise.resolve();
let pageContext = null;
let closePhase = 'open';
let focusPending = null;
let captureRequest = 0;
const tabs = [];
const downloads = new Map();
const ai = {connected:false,checking:false,models:[],model:'qwen3:8b',busy:false,messages:[],error:null,context:null};

function activeTab() { return tabs.find(tab => tab.id === activeTabId); }
function liveWindow() { return win && !win.isDestroyed(); }
function titleBarColors() {
  const theme = stored.settings.theme;
  return WINDOWS_TITLE_BAR[theme === 'device' ? (nativeTheme.shouldUseDarkColors ? 'dark' : 'light') : theme];
}
function browserState() {
  return {
    tabs:tabs.map(tab => ({id:tab.id,title:tab.title,url:tab.url,loading:tab.loading,error:tab.error,
      canGoBack:Boolean(tab.view && !tab.view.webContents.isDestroyed() && tab.view.webContents.navigationHistory.canGoBack()),
      canGoForward:Boolean(tab.view && !tab.view.webContents.isDestroyed() && tab.view.webContents.navigationHistory.canGoForward())})),
    activeTabId,bookmarks:stored.bookmarks,history:stored.history,settings:stored.settings,panelOpen,
    downloads:[...downloads.values()].map(({item,...download})=>download),ai,notice,
  };
}
function emitState(immediate = false) {
  if (!liveWindow()) return;
  if (immediate) { clearTimeout(emitTimer); emitTimer=null; win.webContents.send('kernova:state',browserState()); return; }
  if (!emitTimer) emitTimer=setTimeout(()=>{emitTimer=null;if(liveWindow())win.webContents.send('kernova:state',browserState());},40);
}
function notify(message) { notice=message;emitState(); }
function persist() {
  const content=JSON.stringify(stored,null,2);
  saveChain=saveChain.then(async()=>{
    await fs.mkdir(path.dirname(storePath),{recursive:true});
    await fs.writeFile(storePath+'.tmp',content,{mode:0o600});
    await fs.rename(storePath+'.tmp',storePath);
  }).catch(()=>notify('Your browser settings could not be saved on this device.'));
}
function clearContext() { captureRequest++;pageContext=null;ai.context=null; }
function invalidateContext(tab) { tab.generation++; if(pageContext?.tabId===tab.id)clearContext(); }
function remember(tab) {
  if (!safeWebUrl(tab.url)) return;
  const entry={url:tab.url,title:tab.title,at:Date.now()};
  stored.history=[entry,...stored.history.filter(item=>item.url!==entry.url)].slice(0,1000);
  persist();
}
function layout() {
  if(!liveWindow())return;
  const [width,height]=win.getContentSize();
  const bounds={x:Math.max(0,Math.min(width,Math.round(viewport.x))),y:Math.max(0,Math.min(height,Math.round(viewport.y))),width:0,height:0};
  bounds.width=Math.max(0,Math.min(width-bounds.x,Math.round(viewport.width)));
  bounds.height=Math.max(0,Math.min(height-bounds.y,Math.round(viewport.height)));
  for(const tab of tabs) {
    if(!tab.view||tab.view.webContents.isDestroyed())continue;
    const visible=tab.id===activeTabId&&Boolean(tab.url)&&!tab.error&&bounds.width>0&&bounds.height>0;
    tab.view.setVisible(visible);
    if(visible) {
      tab.view.setBounds(bounds);
      if(focusPending===tab.id) {
        focusPending=null;
        tab.view.webContents.focus();
      }
    }
  }
}
function activateTab(id, keepTabFocus = false) {
  const selected=tabs.find(tab=>tab.id===id);
  if(!selected)throw new Error('That tab is no longer open.');
  activeTabId=id;
  const focusPage=!keepTabFocus&&selected.view&&selected.url&&!selected.error;
  focusPending=focusPage?id:null;
  layout();emitState(true);
  if(!focusPage&&liveWindow()&&!keepTabFocus) {
    win.webContents.focus();
    if(!selected.url)win.webContents.send('kernova:shortcut','focus-address');
  }
}
function makeTab(url='',options={}) {
  if(tabs.length>=MAX_TABS)throw new Error('Close a tab before opening more. This preview supports 20 tabs.');
  const safe=url?safeWebUrl(url):'';
  if(url&&!safe)throw new Error('Only HTTP and HTTPS pages can open in browser tabs.');
  const tab={id:randomUUID(),title:safe?new URL(safe).hostname:'New tab',url:safe,pendingUrl:safe,loading:false,error:null,view:null,generation:0,loadRequest:0};
  tabs.push(tab);
  if(options.view)attachView(tab,options.view);
  else if(safe){attachView(tab);loadTab(tab,safe);}
  if(options.background)emitState(true);
  else activateTab(tab.id);
  return tab;
}
function attachView(tab,existing) {
  const view=existing||new WebContentsView({webPreferences:{...REMOTE_PREFERENCES,session:browserSession}});
  tab.view=view;
  view.setVisible(false);win.contentView.addChildView(view);
  const contents=view.webContents;
  contents.setWindowOpenHandler(details=>{
    const target=safeWebUrl(details.url);
    if(closePhase!=='open')return {action:'deny'};
    if(!target||tabs.length>=MAX_TABS) {
      notify(!target?'This link uses a destination this preview cannot open.':'Close a tab before opening more.');
      return {action:'deny'};
    }
    return {action:'allow',outlivesOpener:true,overrideBrowserWindowOptions:{webPreferences:{...REMOTE_PREFERENCES,session:browserSession,preload:undefined}},createWindow:options=>{
      // Let Chromium perform the navigation, preserving POST, referrer and opener behavior.
      const child=new WebContentsView({webContents:options.webContents});
      const background=details.disposition==='background-tab'||activeTabId!==tab.id;
      const newTab=makeTab(target,{view:child,background});
      newTab.loading=true;emitState();
      return newTab.view.webContents;
    }};
  });
  const restrict=event=>{
    if(event.isMainFrame===false)return;
    if(!safeWebUrl(event.url)){event.preventDefault();notify('This link is not an HTTP or HTTPS webpage.');}
  };
  contents.on('will-navigate',restrict);
  contents.on('will-redirect',restrict);
  contents.on('will-frame-navigate',event=>{
    if(event.isMainFrame&&!safeWebUrl(event.url)){event.preventDefault();notify('This destination cannot open in a browser tab.');}
  });
  contents.on('will-attach-webview',event=>event.preventDefault());
  contents.on('will-prevent-unload',event=>{
    const closing=closePhase!=='open'||Boolean(tab.closeRequest);
    const leave=dialog.showMessageBoxSync(win,{
      type:'question', title:'Unsaved changes',
      message:`Leave ${tab.title}?`, detail:'Changes you made may not be saved.',
      buttons:['Stay','Leave'], defaultId:0, cancelId:0, noLink:true,
    })===1;
    if(leave)event.preventDefault();
    else if(!closing) {
      tab.url=safeWebUrl(contents.getURL())||tab.url;
      tab.title=cleanTitle(contents.getTitle(),tab.title);
      tab.pendingUrl='';
      tab.loading=contents.isLoading();
      emitState();layout();
    }
  });
  contents.on('did-start-navigation',event=>{
    if(event.isMainFrame){invalidateContext(tab);tab.error=null;if(safeWebUrl(event.url))tab.pendingUrl=event.url;emitState();}
  });
  contents.on('did-start-loading',()=>{tab.loading=true;emitState();});
  contents.on('did-stop-loading',()=>{tab.loading=false;const actual=safeWebUrl(contents.getURL());if(!tab.error&&actual)tab.url=actual;tab.pendingUrl='';emitState();layout();});
  contents.on('did-navigate',(_event,url)=>{
    if(safeWebUrl(url)){tab.url=url;tab.error=null;remember(tab);emitState();layout();}
  });
  contents.on('did-navigate-in-page',(_event,url,isMainFrame)=>{
    if(isMainFrame&&safeWebUrl(url)){invalidateContext(tab);tab.url=url;remember(tab);emitState();}
  });
  contents.on('page-title-updated',(_event,title)=>{tab.title=cleanTitle(title,tab.title);emitState();});
  contents.on('did-finish-load',()=>{if(!tab.error)remember(tab);emitState();});
  contents.on('did-fail-load',(_event,code,_description,url,isMainFrame)=>{
    if(!isMainFrame||code===-3)return;
    if(tab.pendingUrl&&safeWebUrl(url)!==safeWebUrl(tab.pendingUrl))return;
    tab.loading=false;tab.error=code===-105?'The website could not be found. Check its address and your connection.':code<=-200&&code>=-299?'This page has a certificate problem. KERNOVA did not bypass the security check.':'This page could not load. Check your connection or try another address.';
    if(safeWebUrl(url))tab.url=url;emitState();layout();
  });
  contents.on('render-process-gone',()=>{tab.loading=false;tab.error='This tab stopped responding. Reload the page to continue.';emitState();layout();});
  contents.on('destroyed',()=>{
    if(liveWindow())win.contentView.removeChildView(view);
    tab.view=null;
    removeTab(tab.id);
  });
  return view;
}
function loadTab(tab,url) {
  const safe=safeWebUrl(url);if(!safe)throw new Error('Only HTTP and HTTPS addresses are supported.');
  if(!tab.view||tab.view.webContents.isDestroyed())attachView(tab);
  invalidateContext(tab);tab.url=safe;tab.pendingUrl=safe;tab.title=new URL(safe).hostname;tab.error=null;tab.loading=true;
  const request=++tab.loadRequest;const contents=tab.view.webContents;
  contents.loadURL(safe).catch(error=>{
    if(!tabs.includes(tab)||tab.loadRequest!==request||tab.view?.webContents!==contents||tab.url!==safe)return;
    if(error?.code==='ERR_ABORTED'||error?.errno===-3)return;
    if(!tab.error){tab.error='This page could not load. Check the address and your connection.';tab.loading=false;emitState();layout();}
  });
  layout();emitState(true);
}
function removeTab(id) {
  const index=tabs.findIndex(tab=>tab.id===id);if(index<0)return;
  tabs.splice(index,1);
  if(pageContext?.tabId===id)clearContext();
  if(closePhase==='closing-tabs')return;
  if(!tabs.length)makeTab();
  else if(activeTabId===id)activateTab(tabs[Math.min(index,tabs.length-1)].id);
  else emitState(true);
}
async function closeTab(id) {
  const tab=tabs.find(item=>item.id===id);
  if(!tab)return;
  const contents=tab.view?.webContents;
  if(!contents||contents.isDestroyed()){removeTab(id);return;}
  if(tab.closeRequest)return tab.closeRequest;
  // Publish the attempt before Electron can synchronously dispatch any events.
  tab.closeRequest=Promise.resolve().then(()=>requestTabClose(contents));
  try {return await tab.closeRequest;}
  finally {tab.closeRequest=null;}
}
async function closeWindow(window) {
  const selected=activeTab();
  const candidates=[selected,...tabs.filter(tab=>tab!==selected)].filter(Boolean);
  const checked=[];
  for(const tab of candidates) {
    if(tab.closeRequest&&!(await tab.closeRequest))return;
    const contents=tab.view?.webContents;
    if(!contents||contents.isDestroyed())continue;
    const generation=tab.generation;
    if(!(await canCloseTab(contents)))return;
    checked.push({tab,generation,contents});
  }
  if(checked.some(({tab,generation})=>tab.generation!==generation)) {
    notify('A tab navigated while closing. Try closing the window again.');
    return;
  }
  closePhase='closing-tabs';
  clearContext();aiController?.abort();
  await Promise.all(checked.map(({contents})=>new Promise(resolve=>{
    if(contents.isDestroyed()){resolve();return;}
    contents.once('destroyed',resolve);
    contents.close();
  })));
  let writes;
  do {writes=saveChain;await writes;} while(writes!==saveChain);
  closePhase='ready';
  if(!window.isDestroyed())window.close();
}

const EXTRACT_PAGE=`(() => {
  const root=document.querySelector('article')||document.querySelector('main')||document.body;
  if(!root)return '';
  const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
  const blocked='script,style,noscript,template,textarea,input,select,button,form,[contenteditable]:not([contenteditable="false"]),[hidden],[aria-hidden="true"]';
  const parts=[];let length=0,checked=0,node;
  while((node=walker.nextNode())&&checked++<20000&&length<12000){
    const parent=node.parentElement;if(!parent||parent.closest(blocked)||!parent.getClientRects().length)continue;
    const style=getComputedStyle(parent);if(style.visibility==='hidden'||style.display==='none'||style.opacity==='0')continue;
    const value=node.textContent.replace(/\\s+/g,' ').trim();if(!value)continue;
    parts.push(value.slice(0,12000-length));length+=value.length+1;
  }
  return parts.join(' ').slice(0,12000);
})()`;
// Reuse only same-origin icon bytes already in Chromium's HTTP cache. Decode
// and resize in the sandboxed page renderer; the bookmarks bar stays offline.
async function rememberBookmarkIcon(tab, bookmark) {
  const contents = tab.view?.webContents;
  if (!contents || contents.isDestroyed() || contents.getURL() !== bookmark.url) return;
  const generation = tab.generation;
  try {
    const code = `(async () => {
      const link = document.querySelector('link[rel~="icon" i]');
      const url = new URL(link?.href || '/favicon.ico', location.href);
      if (url.origin !== location.origin || !['http:', 'https:'].includes(url.protocol)) return;
      const response = await fetch(url, {mode:'same-origin', cache:'only-if-cached', credentials:'omit', redirect:'error', signal:AbortSignal.timeout(2000)});
      if (!response.ok || !response.body) return;
      const reader = response.body.getReader();
      const chunks = [];
      let bytes = 0;
      for (;;) {
        const {done, value} = await reader.read();
        if (done) break;
        bytes += value.byteLength;
        if (bytes > 128 * 1024) { await reader.cancel(); return; }
        chunks.push(value);
      }
      const image = await createImageBitmap(new Blob(chunks), {resizeWidth:16, resizeHeight:16});
      const canvas = document.createElement('canvas');
      canvas.width = canvas.height = 16;
      canvas.getContext('2d').drawImage(image, 0, 0);
      image.close();
      return canvas.toDataURL('image/png');
    })()`;
    const icon = await contents.executeJavaScriptInIsolatedWorld(1001, [{code}]);
    if (tab.generation === generation && stored.bookmarks.includes(bookmark) && validBookmarkIcon(icon)) {
      bookmark.icon = icon; persist(); emitState();
    }
  } catch { /* The local site initial also works when no cached icon is available. */ }
}

async function capturePage() {
  const tab=activeTab();
  if(!tab?.view||tab.loading||tab.error||!safeWebUrl(tab.url))throw new Error('Open a webpage and wait for it to finish loading first.');
  const contents=tab.view.webContents;
  const request=++captureRequest;
  const generation=tab.generation;const url=safeWebUrl(contents.getURL());const id=tab.id;
  if(!url)throw new Error('Open an HTTP or HTTPS webpage first.');
  const text=await contents.executeJavaScriptInIsolatedWorld(1001,[{code:EXTRACT_PAGE}]);
  if(captureRequest!==request||!tabs.includes(tab)||contents.isDestroyed()||tab.view?.webContents!==contents||tab.generation!==generation||safeWebUrl(contents.getURL())!==url||activeTabId!==id)throw new Error('The page changed while it was being read. Select Use current page again.');
  if(typeof text!=='string'||!text.trim())throw new Error('No readable text was found. This preview reads the page text, not PDFs, images or embedded frames.');
  pageContext={tabId:id,title:tab.title.slice(0,300),url,text:text.slice(0,12000),capturedAt:Date.now()};
  const {text:body,...metadata}=pageContext;ai.context={...metadata,characters:body.length};
  ai.error=null;emitState(true);
}
async function checkOllama() {
  if(ai.checking)return;
  ai.checking=true;ai.error=null;emitState();
  try {
    const models=await listModels();
    if(closePhase==='closing-tabs'||closePhase==='ready')return;
    ai.models=models;ai.connected=true;
    if(!ai.models.includes(stored.settings.model)&&ai.models.length){stored.settings.model=ai.models.includes('qwen3:8b')?'qwen3:8b':ai.models[0];persist();}
    ai.model=stored.settings.model;
  } catch {ai.connected=false;ai.models=[];ai.error='Start Ollama on this computer, then choose Refresh models. Web search still works normally.';}
  finally{ai.checking=false;emitState(true);}
}
async function ask(message) {
  if(ai.busy)throw new Error('Stop the current answer before starting another.');
  if(typeof message!=='string'||!message.trim()||message.length>4000)throw new Error('Enter a question up to 4,000 characters.');
  if(!ai.connected||!ai.models.includes(stored.settings.model))throw new Error('Start Ollama and select an installed local model in Settings.');
  const userMessage={id:randomUUID(),role:'user',text:message.trim()};
  ai.messages=[...ai.messages,userMessage].slice(-32);
  const conversation=[];let size=0;
  for(const item of [...ai.messages].reverse()) {
    const content=item.text.slice(0,4000);if(!content||size+content.length>16000||conversation.length===16)break;
    conversation.unshift({role:item.role,content});size+=content.length;
  }
  const context=pageContext?{title:pageContext.title,url:pageContext.url,text:pageContext.text}:null;
  const source=context?{title:context.title,url:context.url}:null;
  const answer={id:randomUUID(),role:'assistant',text:'',source};ai.messages.push(answer);
  const controller=new AbortController();aiController=controller;ai.busy=true;ai.error=null;
  emitState(true);
  try {
    answer.text=await chat({model:stored.settings.model,messages:conversation,context,signal:controller.signal,onToken:token=>{answer.text+=token;emitState();}});
  } catch(error) {
    ai.error=controller.signal.aborted?'Answer stopped.':error instanceof Error?error.message:'Ollama could not complete this answer.';
    if(!answer.text)ai.messages=ai.messages.filter(item=>item.id!==answer.id);
  } finally{if(aiController===controller)aiController=null;ai.busy=false;emitState(true);}
}
function validSender(event) {
  try {return liveWindow()&&event.sender===win.webContents&&event.senderFrame===win.webContents.mainFrame&&event.senderFrame.url===UI_URL;}catch{return false;}
}
function payloadObject(payload){return payload&&typeof payload==='object'&&!Array.isArray(payload)?payload:{};}
async function command(action,rawPayload) {
  if(closePhase!=='open')throw new Error('Finish closing the browser before using this control.');
  const payload=payloadObject(rawPayload);const tab=activeTab();
  switch(action) {
    case 'newTab': makeTab(typeof payload.url==='string'&&payload.url?navigationTarget(payload.url,stored.settings.searchEngine):'');break;
    case 'closeTab': await closeTab(payload.id);break;
    case 'activateTab': activateTab(payload.id,payload.keepTabFocus===true);break;
    case 'navigate': {
      const url=navigationTarget(payload.value,stored.settings.searchEngine);
      focusPending=tab.id;
      loadTab(tab,url);break;
    }
    case 'bookmarksMenu': {
      if(!Number.isInteger(payload.from) || payload.from < 0) throw new Error('Invalid bookmark position.');
      const items = stored.bookmarks.slice(payload.from).map(item => ({
        label:item.title.replaceAll('&','&&'), click:()=>loadTab(activeTab(),item.url),
      }));
      if(items.length) Menu.buildFromTemplate(items).popup({window:win});
      break;
    }
    case 'browserMenu': showBrowserMenu();break;
    case 'findText': {
      if(typeof payload.text!=='string' || payload.text.length>512)throw new Error('Enter up to 512 characters.');
      const contents=tab?.view?.webContents;
      if(contents && !contents.isDestroyed()) {
        if(payload.text) contents.findInPage(payload.text, {forward:true,findNext:tab.findText!==payload.text});
        else contents.stopFindInPage('clearSelection');
        tab.findText=payload.text;
      }
      break;
    }
    case 'openBookmark': {const url=safeWebUrl(payload.url);if(!url)throw new Error('Invalid web address.');loadTab(tab,url);break;}
    case 'openSource': {
      const source=ai.messages.find(item=>item.id===payload.id)?.source;
      const url=safeWebUrl(source?.url);
      if(!url)throw new Error('This answer has no available source page.');
      makeTab(url);break;
    }
    case 'back': if(tab?.view?.webContents.navigationHistory.canGoBack())tab.view.webContents.navigationHistory.goBack();break;
    case 'forward': if(tab?.view?.webContents.navigationHistory.canGoForward())tab.view.webContents.navigationHistory.goForward();break;
    case 'reload': if(tab?.view){tab.error=null;tab.loading=true;invalidateContext(tab);tab.view.webContents.reload();layout();}else if(tab?.url)loadTab(tab,tab.url);break;
    case 'stop': tab?.view?.webContents.stop();break;
    case 'toggleBookmark': {
      if(!safeWebUrl(tab?.url))throw new Error('Open a webpage to save it.');
      if(stored.bookmarks.some(item=>item.url===tab.url))stored.bookmarks=stored.bookmarks.filter(item=>item.url!==tab.url);
      else {
        const bookmark = {url:tab.url,title:tab.title};
        stored.bookmarks=[bookmark,...stored.bookmarks].slice(0,500);
        void rememberBookmarkIcon(tab,bookmark);
      }
      persist();break;
    }
    case 'setPanelOpen': panelOpen=payload.open===true;break;
    case 'setTheme': {
      if(!THEMES.includes(payload.theme))throw new Error('Unknown theme.');
      stored.settings.theme=payload.theme;
      if(process.platform==='win32')win.setTitleBarOverlay(titleBarColors());
      persist();break;
    }
    case 'setAccent':
      if(payload.color !== null && !validAccent(payload.color))throw new Error('Choose a valid browser colour.');
      stored.settings.accent=payload.color?.toLowerCase() ?? null;
      persist();break;
    case 'openAssistantTerminal':
      await openAssistantTerminal(payload.provider);
      break;
    case 'setSearchEngine': if(!['google','duckduckgo'].includes(payload.engine))throw new Error('Unknown search engine.');stored.settings.searchEngine=payload.engine;persist();break;
    case 'setWallpaper': if(!WALLPAPERS.includes(payload.wallpaper))throw new Error('Unknown background.');stored.settings.wallpaper=payload.wallpaper;persist();break;
    case 'setWallpaperMotion': if(typeof payload.animate!=='boolean')throw new Error('Invalid animation setting.');stored.settings.animateWallpaper=payload.animate;persist();break;
    case 'setModel': if(ai.busy)throw new Error('Stop the current answer before changing models.');if(!ai.models.includes(payload.model))throw new Error('Choose an installed local model.');stored.settings.model=payload.model;ai.model=payload.model;persist();break;
    case 'clearHistory': stored.history=[];persist();break;
    case 'capturePage': await capturePage();break;
    case 'clearPage': clearContext();break;
    case 'ask': await ask(payload.message);break;
    case 'cancelAi': aiController?.abort();break;
    case 'clearChat': if(ai.busy)throw new Error('Stop the answer before clearing this conversation.');ai.messages=[];ai.error=null;clearContext();break;
    case 'checkOllama': await checkOllama();break;
    case 'downloadCancel': downloads.get(payload.id)?.item?.cancel();break;
    case 'dismissNotice': notice=null;break;
    default: throw new Error('Unknown browser command.');
  }
  emitState(true);return {ok:true};
}
function configureSession() {
  browserSession=session.fromPartition('persist:kernova-browsing');
  browserSession.setPermissionCheckHandler(()=>false);
  browserSession.setPermissionRequestHandler((_contents,permission,callback)=>{
    callback(false);notify(`${permission} access is not enabled in this browser preview.`);
  });
  browserSession.setDisplayMediaRequestHandler((_request,callback)=>callback({}));
  browserSession.on('will-download',(_event,item)=>{
    const id=randomUUID();const name=path.basename(item.getFilename()).replace(/[<>:"/\\|?*\x00-\x1f]/g,'_').slice(0,180)||'download';
    item.setSaveDialogOptions({title:'Save download',defaultPath:path.join(app.getPath('downloads'),name)});
    const entry={id,name,state:'progressing',received:0,total:item.getTotalBytes(),item};downloads.set(id,entry);
    if(downloads.size>30){const done=[...downloads].find(([,value])=>value.state!=='progressing');if(done)downloads.delete(done[0]);}
    item.on('updated',(_event,state)=>{entry.state=state;entry.received=item.getReceivedBytes();entry.total=item.getTotalBytes();emitState();});
    item.once('done',(_event,state)=>{entry.state=state;entry.received=item.getReceivedBytes();entry.item=null;notify(state==='completed'?`Downloaded ${name}`:`Download ${state}: ${name}`);});
    emitState();
  });
}
function profileWindow(page, incognito=false) {
  const directory=path.join(app.getPath('appData'),'kernova-browser-profile');
  return openProfileWindow(page,directory,incognito,activeTab()?.url).catch(error=>notify(error.message));
}
function showBrowserMenu() {
  const tab=activeTab();
  const contents=tab?.view?.webContents;
  const ready=Boolean(contents && !contents.isDestroyed());
  const panel=name=>win.webContents.send('kernova:shortcut',name);
  const profile=(label,key)=>({label,click:()=>profileWindow(key)});
  const zoom=step=>{ if(ready) contents.setZoomLevel(Math.min(5,Math.max(-4,contents.getZoomLevel()+step))); };
  Menu.buildFromTemplate([
    {label:'New tab',click:()=>makeTab()},
    {label:'New Linux profile window',click:()=>profileWindow('new')},
    {label:'New incognito window',click:()=>profileWindow('new',true)},
    {type:'separator'},
    {label:'Local Chromium profile',submenu:[
      {label:'Continue current page in this profile',enabled:ready,click:()=>profileWindow('current')},
      profile('Sign in to Gmail','gmail'),profile('Passwords','passwords'),profile('Autofill','autofill'),
      profile('Profile bookmarks','bookmarks'),profile('Extensions','extensions'),profile('Profile settings','settings')]},
    {label:'History',click:()=>panel('history')},
    {label:'Downloads',click:()=>panel('downloads')},
    {label:'Bookmarks and lists',click:()=>panel('saved')},
    {label:'Delete browsing data…',click:async()=>{
      const {response}=await dialog.showMessageBox(win,{type:'question',buttons:['Cancel','Delete browsing data'],defaultId:0,cancelId:0,
        message:'Delete browsing history, cookies and cached files in this KERNOVA window profile?', detail:'Saved bookmarks are kept. Websites may sign you out.'});
      if(response!==1)return;
      try { await browserSession.clearData(); stored.history=[];persist();clearContext();notify('Browsing data deleted.'); }
      catch {notify('Some browsing data could not be deleted.');}
    }},
    {type:'separator'},
    {label:'Zoom',submenu:[
      {label:'Zoom in',enabled:ready,click:()=>zoom(1)}, {label:'Zoom out',enabled:ready,click:()=>zoom(-1)},
      {label:'Actual size (100%)',enabled:ready,click:()=>contents.setZoomLevel(0)},{role:'togglefullscreen'}]},
    {label:'Print…',enabled:ready,click:()=>contents.print({},(ok,reason)=>{if(!ok && reason!=='Print job canceled')notify('Printing did not complete.');})},
    {label:'Find on page…',enabled:ready,click:()=>panel('find')},
    {label:'Ask KERNOVA',click:()=>panel('ask')},
    {label:'Google tools',submenu:[
      {label:'Open Gemini',click:()=>makeTab('https://gemini.google.com/')},
      {label:'Open Google Lens',click:()=>makeTab('https://lens.google/')},
      {label:'Translate current page with Google…',enabled:ready,click:()=>{
        const target=safeWebUrl(tab.url);
        if (target) makeTab('https://translate.google.com/translate?sl=auto&tl=en&u='+encodeURIComponent(target));
      }} ]},
    {label:'Save and share',enabled:ready,submenu:[
      {label:'Copy page address',click:()=>require('electron').clipboard.writeText(tab.url)},
      {label:'Save page…',click:async()=>{
        const {filePath}=await dialog.showSaveDialog(win,{defaultPath:'webpage.html',filters:[{name:'Web page',extensions:['html']}]});
        if(filePath && !contents.isDestroyed())contents.savePage(filePath,'HTMLComplete').catch(()=>notify('The page could not be saved.'));
      }}]},
    {type:'separator'},
    {label:'Help',click:()=>makeTab('https://github.com/upnexlpd-blip/kernova-os/tree/main/apps/browser')},
    {label:'Settings',click:()=>panel('settings')},{role:'quit'}
  ]).popup({window:win});
}
function createMenu() {
  const execute=(action,payload)=>{Promise.resolve(command(action,payload)).catch(error=>notify(error.message));};
  const focusAddress=()=>{if(liveWindow()){focusPending=null;win.webContents.focus();win.webContents.send('kernova:shortcut','focus-address');}};
  const nextTab=step=>{if(tabs.length)activateTab(tabs[(tabs.findIndex(tab=>tab.id===activeTabId)+step+tabs.length)%tabs.length].id);};
  Menu.setApplicationMenu(Menu.buildFromTemplate([
    ...(process.platform==='darwin'?[{role:'appMenu'}]:[]),
    {label:'Browser',submenu:[{label:'New tab',accelerator:'CommandOrControl+T',click:()=>execute('newTab')},{label:'Close tab',accelerator:'CommandOrControl+W',click:()=>execute('closeTab',{id:activeTabId})},{label:'Address bar',accelerator:'CommandOrControl+L',click:focusAddress},{label:'Next tab',accelerator:'Control+Tab',click:()=>nextTab(1)},{label:'Previous tab',accelerator:'Control+Shift+Tab',click:()=>nextTab(-1)},{type:'separator'},{role:'quit'}]},
    {label:'Window',submenu:[
      {label:'New Linux profile window',accelerator:'CommandOrControl+N',click:()=>profileWindow('new')},
      {label:'New incognito window',accelerator:'CommandOrControl+Shift+N',click:()=>profileWindow('new',true)},
      {label:'Find on page',accelerator:'CommandOrControl+F',click:()=>win.webContents.send('kernova:shortcut','find')},
      {label:'Print',accelerator:'CommandOrControl+P',click:()=>activeTab()?.view?.webContents.print()}]},
    {role:'editMenu'},
    {label:'View',submenu:[{label:'Reload',accelerator:'CommandOrControl+R',click:()=>execute('reload')},{label:'Back',accelerator:'Alt+Left',click:()=>execute('back')},{label:'Forward',accelerator:'Alt+Right',click:()=>execute('forward')},{label:'AI panel',accelerator:'CommandOrControl+Shift+A',click:()=>execute('setPanelOpen',{open:!panelOpen})},{label:'Save page',accelerator:'CommandOrControl+D',click:()=>execute('toggleBookmark')},{type:'separator'},{role:'togglefullscreen'}]},
  ]));
}
async function registerUiProtocol() {
  protocol.handle('kernova',async request=>{
    const url=new URL(request.url);
    const pathname=decodeURIComponent(url.pathname);
    if(url.hostname!=='app'||request.method!=='GET'||url.search||!/\.(?:html|css|js|svg|png|jpg)$/.test(pathname))return new Response('Not found',{status:404});
    const file=path.resolve(UI_ROOT,'.'+pathname);
    if(!file.startsWith(UI_ROOT+path.sep))return new Response('Not found',{status:404});
    try {
      const content=await fs.readFile(file);
      const type={'.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8','.js':'text/javascript; charset=utf-8','.svg':'image/svg+xml','.png':'image/png','.jpg':'image/jpeg'}[path.extname(file)];
      return new Response(content,{headers:{'Content-Type':type,'X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'none'; frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'"}});
    }catch{return new Response('Not found',{status:404});}
  });
}
async function createWindow() {
  closePhase='open';
  focusPending=null;
  const titleBar=titleBarColors();
  win=new BrowserWindow({width:1360,height:900,minWidth:980,minHeight:680,title:'KERNOVA Browser',backgroundColor:titleBar.color,autoHideMenuBar:true,show:false,
    ...(process.platform==='win32'?{titleBarStyle:'hidden',titleBarOverlay:titleBar}:{}),
    webPreferences:{...REMOTE_PREFERENCES,preload:path.join(__dirname,'preload.cjs')}});
  win.webContents.setWindowOpenHandler(()=>({action:'deny'}));
  win.webContents.on('will-navigate',event=>event.preventDefault());
  win.webContents.on('will-attach-webview',event=>event.preventDefault());
  win.on('resize',layout);
  win.once('ready-to-show',()=>{win.show();emitState(true);});
  win.on('close',event=>{
    if(closePhase==='ready')return;
    event.preventDefault();
    if(closePhase!=='open')return;
    closePhase='checking';
    void closeWindow(win).catch(()=>notify('The browser could not confirm that every tab is ready to close. Try again.')).finally(()=>{
      if(closePhase==='checking')closePhase='open';
    });
  });
  win.on('closed',()=>{win=null;tabs.length=0;activeTabId='';clearTimeout(emitTimer);emitTimer=null;});
  await win.loadURL(UI_URL);makeTab();createMenu();void checkOllama();
}

if(!app.requestSingleInstanceLock())app.quit();
else {
  app.on('second-instance',()=>{if(liveWindow()){if(win.isMinimized())win.restore();win.focus();}});
  app.whenReady().then(async()=>{
    storePath=path.join(app.getPath('userData'),'browser-state.json');
    try{stored=sanitizeStore(JSON.parse(await fs.readFile(storePath,'utf8')));}catch{}
    ai.model=stored.settings.model;
    nativeTheme.on('updated', () => {
      if(process.platform==='win32' && stored.settings.theme==='device' && liveWindow())win.setTitleBarOverlay(titleBarColors());
    });
    session.defaultSession.setPermissionCheckHandler(()=>false);
    session.defaultSession.setPermissionRequestHandler((_contents,_permission,callback)=>callback(false));
    await registerUiProtocol();configureSession();
    ipcMain.handle('kernova:state',event=>{if(!validSender(event))throw new Error('Unauthorized request.');return browserState();});
    ipcMain.handle('kernova:command',async(event,action,payload)=>{
      if(!validSender(event))return {ok:false,error:'Unauthorized request.'};
      try{return await command(action,payload);}catch(error){return {ok:false,error:error instanceof Error?error.message:'This action could not be completed.'};}
    });
    ipcMain.on('kernova:viewport',(event,bounds)=>{
      if(!validSender(event)||!bounds||!['x','y','width','height'].every(key=>Number.isFinite(bounds[key])&&bounds[key]>=0&&bounds[key]<50000))return;
      viewport={x:bounds.x,y:bounds.y,width:bounds.width,height:bounds.height};layout();
    });
    await createWindow();
  }).catch(()=>{console.error('KERNOVA Browser could not start. Verify that Electron is installed and a desktop session is available.');app.quit();});
  app.on('activate',()=>{if(!liveWindow())void createWindow();});
  app.on('window-all-closed',()=>{if(process.platform!=='darwin')app.quit();});
}
