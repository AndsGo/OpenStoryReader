(() => {
  const dialog = $('studio'), track = $('track'), stamp = $('stamp');
  const labels = {pending:'待确认', confirmed:'已确认', unread:'未朗读', unresolved:'存疑'};
  let draft, index, timer, stopAt, dirty, busy;

  function draw(seek = true) {
    const rows = draft.pages, row = rows[index];
    const done = rows.filter(r => r.status !== 'pending').length;
    $('completion').max = rows.length;
    $('completion').value = done;
    $('reviewNote').textContent = '已复核 ' + done + ' / ' + rows.length +
      ' · 已确认 ' + rows.filter(r=>r.status==='confirmed').length + (dirty ? ' · 尚未保存' : ' · 草稿已保存');
    $('jump').replaceChildren(...rows.map((r,i)=>new Option('第 '+(i+1)+' 页 · '+labels[r.status],i)));
    $('jump').selectedIndex = index;
    $('earlier').disabled = index === 0;
    $('later').disabled = index === rows.length-1;
    $('proof').src = url(book.id,row.route);
    $('opening').textContent = (row.textSource || '手动').toUpperCase() + ' · ' + (row.opening || '请对照书页试听');
    $('context').textContent = row.transcriptContext ? '转写片段 · '+row.transcriptContext : '无匹配片段';
    $('suggestion').textContent = row.candidateSeconds == null ? '暂无候选，可手动定位' : '参考起点 '+row.candidateSeconds+' 秒';
    stamp.value = row.seconds ?? row.candidateSeconds ?? '';
    if (seek) {
      track.pause();
      stopAt = null;
      if (stamp.value !== '') track.currentTime = Number(stamp.value);
    }
  }

  async function request(action) {
    if (busy) return;
    busy = true;
    $('reviewError').textContent = '';
    $('workspace').inert = $('startReview').inert = true;
    const data = new FormData();
    data.set('id',book.id);
    if (draft?.ready) {
      data.set('version',draft.version);
      data.set('edits',JSON.stringify(draft.pages.map(({route,status,seconds})=>({route,status,seconds}))));
    }
    try {
      const result = await post(action,data);
      if (!dialog.open) return;
      if (action === 'publish') {
        await refresh(book.id);
        await openBook(book,true);
        dirty = false;
        dialog.close();
        $('status').textContent += ' 已发布 '+result.pages.filter(r=>r.status==='confirmed').length+' 个翻页时间点。';
        return;
      }
      draft = result;
      dirty = false;
      $('startReview').hidden = !!(result.ready || result.running);
      $('workspace').hidden = !result.ready;
      if (result.running) {
        $('reviewNote').textContent = result.message+'… 可关闭窗口，稍后回来复核。';
        timer = setTimeout(()=>request('review'),900);
      } else if (result.ready) {
        if (action !== 'save-review') index = Math.max(0,result.pages.findIndex(r=>r.status==='pending'));
        draw(action !== 'save-review');
      } else {
        $('reviewNote').textContent = result.published ? '当前时间表已生效。重新发布前会自动备份。' : '请选择生成方式';
        $('manual').textContent = result.published ? '复核已有时间表' : '手动标记';
        $('reviewError').textContent = result.message || (result.model ? '' : '未找到本地模型，请配置 ~/.openstoryreader/whisper.bin 或使用手动标记。');
      }
    } catch(e) { $('reviewError').textContent = e.message; }
    finally { busy = false; $('workspace').inert = $('startReview').inert = false; }
  }

  $('align').onclick = () => {
    audio.pause();
    draft = null;
    dirty = false;
    stopAt = null;
    $('startReview').hidden = $('workspace').hidden = true;
    $('reviewNote').textContent = '正在读取复核进度…';
    track.src = url(book.id,'audio');
    dialog.showModal();
    request('review');
  };
  function close() {
    if (!busy && (!dirty || confirm('关闭将放弃未保存的修改，继续吗？'))) dialog.close();
  }
  dialog.oncancel = e => { e.preventDefault(); close(); };
  $('exitReview').onclick = close;
  dialog.onclose = () => { clearTimeout(timer); track.pause(); track.removeAttribute('src'); track.load(); };
  $('generate').onclick = () => request('align');
  $('manual').onclick = () => request('manual');
  $('saveDraft').onclick = () => request('save-review');
  $('discard').onclick = () => {
    if (confirm('丢弃当前草稿？已发布的时间表不受影响。')) request('discard');
  };
  $('publish').onclick = () => {
    if (!draft.published || confirm('将备份并替换当前时间表，确认发布？')) request('publish');
  };
  $('jump').onchange = () => { index = $('jump').selectedIndex; draw(); };
  $('earlier').onclick = () => { index--; draw(); };
  $('later').onclick = () => { index++; draw(); };
  function adjust(value) {
    const row = draft.pages[index];
    row.seconds = Number.isFinite(value) ? Math.max(0,Math.round(value*1000)/1000) : null;
    row.status = 'pending';
    dirty = true;
    $('reviewNote').textContent = '起点已调整，请确认本页并保存。';
    $('completion').value = draft.pages.filter(r=>r.status!=='pending').length;
    $('jump').options[index].textContent = '第 '+(index+1)+' 页 · 待确认';
  }
  stamp.oninput = () => adjust(stamp.valueAsNumber);
  function setTime(t) { adjust(t); draw(false); }
  $('minus').onclick = () => setTime(Number(stamp.value)-.1);
  $('plus').onclick = () => setTime(Number(stamp.value)+.1);
  $('mark').onclick = () => setTime(track.currentTime);
  $('preview').onclick = async () => {
    const start = stamp.value === '' ? track.currentTime : Number(stamp.value);
    stopAt = start+4;
    track.currentTime = Math.max(0,start-1.5);
    try { await track.play(); } catch { $('reviewError').textContent = '无法播放，请检查音频。'; }
  };
  track.ontimeupdate = () => {
    if (stopAt!==null && track.currentTime>=stopAt) { track.pause(); stopAt=null; }
  };
  track.onpause = () => { stopAt = null; };
  function decide(status) {
    const seconds = stamp.valueAsNumber;
    if (status==='confirmed' && (!Number.isFinite(seconds) || seconds<0 || seconds>=track.duration)) {
      $('reviewError').textContent = '请选择录音范围内的有效起点。';
      return;
    }
    $('reviewError').textContent = '';
    Object.assign(draft.pages[index],{status,seconds:status==='confirmed'?seconds:null});
    dirty = true;
    if (index<draft.pages.length-1) index++;
    draw();
  }
  $('confirmTime').onclick = () => decide('confirmed');
  $('unread').onclick = () => decide('unread');
  $('unsure').onclick = () => decide('unresolved');
})();

