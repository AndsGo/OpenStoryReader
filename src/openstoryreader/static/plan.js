function localDay(d) {
  return [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-');
}

(() => {
  let reader, today, month, selected, read, goalDates;
  const shift = (d,n) => new Date(d.getFullYear(),d.getMonth(),d.getDate()+n);
  const monday = d => shift(d,-((d.getDay()+6)%7));
  const first = (d,n=0) => new Date(d.getFullYear(),d.getMonth()+n,1);
  const duration = s => Math.floor(s/60)+tr(' 分 ')+Math.floor(s%60)+tr(' 秒');
  const message = text => $('planMessage').textContent=text;
  function stats(date) {
    const key=localDay(date);
    const {pages,seconds}=reader.daily[key] || {pages:0,seconds:0};
    const [p,m]=reader.goals[goalDates.find(day=>day<=key)] || [0,0];
    return {pages,seconds,p,m,met:!!(p||m) && pages>=p && seconds>=m*60,active:read.has(key)};
  }
  function detail(date) {
    const {pages,seconds,p,m,met,active}=stats(date);
    if (active && !pages) return tr('已阅读 · 旧记录无每日明细');
    return pages+(p?' / '+p:'')+(language==='en'?' pages · ':' 页 · ')+duration(seconds)+(m?' / '+m+tr(' 分'):'')+
      (met?tr(' · 已达标'):p||m?tr(' · 未达标'):tr(' · 未设目标'));
  }
  function week() {
    const start=monday(selected);
    const rows=Array.from({length:7},(_,i)=>stats(shift(start,i)));
    const sum=k=>rows.reduce((n,r)=>n+Number(r[k]),0);
    $('dayDetail').textContent=localDay(selected)+'　'+detail(selected);
    $('nextWeek').disabled=shift(start,7)>today;
    $('weekReport').textContent=localDay(start)+tr(' 至 ')+localDay(shift(start,6))+tr(' · 阅读 ')+sum('active')+
      tr(' 天 · 达标 ')+sum('met')+tr(' 天 · ')+sum('pages')+tr(' 页 · 听读 ')+duration(sum('seconds'))+
      (rows.some(r=>r.active&&!r.pages)?tr('（旧记录仅计天数）'):'');
  }
  function calendar() {
    const grid=$('calendar');
    grid.replaceChildren();
    $('monthLabel').textContent=localDay(month).slice(0,7)+tr(' 阅读日历');
    $('nextMonth').disabled=first(month,1)>today;
    for (const label of tr('一二三四五六日')) {
      const el=document.createElement('span');
      el.textContent=label;
      grid.append(el);
    }
    for (let d=month; d<first(month,1); d=shift(d,1)) {
      const date=d, key=localDay(d), row=stats(d);
      const el=document.createElement('button');
      if (d.getDate()===1) el.style.gridColumnStart=d.getDay()||7;
      el.textContent=d.getDate();
      el.className=row.met?'met':row.active?'read':'';
      el.disabled=d>today;
      el.title=key+' '+detail(d);
      el.setAttribute('aria-label',el.title);
      if (key===localDay(today)) el.setAttribute('aria-current','date');
      el.onclick=()=>{ selected=date; week(); };
      grid.append(el);
    }
    week();
  }
  function show(data) {
    reader=data;
    today=selected=shift(new Date(),0);
    month=first(today);
    read=new Set([...reader.days.map(s=>localDay(new Date(s))),...Object.keys(reader.daily)]);
    goalDates=Object.keys(reader.goals).sort().reverse();
    const {p,m,active}=stats(today);
    let streak=0;
    for (let d=active?today:shift(today,-1); read.has(localDay(d)); d=shift(d,-1)) streak++;
    $('planTitle').textContent=reader.name+' · '+$('openPlan').textContent;
    $('todayPlan').textContent=tr('连续阅读 ')+streak+(language==='en' && streak===1?' day · Today ':tr(' 天　今日 '))+detail(today);
    $('goalForm').elements.pages.value=p;
    $('goalForm').elements.minutes.value=m;
    calendar();
  }
  $('prevMonth').onclick=()=>{month=first(month,-1);calendar();};
  $('nextMonth').onclick=()=>{month=first(month,1);calendar();};
  function moveWeek(n) {
    selected=shift(monday(selected),7*n);
    month=first(selected);
    calendar();
  }
  $('prevWeek').onclick=()=>moveWeek(-1);
  $('nextWeek').onclick=()=>moveWeek(1);
  $('closePlan').onclick=()=>$('planDialog').close();
  $('openPlan').onclick=async()=>{
    try {
      show(await learning.report());
      message('');
      $('dbFile').value=$('dbPreview').textContent='';
      $('restoreDB').hidden=true;
      $('backupSettings').open=$('goalSettings').open=false;
      $('planDialog').showModal();
    } catch(e) { alert(e.message); }
  };
  $('goalForm').onsubmit=async e=>{
    e.preventDefault();
    const form=new FormData(e.target);
    form.set('id',reader.id);
    form.set('day',localDay(new Date()));
    form.set('epoch',reader.epoch);
    try {
      await post('goal',form);
      show(await learning.report());
      message(tr('目标已保存'));
      $('goalSettings').open=false;
    } catch(e) { message(e.message); }
  };
  $('downloadDB').onclick=async()=>{
    try {
      const {content}=await post('backup');
      const link=document.createElement('a');
      link.download='OpenStoryReader-'+localDay(new Date())+'.sqlite3';
      link.href=URL.createObjectURL(new Blob([Uint8Array.from(atob(content),c=>c.charCodeAt(0))]));
      link.click();
      setTimeout(()=>URL.revokeObjectURL(link.href),5000);
    } catch(e) { message(e.message); }
  };
  $('dbFile').onchange=async e=>{
    $('restoreDB').hidden=true;
    $('dbPreview').textContent='';
    const file=e.target.files[0];
    if (!file) return;
    const form=new FormData();
    form.set('database',file);
    try {
      const {counts,current,digest}=await post('preview',form);
      if ($('dbFile').files[0]!==file) return;
      form.set('digest',digest);
      $('dbPreview').textContent=counts[0]+(language==='en' && counts[0]===1?' library · ':tr(' 个书库 · '))+
        counts[1]+(language==='en' && counts[1]===1?' profile · ':tr(' 个档案 · '))+
        counts[2]+(language==='en' && counts[2]===1?' progress record':tr(' 条进度'))+
        (current?'':tr(' · 未包含当前书库，恢复后当前书库会重置'));
      $('restoreDB').hidden=false;
      $('restoreDB').onclick=async()=>{
        if (!confirm(tr('将替换所有书库的学习数据，系统会先备份现有记录。确认恢复？'))) return;
        $('restoreDB').disabled=true;
        try {
          const {saved}=await post('restore',form);
          alert(tr('恢复完成，请刷新其他设备。恢复前的备份已保存到 ')+saved);
          location.reload();
        } catch(e) { message(e.message); }
        finally { $('restoreDB').disabled=false; }
      };
    } catch { $('dbPreview').textContent=tr('无法验证备份，请检查文件。现有数据未更改。'); }
  };
})();
