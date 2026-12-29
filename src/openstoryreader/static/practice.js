const practice = (() => {
  const dialog=$('practiceDialog'), original=new Audio(), mine=new Audio();
  const record=$('record'), status=$('practiceStatus');
  let session=0, take=0, recorder, acquiring, clip, clock, monitor, boundary, allowed=false;
  let start, end, playing, comparing=false, pending=false;
  const message=text=>status.textContent=text;

  function controls() {
    const busy=pending || !!recorder;
    record.disabled=pending || !allowed || recorder?.state==='inactive';
    record.textContent=recorder?tr('停止录音'):clip?tr('重新录音'):tr('开始录音');
    record.dataset.live=status.dataset.live=String(!!recorder);
    $('reference').disabled=busy || start==null;
    $('replay').disabled=!clip || busy;
    $('compare').disabled=!clip || busy || start==null;
    $('erase').disabled=!clip || busy;
    $('finishPractice').disabled=busy;
    $('reference').textContent=playing===original?tr('停止播放'):tr('听原音');
    $('replay').textContent=playing===mine?tr('停止播放'):tr('听自己');
  }
  function silence() {
    clearInterval(boundary);
    playing=null;
    comparing=false;
    original.pause();
    mine.pause();
  }
  function release() {
    clearInterval(clock);
    acquiring?.getTracks().forEach(t=>t.stop());
    acquiring=null;
    if (recorder) {
      const active=recorder;
      recorder=null;
      if (active.state!=='inactive') active.stop();
      active.stream.getTracks().forEach(t=>t.stop());
    }
  }
  function erase() {
    take++;
    pending=false;
    silence();
    release();
    mine.removeAttribute('src');
    mine.load();
    if (clip) URL.revokeObjectURL(clip);
    clip=null;
    controls();
  }
  function close() {
    if (!dialog.open) return;
    session++;
    clearInterval(monitor);
    erase();
    original.removeAttribute('src');
    original.load();
    dialog.close();
  }
  function play(player,compare=false) {
    const stopping=playing===player && !compare;
    silence();
    if (stopping) {
      message(tr('播放已停止。'));
      controls();
      return;
    }
    playing=player;
    comparing=compare;
    const ref=player===original;
    const position=ref?start:0;
    player.currentTime=position;
    // Some mobile browsers defer seeking until the MP3 metadata is available.
    player.onloadedmetadata=()=>{
      if (playing===player && ref && player.currentTime<position) player.currentTime=position;
    };
    player.playbackRate=ref?audio.playbackRate:1;
    message(ref?tr('正在听本页配套朗读…'):tr('正在听自己的录音…'));
    controls();
    if (ref && end!==undefined) boundary=setInterval(()=>{
      if (!original.seeking && original.currentTime>=end) complete(original);
    },20);
    player.play().catch(e=>{
      if (player!==playing || e.name==='AbortError') return;
      silence();
      controls();
      message(tr('播放失败，请重试或单独点「听自己」。'));
    });
  }
  function complete(player) {
    if (player!==playing) return;
    const next=comparing;
    silence();
    if (next) play(mine);
    else { controls(); message(tr('播放结束，可以再听或继续练习。')); }
  }
  original.onended=()=>complete(original);
  mine.onended=()=>complete(mine);
  $('reference').onclick=()=>play(original);
  $('replay').onclick=()=>play(mine);
  $('compare').onclick=()=>play(original,true);
  $('erase').onclick=()=>{ erase(); message(tr('已清除这段录音。')); };

  async function check(id) {
    let ok=false;
    try { ok=await permissions.recording(); } catch {}
    if (session!==id) return false;
    allowed=ok;
    if (!ok && (pending || recorder || clip)) {
      erase();
      message(tr('无法确认录音许可，已清除本页录音。'));
    }
    $('recordHint').textContent=ok?(location.protocol==='https:'?tr('HTTPS 已连接。'):'')+tr('点击开始才使用麦克风。'):tr('录音关闭或无法验证。家长可在「设备与录音」中开启。');
    controls();
    return ok;
  }
  function refresh() {
    if (!dialog.open) return;
    const id=++session;
    clearInterval(monitor);
    allowed=false;
    start=book.hasAudio?readingPages[page-1][1]:null;
    end=book.hasAudio?Math.min(readingPages.slice(page).find(([,t])=>t!=null)?.[1] ?? Infinity, readingPages[page-1][2] ?? Infinity):undefined;
    if (end===Infinity) end=undefined;
    erase();
    original.removeAttribute('src');
    original.load();
    if (start!=null) original.src=audio.src;
    $('practiceTitle').textContent=tr('跟读 · 第 ')+page+' / '+readingPages.length+tr(' 页');
    $('practiceImage').src=$('page').src;
    $('practiceImage').alt=$('page').alt;
    $('practiceCount').textContent=tr('已练 ')+learning.practiceCount()+tr(' 次');
    $('practicePrev').disabled=page===1;
    $('practiceNext').disabled=page===readingPages.length;
    const canNextBook = page===readingPages.length && typeof groupNav!=='undefined' && groupNav.hasNext();
    $('practiceNextBook').hidden = !canNextBook;
    if (canNextBook) $('practiceNextBook').textContent = tr('完成本页并跟读下一本：') + groupNav.nextTitle() + ' →';
    message(start==null?tr('本页没有独立朗读，可看图自主朗读。'):tr('先听本页朗读，再试着读一遍。')+(book.audioSource==='synthetic'||book.syntheticPages?.length?tr('本书含合成朗读。'):''));
    if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      $('recordHint').textContent=!window.isSecureContext
        ? tr('手机和平板录音请用受信任的 HTTPS 家庭地址。普通 HTTP 仍可听读和记次。')
        : tr('当前浏览器不支持录音，请用系统浏览器打开并检查麦克风权限。');
      return;
    }
    $('recordHint').textContent=tr('检查家长许可…');
    check(id);
    monitor=setInterval(()=>{ if (pending || recorder || clip) check(id); },3000);
  }
  record.onclick=async()=>{
    if (recorder) {
      if (recorder.state==='inactive') return;
      recorder.stop();
      recorder.stream.getTracks().forEach(t=>t.stop());
      clearInterval(clock);
      controls();
      return;
    }
    silence();
    pending=true;
    const id=++take;
    controls();
    message(tr('请在浏览器中允许使用麦克风，或退出跟读取消。'));
    if (!await check(session) || id!==take) return;
    let stream;
    try {
      stream=await navigator.mediaDevices.getUserMedia({audio:true});
      if (id!==take || document.hidden) {
        stream.getTracks().forEach(t=>t.stop());
        return;
      }
      acquiring=stream;
      if (!await check(session) || id!==take) {
        stream.getTracks().forEach(t=>t.stop());
        return;
      }
      acquiring=null;
      const active=new MediaRecorder(stream);
      const chunks=[];
      active.ondataavailable=e=>{ if (id===take && e.data.size) chunks.push(e.data); };
      active.onerror=()=>{
        if (id!==take) return;
        erase();
        message(tr('录音中断，请检查麦克风。'));
      };
      active.onstop=()=>{
        if (id!==take) return;
        release();
        if (chunks.length) {
          clip=URL.createObjectURL(new Blob(chunks,{type:chunks[0].type}));
          mine.src=clip;
        }
        controls();
        message(clip?tr('录音完成，可回放或对比。'):tr('没有录到声音，请重试。'));
      };
      active.start();
      if (clip) URL.revokeObjectURL(clip);
      mine.removeAttribute('src');
      mine.load();
      clip=null;
      pending=false;
      recorder=active;
      controls();
      const began=performance.now();
      message(tr('● 正在录音 · 0 秒'));
      clock=setInterval(()=>{
        const seconds=Math.floor((performance.now()-began)/1000);
        if (seconds>=120) record.click();
        else message(tr('● 正在录音 · ')+seconds+tr(' 秒'));
      },250);
    } catch {
      stream?.getTracks().forEach(t=>t.stop());
      if (id!==take) return;
      pending=false;
      controls();
      message(tr('无法录音，请检查麦克风权限。也可直接朗读后点完成。'));
    }
  };
  $('openPractice').onclick=()=>{
    audio.pause();
    learning.stopLoop();
    dialog.showModal();
    refresh();
  };
  $('practicePrev').onclick=()=>turn(-1);
  $('practiceNext').onclick=()=>turn(1);
  $('finishPractice').onclick=()=>{
    learning.logPractice();
    close();
    $('status').textContent=tr('第 ')+page+tr(' 页练习已记入阅读统计。');
  };
  $('practiceNextBook').onclick=()=>{
    learning.logPractice();
    groupNav.nextPractice();
  };
  $('exitPractice').onclick=close;
  dialog.oncancel=e=>{ e.preventDefault(); close(); };
  document.addEventListener('visibilitychange',()=>{ if (document.hidden && dialog.open) close(); });
  window.addEventListener('pagehide',close);
  return {close,refresh};
})();
