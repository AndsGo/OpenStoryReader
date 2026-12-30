(() => {
  const dialog = $('studio'), track = $('track'), stamp = $('stamp');
  const trackPlay = $('trackPlay'), trackScrubber = $('trackScrubber'), trackTime = $('trackTime');
  const labels = {pending:tr('待确认'), confirmed:tr('已确认'), unread:tr('未朗读'), unresolved:tr('存疑')};
  let draft, index, timer, stopAt, dirty, busy, trackDragging = false;
  function fmtTrackTime(sec) {
    if (!Number.isFinite(sec) || sec < 0) return '0:00';
    const s = Math.floor(sec);
    return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
  }
  function updateTrackBar() {
    if (!trackScrubber || !trackTime) return;
    const dur = Number.isFinite(track.duration) && track.duration > 0 ? track.duration : 0;
    if (dur > 0) trackScrubber.max = dur;
    if (!trackDragging) trackScrubber.value = Math.min(dur || 100, track.currentTime || 0);
    trackTime.textContent = fmtTrackTime(track.currentTime || 0) + ' / ' + fmtTrackTime(dur);
  }
  if (trackPlay) {
    trackPlay.onclick = async () => {
      if (track.paused) {
        try { await track.play(); } catch { $('reviewError').textContent = tr('无法播放，请检查音频。'); }
      } else track.pause();
    };
  }
  if (trackScrubber) {
    trackScrubber.oninput = () => {
      trackDragging = true;
      const dur = Number.isFinite(track.duration) && track.duration > 0 ? track.duration : 0;
      if (trackTime) trackTime.textContent = fmtTrackTime(Number(trackScrubber.value)) + ' / ' + fmtTrackTime(dur);
    };
    trackScrubber.onchange = () => {
      trackDragging = false;
      stopAt = null;
      track.currentTime = Number(trackScrubber.value);
      updateTrackBar();
    };
  }
  for (const ev of ['loadedmetadata', 'durationchange', 'timeupdate', 'seeked']) {
    track.addEventListener(ev, updateTrackBar);
  }
  track.addEventListener('play', () => { if (trackPlay) trackPlay.textContent = tr('暂停'); });
  track.addEventListener('pause', () => { if (trackPlay) trackPlay.textContent = tr('▶ 播放'); });
  track.addEventListener('ended', () => { if (trackPlay) trackPlay.textContent = tr('▶ 播放'); updateTrackBar(); });

  function publishState() {
    const rows=draft.pages;
    const pending=rows.filter(r=>r.status==='pending').length;
    const confirmed=rows.filter(r=>r.status==='confirmed');
    const invalid=confirmed.find((r,i)=>i && r.seconds<=confirmed[i-1].seconds);
    $('publish').disabled=!!pending || !confirmed.length || !!invalid;
    $('pendingPage').disabled=!pending;
    $('publishHint').textContent=pending ? tr('还有 ')+pending+tr(' 页待确认，可随时保存草稿。') :
      !confirmed.length ? tr('至少确认一个朗读起点。') :
      invalid ? tr('第 ')+(rows.indexOf(invalid)+1)+tr(' 页起点须晚于前一已确认页。') :
      tr('可发布 ')+confirmed.length+tr(' 个时间点。未朗读和存疑的 ')+(rows.length-confirmed.length)+tr(' 页仍可手动查看。');
  }
  function draw(seek = true) {
    publishState();
    const rows = draft.pages, row = rows[index];
    const done = rows.filter(r => r.status !== 'pending').length;
    $('studioTitle').textContent=tr('逐页复核 · ')+cleanTitle(book.title);
    $('completion').max = rows.length;
    $('completion').value = done;
    $('reviewNote').textContent = tr('已复核 ') + done + ' / ' + rows.length +
      tr(' · 已确认 ') + rows.filter(r=>r.status==='confirmed').length + (dirty ? tr(' · 尚未保存') : tr(' · 草稿已保存'));
    $('jump').replaceChildren(...rows.map((r,i)=>new Option(tr('第 ')+(i+1)+tr(' 页 · ')+labels[r.status],i)));
    $('jump').selectedIndex = index;
    $('earlier').disabled = index === 0;
    $('later').disabled = index === rows.length-1;
    $('proof').src = url(book.id,row.route);
    $('opening').textContent = (row.textSource || tr('手动')).toUpperCase() + ' · ' + (row.opening || tr('请对照书页试听'));
    $('context').textContent = row.transcriptContext ? tr('转写片段 · ')+row.transcriptContext : tr('无匹配片段');
    $('suggestion').textContent = row.candidateSeconds == null ? tr('暂无候选，可手动定位') : tr('参考起点 ')+row.candidateSeconds+tr(' 秒');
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
        $('status').textContent += tr(' 已发布 ')+result.pages.filter(r=>r.status==='confirmed').length+tr(' 个翻页时间点。');
        return;
      }
      draft = result;
      dirty = false;
      $('startReview').hidden = !!(result.ready || result.running);
      $('workspace').hidden = !result.ready;
      if (result.running) {
        $('reviewNote').textContent = serverText(result.message)+tr('… 可关闭窗口，稍后回来复核。');
        timer = setTimeout(()=>request('review'),900);
      } else if (result.ready) {
        if (action !== 'save-review') index = Math.max(0,result.pages.findIndex(r=>r.status==='pending'));
        draw(action !== 'save-review');
      } else {
        $('reviewNote').textContent = result.published ? tr('当前时间表已生效。重新发布前会自动备份。') : tr('请选择生成方式');
        readiness();
        $('manual').textContent = result.published ? tr('复核已有时间表') : tr('手动标记');
        $('reviewError').textContent = serverText(result.message) || '';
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
    $('studioTitle').textContent=tr('制作朗读 · ')+cleanTitle(book.title);
    $('reviewNote').textContent = tr('正在读取复核进度…');
    trackDragging = false;
    if (trackPlay) trackPlay.textContent = tr('▶ 播放');
    if (trackScrubber) { trackScrubber.value = 0; trackScrubber.max = 100; }
    if (trackTime) trackTime.textContent = '0:00 / 0:00';
    track.src = url(book.id,'audio');
    dialog.showModal();
    request('review');
  };
  function close() {
    if (!busy && (!dirty || confirm(tr('关闭将放弃未保存的修改，继续吗？')))) dialog.close();
  }
  dialog.oncancel = e => { e.preventDefault(); close(); };
  $('exitReview').onclick = close;
  dialog.onclose = () => { clearTimeout(timer); track.pause(); track.removeAttribute('src'); track.load(); };
  $('generate').onclick = () => request('align');
  $('manual').onclick = () => request('manual');
  $('saveDraft').onclick = () => request('save-review');
  $('discard').onclick = () => {
    if (confirm(tr('丢弃当前草稿？已发布的时间表不受影响。'))) request('discard');
  };
  $('publish').onclick = () => {
    if (!draft.published || confirm(tr('将备份并替换当前时间表，确认发布？'))) request('publish');
  };
  function go(i) {
    index=i;
    draw();
    if ($('continuous').checked && stamp.value!=='') $('preview').click();
  }
  function nextPending() {
    const rows=draft.pages;
    const i=rows.findIndex((r,n)=>n>index && r.status==='pending');
    return i<0 ? rows.findIndex(r=>r.status==='pending') : i;
  }
  $('pendingPage').onclick=()=>go(nextPending());
  $('jump').onchange = () => go($('jump').selectedIndex);
  $('earlier').onclick = () => go(index-1);
  $('later').onclick = () => go(index+1);
  function adjust(value) {
    const row = draft.pages[index];
    row.seconds = Number.isFinite(value) ? Math.max(0,Math.round(value*1000)/1000) : null;
    row.status = 'pending';
    dirty = true;
    $('reviewNote').textContent = tr('起点已调整，请确认本页并保存。');
    $('completion').value = draft.pages.filter(r=>r.status!=='pending').length;
    publishState();
    $('jump').options[index].textContent = tr('第 ')+(index+1)+tr(' 页 · 待确认');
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
    try { await track.play(); } catch { $('reviewError').textContent = tr('无法播放，请检查音频。'); }
  };
  track.ontimeupdate = () => {
    if (stopAt!==null && track.currentTime>=stopAt) { track.pause(); stopAt=null; }
  };
  track.onpause = () => { stopAt = null; };
  function decide(status) {
    const seconds = stamp.valueAsNumber;
    if (status==='confirmed' && (!Number.isFinite(seconds) || seconds<0 || seconds>=track.duration)) {
      $('reviewError').textContent = tr('请选择录音范围内的有效起点。');
      return;
    }
    $('reviewError').textContent = '';
    Object.assign(draft.pages[index],{status,seconds:status==='confirmed'?seconds:null});
    dirty = true;
    const next=nextPending();
    if (next>=0) go(next);
    else draw();
  }
  $('confirmTime').onclick = () => decide('confirmed');
  $('unread').onclick = () => decide('unread');
  $('unsure').onclick = () => decide('unresolved');
})();

