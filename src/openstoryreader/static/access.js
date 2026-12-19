const permissions = (() => {
  const device='osr.device';
  let key;
  function headers() {
    return state.readOnly ? {'X-Device':key} : {};
  }
  async function request(action,fields={},signal) {
    const response=await fetch('/access',{method:'POST',signal,headers:{...headers(),'X-Reader':'access',
      'Content-Type':'application/json'},body:JSON.stringify({scope:state.scope,action,...fields})});
    if (!response.ok) throw Error(tr('无法操作，请刷新后重试。'));
    const result=await response.json();
    if (result.error) throw Error(serverText(result.error));
    return result;
  }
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
    if (state.readOnly) {
      $('deviceCode').textContent=tr('设备码 ')+status.code;
      $('mode').hidden=false;
      $('mode').textContent=tr('设备码 ')+status.code;
      if (status.role==='blocked') { block(); return false; }
    }
    $('profiles').hidden=$('permissions').hidden=!state.parent;
    if (!state.parent) state.demo=true;
    return true;
  }
  return {headers,init,block,recording:async()=>(await request('status',{},AbortSignal.timeout(5000))).recording};
})();
