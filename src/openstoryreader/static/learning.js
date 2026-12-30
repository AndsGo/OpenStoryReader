const learning = (() => {
  const make = name => ({name, speed:1, practice:[], scenes:[], missed:{}, vocabulary:{}, books:{}, days:[], listened:0});
  let key, data, child, record, loop, timer, lastPosition, lastTick, view='all';

  const uid = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), n=>n.toString(16).padStart(2,'0')).join('');
  const client = uid();
  let scope, revision, seq=0, elapsed=0, saving=false, loading=false, conflict=false;
  const queue = [];
  function warn(text) {
    $('storageWarning').textContent = text;
    $('storageWarning').hidden = !text;
  }
  function stored(k, value) {
    try {
      if (value===undefined) return localStorage.getItem(k);
      localStorage.setItem(k,value);
    } catch { warn(tr('浏览器存储不可用，仍可同步，但不能记住当前读者。')); }
  }
  async function api(payload) {
    const body = JSON.stringify({scope,role:data?.role,epoch:data?.epoch,...payload});
    const response = await fetch('/learning',{method:'POST',headers:{...permissions.headers(),'X-Reader':'learning',
      'Content-Type':'application/json'},body,keepalive:body.length<16000});
    if (response.status===403 && state.readOnly) permissions.block();
    if (!response.ok) throw Object.assign(Error(tr('同步失败')),{status:response.status});
    return response.json();
  }
  async function flush() {
    if (saving || conflict) return;
    saving=true;
    try {
      while (queue.length) {
        const task=queue[0];
        const result=await api(task.payload);
        queue.shift();
        if (task.entry && result.last) {
          if (!result.stale) task.entry.base=task.entry.last=result.last;
          for (const next of queue) {
            if (!result.stale && next.entry===task.entry) next.payload.base=result.last;
          }
          if (result.stale) {
            warn(tr('另一台设备已更新这本书。保留其进度，重新打开绘本可接续。'));
          }
        }
        if (result.imported || result.duplicate) {
          if (task.payload.local) {
            stored(key+'.migrated','yes');
            $('migrate').hidden=true;
          }
          const imported=result.imported?.[task.payload.current] || result.imported?.[0];
          warn(result.duplicate?tr('相同记录已导入，未重复添加。'):tr('迁移成功，原始记录已保留。'));
          await pull(true,imported);
        }
      }
      $('syncState').textContent=tr('已同步');
      document.querySelector('header .language').disabled=false;
      if ($('storageWarning').textContent.startsWith(tr('暂时无法同步'))) warn('');
    } catch(e) {
      conflict = [400,403,409,413].includes(e.status);
      $('syncState').textContent=tr('未同步');
      warn(conflict ? tr('书库或档案有冲突，或提交数据无效。请刷新查看服务器记录。') : tr('暂时无法同步，将自动重试。请保持页面打开。'));
    } finally { saving=false; }
  }
  function send(payload,entry) {
    const task = {payload:{...payload,client,seq:++seq},entry};
    queue.push(task);
    document.querySelector('header .language').disabled=true;
    $('syncState').textContent=tr('同步中…');
    return flush();
  }
  function persist(changes={}) {
    if (!record || conflict) return;
    const payload={action:'read',id:child.id,book:book.id,entry:{...record,seen:[...record.seen]},
      day:localDay(new Date()),days:[new Date().toDateString()],elapsed,base:record.base, ...changes};
    elapsed=0;
    send(payload,record);
  }
  let legacy;
  async function pull(force=false,preferred) {
    if (book || conflict || queue.length || loading || document.querySelector('dialog[open]')) return;
    loading=true;
    const before=seq;
    try {
      const next=await api({action:'load',revision:force?undefined:revision});
      if (before!==seq || book || document.querySelector('dialog[open]')) return;
      if (next.children) {
        revision=next.revision;
        const active=preferred || child?.id || stored(key+'.reader');
        data=next;
        const index=data.children.findIndex(c=>c.id===active);
        if (child && index<0) warn(tr('其他设备或其他标签页已删除当前档案，已切换读者。'));
        select(Math.max(0,index),true);
      }
      $('syncState').textContent=tr('已同步');
    } catch {
      $('syncState').textContent=tr('未同步');
      warn(tr('无法获取家庭学习记录，请检查服务和数据库写入权限并刷新。'));
      if (!child) throw Error(tr('无法读取学习记录'));
    } finally {loading=false;}
  }
  function select(index,remote=false) {
    if (!remote) opening++;
    data.current=index;
    child=data.children[index];
    stored(key+'.reader',child.id);
    $('profile').replaceChildren(...data.children.map((c,i)=>new Option(readerLabel(c.name),i)));
    $('profile').selectedIndex=index;
    if (!remote) { $('search').value=''; view='all'; }
    shelf();
  }
  async function init(id) {
    scope=id;
    key='osr.learning.v1.'+scope;
    legacy=stored(key);
    $('downloadLegacy').hidden=!legacy;
    $('exportOld').hidden=!state.readOnly || !legacy;
    $('migrate').hidden=!state.parent || !legacy || stored(key+'.migrated')==='yes';
    await pull(true);
    setInterval(()=>{ if (queue.length) flush(); else if (!document.hidden) pull(); },4000);
  }
  $('syncNow').onclick=()=>queue.length ? flush() : pull(true);
  window.addEventListener('focus',()=>{ if(scope && child) pull(); });
  $('exportOld').onclick=$('downloadLegacy').onclick=()=>{
    const link=document.createElement('a');
    link.download='openstoryreader-v05.json';
    link.href=URL.createObjectURL(new Blob([legacy],{type:'application/json'}));
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),1000);
  };
  $('importLegacy').onclick=()=>$('legacyFile').click();
  $('legacyFile').onchange=async e=>{
    const file=e.target.files[0];
    if (!file) return;
    e.target.value='';
    $('profileDialog').close();
    if (file.size>12*1024*1024) return warn(tr('旧版记录文件超过 12 MiB。'));
    migrate(await file.text(),false);
  };
  $('migrate').onclick=()=>migrate(legacy,true);
  async function migrate(raw,local) {
    let source;
    try {
      source=JSON.parse(raw);
      const summary=source.children.map(c=>c.name+' · '+countBooks(Object.keys(c.books).length)).join('\n');
      if (!confirm(tr('将以下本机档案复制到家庭数据库，所有家庭成员可见。重名会新增独立档案，不覆盖。\n')+summary)) return;
    } catch {warn(tr('旧记录格式异常，原数据已保留。'));return;}
    if (queue.length || loading) return warn(tr('请等待当前记录同步后再导入。'));
    await send({action:'migrate',children:source.children,current:source.current,local});
  };
  $('profile').onchange = () => { select($('profile').selectedIndex); pull(); };
  $('profiles').onclick = () => {
    $('profileError').textContent = '';
    $('nickname').value = child.name;
    $('removeProfile').disabled = data.children.length===1;
    $('profileDialog').showModal();
    $('nickname').select();
  };
  $('closeProfile').onclick = () => $('profileDialog').close();
  $('profileForm').onsubmit = e => {
    e.preventDefault();
    const name = $('nickname').value.trim();
    if (!name || data.children.some(c=>c.name===name)) {
      $('profileError').textContent = tr('请输入尚未使用的昵称。');
      return;
    }
    if (e.submitter===$('addProfile')) {
      const added={...make(name),id:uid()};
      data.children.push(added);
      send({action:"add",id:added.id,name});
      select(data.children.length-1);
    } else { child.name = name; send({action:"rename",id:child.id,name}); select(data.current); }
    $('profileDialog').close();
  };
  $('removeProfile').onclick = () => {
    if (data.children.length<2 || !confirm(tr('删除「')+readerLabel(child.name)+tr('」的全部记录和收藏？此操作不可撤销。'))) return;
    send({action:"remove",id:child.id});
    data.children.splice(data.current,1);
    select(0);
    $('profileDialog').close();
  };

  const tabs = document.querySelectorAll('#views button');
  for (const tab of tabs) tab.onclick = () => {
    view = tab.dataset.view;
    $('search').value = '';
    shelf();
  };
  function filter(items,query) {
    for (const tab of tabs) tab.setAttribute('aria-pressed',tab.dataset.view===view);
    $('level').hidden = document.querySelector('label[for=level]').hidden = view!=='all';
    const unreadOnly = $('unreadOnly')?.checked;
    const base = items.filter(item => {
      if (!(item.id+' '+item.title).toLowerCase().includes(query)) return false;
      const entry = child.books[item.id];
      if (view==='recent') return !!entry;
      if (view==='favorites') return !!entry?.favorite;
      return !!query || !$('level').value || shelfKey(item)===$('level').value;
    });
    const done = base.filter(item => {
      const e = child.books[item.id];
      return e && e.seen.length >= e.total;
    }).length;
    if ($('levelProgress')) {
      $('levelProgress').textContent = base.length ? tr('已读 ') + done + ' / ' + base.length : '';
    }
    const result = unreadOnly ? base.filter(item => {
      const e = child.books[item.id];
      return !e || e.seen.length < e.total;
    }) : base;
    if (view!=='all') result.sort((a,b)=>child.books[b.id].last-child.books[a.id].last);
    $('empty').hidden = !!result.length;
    $('empty').textContent = unreadOnly && base.length ? tr('这一组都读完啦！') : query ? tr('没有匹配的绘本') : view==='recent' ? tr('打开一本绘本，就能在这里继续阅读。') :
      view==='favorites' ? tr('在阅读页点「收藏」，将喜欢的书放在这里。') : tr('书架还是空的。');
    return result;
  }
  function decorate(button,item) {
    const entry = child.books[item.id];
    if (!entry) return;
    const info = document.createElement('small');
    info.textContent = (entry.favorite?'★ ':'')+tr('继续读 · ')+entry.page+' / '+entry.total;
    button.append(info);
  }
  function favorite() {
    $('favorite').textContent = record.favorite ? tr('★ 已收藏') : tr('☆ 收藏');
    $('favorite').setAttribute('aria-pressed',!!record.favorite);
  }
  $('favorite').onclick = () => { record.favorite = !record.favorite; favorite(); persist({starChanged:true}); };
  function day() {
    const today = new Date().toDateString();
    if (!child.days.includes(today)) child.days.push(today);
  }
  $('statsButton').onclick = () => {
    const books = Object.values(child.books);
    $('statsTitle').textContent = readerLabel(child.name)+tr(' · 阅读统计');
    const seconds = Math.floor(child.listened);
    const metrics = [[tr('阅读天数'),child.days.length],[tr('读过的绘本'),books.length],
      [tr('看过的单页'),books.reduce((n,b)=>n+b.seen.length,0)],
      [tr('听读时间'),Math.floor(seconds/60)+tr(' 分 ')+seconds%60+tr(' 秒')],
      [tr('收藏绘本'),books.filter(b=>b.favorite).length],
      [tr('已看完全部页面的书'),books.filter(b=>b.seen.length===b.total).length]];
    $('metrics').replaceChildren(...metrics.map(([label,value])=>{
      const tile = document.createElement('span'), count = document.createElement('strong');
      count.textContent = value;
      tile.append(label,count);
      return tile;
    }));
    const history=child.practice;
    $('practiceTotal').textContent=tr('跟读练习 · 共 ')+history.reduce((sum,r)=>sum+r[3],0)+tr(' 次');
    const titles=new Map(catalog.map(b=>[b.id,b.title]));
    $('practiceHistory').replaceChildren(...history.map(([day,id,n,count])=>{
      const row=document.createElement('li');
      row.textContent=day+' · '+cleanTitle(titles.get(id)||id)+tr(' · 第 ')+n+tr(' 页 · ')+count+tr(' 次');
      return row;
    }));
    $('statistics').showModal();
  };
  $('closeStats').onclick = () => $('statistics').close();

  function save() {
    if (!record) return;
    record.auto = $('auto').checked;
    if (book.hasAudio && audio.readyState && !audio.seeking) record.position = audio.currentTime;
    persist();
  }
  function visit() {
    const [route,start] = readingPages[page-1];
    if (!record.seen.includes(route)) record.seen.push(route);
    Object.assign(record,{route,page,total:readingPages.length,last:Date.now(),auto:$('auto').checked});
    if (book.hasAudio && record.auto && start!==null) record.position = audio.readyState ? audio.currentTime : Math.max(start,record.position || 0);
    day();
    $('repeat').disabled = start===null;
    $('repeat').textContent = start===null ? tr('本页无独立起点') : tr('单页循环');
    persist();
  }
  function resume(reset) {
    stopLoop();
    lastTick = null;
    record = child.books[book.id] ??= {seen:[]};
    if (record.base===undefined) record.base=record.last ?? null;
    const index = reset ? -1 : readingPages.findIndex(([r])=>r===record.route);
    $('auto').checked = index<0 || readingPages[index][1]!==null;
    $('speed').value = String(child.speed);
    $('rateLabel').hidden = $('repeat').hidden = !book.hasAudio;
    if (index<0) record.position = 0;
    if (book.hasAudio) {
      audio.defaultPlaybackRate = audio.playbackRate = child.speed;
      audio.currentTime = record.position || 0;
    }
    favorite();
    showPage(index<0 ? 1 : index+1);
  }
  $('restart').onclick = () => {
    stopLoop();
    audio.pause();
    if (book.hasAudio) audio.currentTime = 0;
    record.position = 0;
    $('auto').checked = true;
    showPage(1);
  };
  $('speed').onchange = () => {
    tick();
    child.speed = Number($('speed').value);
    audio.defaultPlaybackRate = audio.playbackRate = child.speed;
    persist({speed:child.speed});
  };
  function stopLoop() {
    loop = null;
    clearInterval(timer);
    $('repeat').setAttribute('aria-pressed','false');
    if (book && record && readingPages[page-1]?.[1]!=null) $('repeat').textContent = tr('单页循环');
  }
  function checkLoop() {
    if (loop && !audio.seeking && (audio.currentTime>=loop.end || audio.currentTime<loop.start-.01)) {
      tick();
      audio.currentTime = loop.start;
    }
  }
  $('repeat').onclick = async () => {
    if (loop) { stopLoop(); sync(); return; }
    const start = readingPages[page-1][1];
    if (start===null) return;
    const end = Math.min(readingPages.slice(page).find(([,t])=>t!==null)?.[1] ?? Infinity, readingPages[page-1][2] ?? Infinity);
    loop = {start,end};
    $('repeat').setAttribute('aria-pressed','true');
    $('repeat').textContent = tr('停止循环');
    audio.currentTime = start;
    timer = setInterval(checkLoop,25);
    try { await audio.play(); }
    catch { stopLoop(); $('status').textContent = tr('请检查朗读音频。'); }
  };
  audio.addEventListener('timeupdate',checkLoop);
  audio.addEventListener('ended',()=>{
    if (loop) {
      audio.currentTime = loop.start;
      audio.play().catch(stopLoop);
    }
  });
  function baseline() {
    lastPosition = audio.currentTime;
    lastTick = performance.now();
  }
  function tick() {
    if (!record || audio.seeking || lastTick==null) return;
    const interval = (performance.now()-lastTick)/1000;
    const played = (audio.currentTime-lastPosition)/audio.playbackRate;
    if (played>0 && played<interval+.3) {
      elapsed += played;
      child.listened += played;
      day();
    }
    baseline();
  }
  audio.addEventListener('playing',baseline);
  audio.addEventListener('seeking',()=>{lastTick=null;});
  audio.addEventListener('seeked',()=>{ if (!audio.paused) baseline(); save(); });
  audio.addEventListener('timeupdate',()=>{ if (!audio.paused) tick(); });
  audio.addEventListener('pause',()=>{ tick(); lastTick=null; save(); });
  setInterval(()=>{ if (record && !audio.paused) save(); },3000);
  window.addEventListener('pagehide',save);
  document.addEventListener('visibilitychange',()=>{ if (document.hidden) save(); });
  function leave() {
    stopLoop();
    tick();
    save();
    lastTick = null;
    record = null;
  }
  async function report() {
    if (queue.length || conflict) throw Error(tr('请先完成学习记录同步。'));
    const result=await api({action:'load'});
    const reader=result.children.find(c=>c.id===child.id);
    if (!reader || result.epoch!==data.epoch) throw Error(tr('档案已变更，请刷新。'));
    return {...reader,epoch:result.epoch};
  }
  function mark(word,status) {
    if (status==='remove') delete child.vocabulary[word];
    else child.vocabulary[word]=Number(status==='known');
    send({action:'word',id:child.id,word,status});
  }
  function logScene(scene,result) {
    child.scenes=child.scenes.filter(row=>JSON.stringify(row)!==JSON.stringify(scene));
    if (result!=='correct') child.scenes.push(scene);
    send({action:'dictation',id:child.id,scene,result});
  }
  function logDictation(word,result) {
    if (result==='correct') delete child.missed[word];
    else child.missed[word]=(Object.hasOwn(child.missed,word)?child.missed[word]:0)+Number(result==='missed');
    send({action:'dictation',id:child.id,word,result});
  }
  function logPractice() {
    const day=localDay(new Date());
    const prior=child.practice.find(([d,id,n])=>d===day && id===book.id && n===page);
    if (prior) prior[3]++;
    else child.practice.unshift([day,book.id,page,1]);
    send({action:'practice',id:child.id,day,book:book.id,page});
  }
  function practiceCount() {
    return child.practice.reduce((sum,[,id,n,count])=>sum+(id===book.id && n===page?count:0),0);
  }
  return {history:()=>child.books,logScene,scenes:()=>child.scenes,logDictation,missed:()=>child.missed,logPractice,practiceCount,mark,vocabulary:()=>child.vocabulary,init,readers:()=>data.children,report,pull,filter,decorate,visit,resume,save,leave,stopLoop,looping:()=>!!loop,all:()=>{ view='all'; }};
})();
