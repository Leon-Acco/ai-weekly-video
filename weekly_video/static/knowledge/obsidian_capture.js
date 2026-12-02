/* Obsidian 原生窗口录制工具：只执行声明的公开文件和界面动作，不编辑笔记。 */
async function captureKnowledgeWindow(request) {
  const remote = require("@electron/remote");
  const fs = require("fs");
  const path = require("path");
  const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
  const allowed = new Set(request.allowed_files);
  const originalLeaf = app.workspace.activeLeaf;
  const existing = new Set(remote.BrowserWindow.getAllWindows().map(item => item.id));
  let captureWindow;
  let leaf;
  const events = [];
  const frames = [];
  const started = Date.now();
  try {
    if (!allowed.has(request.initial_file)) throw new Error("初始文件不在公开白名单内");
    leaf = app.workspace.getLeaf("window");
    await leaf.openFile(app.vault.getAbstractFileByPath(request.initial_file), {state:{mode:"preview"}});
    captureWindow = remote.BrowserWindow.getAllWindows().find(item => !existing.has(item.id));
    if (!captureWindow) throw new Error("未创建独立拍摄窗口");
    captureWindow.setBounds({x:120,y:60,width:1600,height:900});
    captureWindow.webContents.setBackgroundThrottling(false);
    const contents = captureWindow.webContents;
    const run = code => contents.executeJavaScript(code, true);
    const css = '.metadata-container,.status-bar{display:none!important}.markdown-preview-view{font-size:25px!important;line-height:1.65!important;--file-line-width:1100px!important}.markdown-preview-sizer{max-width:1100px!important}.markdown-preview-view li:has(a[data-href*="Protocol-32960"]){display:none!important}';
    await run(`(()=>{document.body.classList.remove('theme-dark');document.body.classList.add('theme-light');const style=document.createElement('style');style.textContent=${JSON.stringify(css)};document.head.appendChild(style);return true})()`);
    fs.mkdirSync(request.output_dir, {recursive:true});

    // 文件名和内容检查始终只针对专门的公开窗口。
    async function verifyPublicWindow() {
      if (captureWindow.isDestroyed()) throw new Error("拍摄窗口已关闭");
      const current = leaf.view.file?.path;
      if (!allowed.has(current)) throw new Error("窗口离开公开文件白名单，停止录制");
      const visible = await run("document.body.innerText");
      for (const text of request.forbidden_text || []) {
        if (visible.includes(text)) throw new Error("发现未排除的私密标题，停止录制");
      }
      return current;
    }

    // 所有动作由请求给定，工具不生成故事、不选择公开范围。
    async function act(action) {
      if (action.type === "open") {
        if (!allowed.has(action.file)) throw new Error("目标文件不在公开白名单内");
        const file = app.vault.getAbstractFileByPath(action.file);
        await leaf.openFile(file,{state:{mode:"preview"}});
      } else if (action.type === "heading") {
        leaf.view.setEphemeralState({subpath:"#"+action.text});
      } else if (action.type === "scroll") {
        await run(`(()=>{const el=document.querySelector('.markdown-preview-view');if(!el)return false;el.scrollTo({top:(el.scrollHeight-el.clientHeight)*${Number(action.ratio)},behavior:${JSON.stringify(action.smooth === false ? "instant" : "smooth")}});return true})()`);
      } else if (action.type === "find") {
        contents.findInPage(action.text, {findNext:false});
      } else if (action.type === "clear-find") {
        contents.stopFindInPage("clearSelection");
      } else if (action.type === "click-link") {
        const destination = app.metadataCache.getFirstLinkpathDest(action.link,leaf.view.file.path);
        if (!destination || !allowed.has(destination.path)) throw new Error("链接不在公开白名单内");
        app.workspace.setActiveLeaf(leaf,{focus:false});
        await run(`(()=>{const link=[...document.querySelectorAll('a.internal-link')].find(el=>el.getAttribute('data-href')===${JSON.stringify(action.link)});if(!link)throw new Error('公开链接不在当前已渲染范围');link.click();return true})()`);
      } else if (action.type === "select") {
        await run(`(()=>{const root=document.querySelector('.markdown-preview-view');if(!root)return false;const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);let node;while(node=walker.nextNode()){const index=node.textContent.indexOf(${JSON.stringify(action.text)});if(index>=0){const range=document.createRange();range.setStart(node,index);range.setEnd(node,index+${JSON.stringify(action.text)}.length);const selection=window.getSelection();selection.removeAllRanges();selection.addRange(range);node.parentElement.scrollIntoView({block:'center',behavior:'smooth'});return true}}return false})()`);
      } else {
        throw new Error("未知界面动作："+action.type);
      }
      events.push({time:action.at || 0,type:action.type,file:leaf.view.file?.path});
    }

    for (const action of request.prepare || []) await act(action);
    await wait(500);
    await verifyPublicWindow();
    const clock = performance.now();
    let actionIndex = 0;
    let index = 0;
    const actions = request.actions || [];
    while ((performance.now()-clock)/1000 < request.duration) {
      const tick = performance.now();
      const elapsed = (tick-clock)/1000;
      while (actionIndex < actions.length && actions[actionIndex].at <= elapsed) {
        await act(actions[actionIndex++]);
      }
      await verifyPublicWindow();
      const image = await contents.capturePage();
      const filename = `frame-${String(index++).padStart(6,'0')}.jpg`;
      fs.writeFileSync(path.join(request.output_dir,filename),image.toJPEG(92));
      frames.push({file:filename,time:(performance.now()-clock)/1000});
      const pause = 1000/request.fps-(performance.now()-tick);
      if (pause>0) await wait(pause);
    }
    const metadata = {kind:"real-obsidian-window-capture",windowSize:captureWindow.getBounds(),
      duration:(performance.now()-clock)/1000,frames,events,allowedFiles:[...allowed],
      method:"webContents.capturePage原生渲染画面连续采样，无桌面/麦克风采集"};
    fs.writeFileSync(path.join(request.output_dir,"capture.json"),JSON.stringify(metadata,null,2));
    return JSON.stringify({ok:true,frames:frames.length,seconds:metadata.duration,
      output:request.output_dir,elapsedMs:Date.now()-started,events});
  } catch(error) {
    return JSON.stringify({ok:false,error:String(error),output:request.output_dir,events});
  } finally {
    if (captureWindow && !captureWindow.isDestroyed()) captureWindow.close();
    if (originalLeaf?.containerEl?.isConnected) app.workspace.setActiveLeaf(originalLeaf,{focus:false});
  }
}
