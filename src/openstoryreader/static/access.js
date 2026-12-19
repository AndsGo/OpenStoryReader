const permissions = (() => {
  const session='osr.parent', device='osr.device';
  let key, operation, noPin=false;
  function headers() {
    return state.readOnly ? {'X-Device':key} : {'X-Parent':sessionStorage.getItem(session)||''};
  }
  async function request(action,fields={},signal) {
    const response=await fetch('/access',{method:'POST',signal,headers:{...headers(),'X-Reader':'access',
      'Content-Type':'application/json'},body:JSON.stringify({scope:state.scope,action,...fields})});
    if (!response.ok) throw Error(tr('无法操作，请刷新后重试。'));
    const result=await response.json();
    if (result.error) throw Error(serverText(result.error));
    return result;
  }
  function pin(action) {
    operation=action;
    $('pinForm').reset();
    $('pinError').textContent='';
    $('pinTitle').textContent={setup:tr('首次设置家长 PIN'),change:tr('修改家长 PIN'),unlock:tr('家长解锁')}[action];
    $('againLabel').hidden=$('again').disabled=action==='unlock';
    $('oldLabel').hidden=$('oldPin').disabled=action!=='change';
    $('pinDialog').showModal();
  }
  $('cancelPin').onclick=()=>$('pinDialog').close();
  $('pinDialog').onclose=()=>$('pinForm').reset();
  $('pinForm').onsubmit=async e=>{
    e.preventDefault();
    const value=$('pin').value;
    if (operation!=='unlock' && $('again').value!==value) {
      $('pinError').textContent=tr('两次输入不一致。');
      return;
    }
    $('submitPin').disabled=true;
    try {
      const result=await request(operation,operation==='change'?{pin:$('oldPin').value,newPin:value}:{pin:value});
      sessionStorage.setItem(session,result.secret);
      location.reload();
    } catch(e) { $('pinError').textContent=e.message; }
    finally { $('submitPin').disabled=false; }
  };
  $('lock').onclick=async()=>{
    try {
      await request('lock');
      sessionStorage.removeItem(session);
      location.reload();
    } catch(e) { alert(e.message); }
  };
  async function devices(action='list',fields={}) {
    $('accessError').textContent='';
    try {
      const data=await request(action,fields);
      $('approval').checked=data.required;
      $('allowRecording').checked=data.recording;
      $('devices').replaceChildren(...data.devices.map(([device,label,role])=>{
        const row=document.createElement('article'), title=document.createElement('strong');
        title.textContent=tr('设备 ')+device.slice(0,10);
        const info=document.createElement('small');
        info.textContent=label;
        const select=document.createElement('select');
        select.setAttribute('aria-label',title.textContent);
        select.add(new Option(tr('停用学习档案'),'blocked'));
        select.add(new Option(tr('可切换全部读者'),'all'));
        for (const c of learning.readers()) select.add(new Option(tr('仅限 ')+readerLabel(c.name),c.id));
        select.value=role;
        if (!select.value) select.value='blocked';
        select.onchange=()=>devices('assign',{device,role:select.value});
        row.append(title,info,select);
        return row;
      }));
      if (!data.devices.length) $('devices').textContent=tr('还没有家庭设备连接此书库。');
    } catch(e) { $('accessError').textContent=e.message; }
  }
  $('allowRecording').onchange=async e=>{
    const box=e.target;
    box.disabled=true;
    try {
      const data=await request('recording',{enabled:box.checked});
      box.checked=data.recording;
      $('accessError').textContent='';
    } catch (error) {
      box.checked=!box.checked;
      $('accessError').textContent=error.message;
    } finally { box.disabled=false; }
  };
  $('approval').onchange=()=>devices('approval',{required:$('approval').checked});
  $('permissions').onclick=()=>{ $('accessDialog').showModal(); devices(); };
  $('refreshDevices').onclick=()=>devices();
  $('closeAccess').onclick=()=>$('accessDialog').close();
  $('changePin').onclick=()=>pin(noPin?'setup':'change');
  $('retryAccess').onclick=()=>location.reload();
  $('blocked').oncancel=e=>e.preventDefault();
  function block() {
    if (!$('blocked').open) {
      $('audio').pause();
      $('dictation').close();
      story.close();
      practice.close();
      $('blocked').showModal();
    }
  }
  async function init() {
    if (state.readOnly) {
      key=localStorage.getItem(device);
      if (!/^[0-9a-f]{64}$/.test(key)) {
        key=Array.from(crypto.getRandomValues(new Uint8Array(32)),n=>n.toString(16).padStart(2,'0')).join('');
        localStorage.setItem(device,key);
      }
    }
    const status=await request('status');
    state.parent=status.role==='parent';
    noPin=!state.readOnly && !!status.setup;
    $('changePin').textContent=noPin?tr('设置家长 PIN'):tr('修改 PIN');
    $('mode').textContent=state.parent?(noPin?tr('本机模式 · 未设 PIN'):tr('家长模式 · 10 分钟内有效')):tr('儿童模式');
    if (state.readOnly) {
      $('deviceCode').textContent=tr('设备码 ')+status.code;
      $('mode').textContent+=' · '+status.code;
      if (status.role==='blocked') { block(); return false; }
    } else {
      $('unlock').hidden=state.parent && !noPin;
      $('unlock').textContent=noPin?tr('设置家长 PIN'):tr('家长解锁');
      $('unlock').onclick=()=>pin(noPin?'setup':'unlock');
      if (state.portal && !state.parent) {
        $('mode').textContent=tr('管理页已锁定');
        $('portalHelp').textContent=status.setup?tr('请先设置独立的家长 PIN。'):tr('请用家长 PIN 解锁后管理家庭学习数据。');
        return false;
      }
    }
    $('profiles').hidden=$('permissions').hidden=!state.parent;
    $('lock').hidden=!state.parent || noPin;
    if (!state.parent) state.demo=true;
    else if (status.remaining!=null) {
      setTimeout(()=>location.reload(),Math.ceil(status.remaining*1000)+100);
      setInterval(async()=>{
        try { if ((await request('status')).role!=='parent') location.reload(); }
        catch { sessionStorage.removeItem(session); location.reload(); }
      },5000);
    }
    return true;
  }
  return {headers,init,block,recording:async()=>(await request('status',{},AbortSignal.timeout(5000))).recording};
})();