(() => {
  const settings = $('settings'), form = $('preferences'), note = $('envStatus');
  function showEnvironment(result) {
    const d = result.info;
    const services = [['FFmpeg',d.ffmpeg],['ffprobe',d.ffprobe],['Whisper 滤镜',d.whisper],
      ['Windows OCR',d.windows],['Tesseract 英文数据',d.tesseract]];
    $('hardware').textContent = [d.system+' · '+d.memory+' GiB 内存',d.cpu,d.gpu,
      'PyMuPDF '+d.pdf,services.map(([name,ok])=>(ok?'✓ ':'缺少 ')+name).join('  ·  ')].join('\n');
    $('model').replaceChildren(...Object.entries(result.models).map(([k,v])=>new Option(v,k)));
    if (!$('model').length) $('model').add(new Option('未发现 GGML 模型',''));
    if (result.selected) $('model').value = result.selected;
    $('device').value = result.device;
    $('engine').value = result.ocr;
    $('engine').querySelector('[value=windows]').disabled = !d.windows;
    $('engine').querySelector('[value=tesseract]').disabled = !d.tesseract;
    if ($('engine').selectedOptions[0]?.disabled) $('engine').value = 'auto';
    $('results').hidden = true;
  }
  async function run(action) {
    const data = new FormData(form);
    form.inert = true;
    note.className = 'muted';
    note.textContent = {environment:'检测中…',benchmark:'使用内置样书测试 4 个扫描页和 6 秒英文朗读…',preferences:'验证并保存设置…'}[action];
    try {
      const result = await post(action,data);
      if (action==='environment') showEnvironment(result);
      if (action==='benchmark') {
        $('results').hidden = false;
        $('results').textContent = 'OCR · 4 页 '+result.ocrSeconds+' 秒\n'+result.text.join(' / ')+
          '\n转写 · '+result.backend+' · '+result.audioSeconds+' 秒\n'+result.speech;
      }
      note.textContent = result.saved ? '已保存，下次对齐生效。' : '';
    } catch(e) { note.className = 'warn'; note.textContent = e.message; }
    finally { form.inert = false; }
  }
  $('environment').onclick = () => { settings.showModal(); run('environment'); };
  $('closeSettings').onclick = () => settings.close();
  $('recheck').onclick = () => run('environment');
  $('bench').onclick = () => run('benchmark');
  form.onchange = () => { $('results').hidden = true; note.textContent = ''; };
  form.onsubmit = e => { e.preventDefault(); run('preferences'); };
})();