(() => {
  const settings = $('settings'), form = $('preferences'), note = $('envStatus');
  function showEnvironment(result) {
    const d = result.info;
    const services = [['FFmpeg',d.ffmpeg],[d.ffprobe?'ffprobe':tr('内置 MP3 探测'),true],[tr('Whisper 引擎'),d.whisper||d.whisperCli],
      ['Windows OCR',d.windows],[tr('Tesseract 英文数据'),d.tesseract],[tr('高精度强制对齐'),d.ctcReady],[tr('Kokoro 自然人声'),d.kokoroReady]];
    $('hardware').textContent = [d.system+' · '+d.memory+tr(' GiB 内存'),d.cpu.replace(/ 线程$/,tr(' 线程')),tr(d.gpu),
      'PyMuPDF '+d.pdf,services.map(([name,ok])=>(ok?'✓ ':tr('缺少 '))+name).join('  ·  ')].join('\n');
    $('model').replaceChildren(...Object.entries(result.models).map(([k,v])=>new Option(v,k)));
    if (!$('model').length) $('model').add(new Option(tr('未发现 GGML 模型'),''));
    if (result.selected) $('model').value = result.selected;
    $('device').value = result.device;
    $('engine').value = result.ocr;
    $('engine').querySelector('[value=windows]').disabled = !d.windows;
    $('engine').querySelector('[value=tesseract]').disabled = !d.tesseract;
    $('installOcr').hidden = !!d.tesseract;
    $('installWhisperCli').hidden = !!(d.whisper || d.whisperCli || !d.canDownloadWhisperCli);
    if ($('ttsVoice') && d.ttsVoices) {
      $('ttsVoice').replaceChildren(...Object.entries(d.ttsVoices).map(([k, v]) => new Option(tr(v), k)));
      if (result.ttsVoice) $('ttsVoice').value = result.ttsVoice;
    }
    if ($('installCtcAlign')) $('installCtcAlign').hidden = !!d.ctcReady;
    if ($('ctcInfo')) {
      $('ctcInfo').textContent = d.ctcReady
        ? tr('已启用 wav2vec2 CTC 高精度强制对齐（纯 CPU 约 5 秒/本，自动优先于 Whisper 使用）。')
        : d.ctcModel
          ? tr('已下载模型文件；安装 onnxruntime 与 numpy 后即可启用。')
          : tr('未安装高精度对齐模型；安装后可直接按已知英文逐页强制对齐，速度更快、更抗错位。');
    }
    if ($('installKokoro')) $('installKokoro').hidden = !!d.kokoroReady;
    if ($('ttsInfo')) {
      $('ttsInfo').textContent = d.kokoroReady
        ? tr('已启用 Kokoro-82M 自然人声（查词与兜底朗读自动生效并缓存）。')
        : d.kokoroModel
          ? tr('已下载模型文件；安装可选依赖 kokoro-onnx 后即可启用。')
          : tr('未安装自然人声模型，当前使用 eSpeak 机械音兜底。');
    }
    if ($('engine').selectedOptions[0]?.disabled) $('engine').value = 'auto';
    $('results').hidden = true;
  }
  async function run(action) {
    const data = new FormData(form);
    form.inert = true;
    note.className = 'muted';
    note.textContent = {environment:tr('检测中…'),benchmark:tr('使用内置样书测试 4 个扫描页和 6 秒英文朗读…'),preferences:tr('验证并保存设置…')}[action];
    try {
      const result = await post(action,data);
      if (action==='environment') showEnvironment(result);
      if (action==='benchmark') {
        $('results').hidden = false;
        $('results').textContent = tr('OCR · 4 页 ')+result.ocrSeconds+tr(' 秒\n')+result.text.join(' / ')+
          tr('\n转写 · ')+result.backend+' · '+result.audioSeconds+tr(' 秒\n')+result.speech;
      }
      note.textContent = result.saved ? tr('已保存，下次对齐生效。') : '';
    } catch(e) { note.className = 'warn'; note.textContent = e.message; }
    finally { form.inert = false; }
  }
  let poll, transferring=false;
  async function transfer(choice=null) {
    if (transferring) return;
    clearTimeout(poll);
    poll=null;
    transferring=true;
    const button=$('installModel'), ocrBtn=$('installOcr'), cliBtn=$('installWhisperCli'), ttsBtn=$('installKokoro'), ctcBtn=$('installCtcAlign'), progress=$('downloadProgress'), status=$('downloadStatus');
    button.disabled=ocrBtn.disabled=cliBtn.disabled=true;
    if (ttsBtn) ttsBtn.disabled=true;
    if (ctcBtn) ctcBtn.disabled=true;
    try {
      const data=new FormData();
      data.set('name',choice||$('downloadChoice').value);
      const job=await post(choice?'model-install':'model-status',data);
      if (!job.name) return;
      progress.hidden=false;
      progress.max=job.total;
      progress.value=job.received;
      if (job.running) {
        status.textContent=job.name+' · '+Math.floor(job.received/job.total*100)+'% · '+(job.received/1048576).toFixed(1)+' MiB';
        if (settings.open) poll=setTimeout(()=>transfer(),600);
        return;
      }
      if (job.error) throw Error(serverText(job.error));
      button.textContent=tr('下载并安装');
      if (job.kind==='ocr' || job.kind==='cli' || job.kind==='tts' || job.kind==='align') {
        const fresh = choice || status.dataset.active==='yes';
        status.dataset.active='';
        status.textContent=job.kind==='ocr'
          ? tr('英文 OCR 数据已校验并安装。')
          : job.kind==='tts'
            ? tr('Kokoro 自然人声模型已校验并安装。')
            : job.kind==='align'
              ? tr('高精度强制对齐模型已校验并安装。')
              : tr('Whisper 引擎已校验并安装。');
        if (fresh && settings.open) run('environment');
        return;
      }
      if (!Array.from($('model').options).some(o=>o.value===job.file)) {
        if (!$('model').value && $('model').length===1) $('model').replaceChildren();
        $('model').add(new Option(job.file,job.file));
      }
      if (choice || status.dataset.active==='yes') $('model').value=job.file;
      status.dataset.active='';
      status.textContent=job.name+tr(' 已校验并安装。选择后点击「保存设置」启用。');
    } catch(e) {
      status.dataset.active='';
      status.textContent=e.message;
      button.textContent=tr('重试下载');
    } finally {
      transferring=false;
      button.disabled=ocrBtn.disabled=cliBtn.disabled=!!poll;
      if (ttsBtn) ttsBtn.disabled=!!poll;
      if (ctcBtn) ctcBtn.disabled=!!poll;
      $('downloadChoice').disabled=!!poll;
    }
  }
  function startDownload(name, hint) {
    $('downloadChoice').disabled=true;
    $('downloadStatus').dataset.active='yes';
    $('downloadStatus').textContent=hint;
    $('downloadProgress').hidden=false;
    $('downloadProgress').removeAttribute('value');
    transfer(name);
  }
  $('installModel').onclick=()=>startDownload($('downloadChoice').value, tr('正在连接 Hugging Face…'));
  $('installOcr').onclick=()=>startDownload('tessdata-eng', tr('正在下载英文 OCR 数据…'));
  $('installWhisperCli').onclick=()=>startDownload('whisper-cli', tr('正在下载 Whisper 引擎…'));
  if ($('installKokoro')) $('installKokoro').onclick=()=>startDownload('kokoro-tts', tr('正在下载 Kokoro 自然人声模型（约 115 MiB）…'));
  if ($('installCtcAlign')) $('installCtcAlign').onclick=()=>startDownload('ctc-align', tr('正在下载高精度强制对齐模型（约 91 MiB）…'));
  let previewAudio = null;
  if ($('previewVoice')) $('previewVoice').onclick = () => {
    if (previewAudio) previewAudio.pause();
    const v = $('ttsVoice')?.value || 'af_heart';
    previewAudio = new Audio('/pronounce/story?voice=' + encodeURIComponent(v));
    previewAudio.play().catch(() => {});
  };
  $('environment').onclick = async () => {
    settings.showModal();
    $('hardware').textContent=tr('检测本机环境…');
    await run('environment');
    if (settings.open) transfer();
  };
  settings.onclose=()=>{
    clearTimeout(poll);
    poll=null;
    if ($('editor').open || ($('studio').open && !$('startReview').hidden)) readiness();
  };

  $('configureStudio').onclick = () => $('environment').click();
  $('closeSettings').onclick = () => settings.close();
  $('recheck').onclick = () => run('environment');
  $('bench').onclick = () => run('benchmark');
  form.onchange = () => { $('results').hidden = true; note.textContent = ''; };
  form.onsubmit = e => { e.preventDefault(); run('preferences'); };
})();
