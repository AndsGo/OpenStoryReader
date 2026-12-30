const dictation = (() => {
  const dialog=$('dictation'), source=$('dictSource'), mode=$('dictMode');
  const choices=$('dictChoices'), typed=$('dictTyped'), feedback=$('dictFeedback');
  const player=new Audio();
  let pool=[], round=[], missed=[], tiles=[], index, word, hinted, answered, request, sound=0;
  let usedBooks=new Set(), roundNumber=0;

  let scene, target, retry, boundary, playLabel = '', sliceUrl = null;
  function clearSlice() {
    if (sliceUrl) { URL.revokeObjectURL(sliceUrl); sliceUrl = null; }
  }
  const isolated=document.createElement('button');
  isolated.className='subtleBtn';
  isolated.textContent=tr('单词合成音');
  isolated.title=tr('仅在需要单独听拼读时使用合成发音');
  isolated.onclick=()=>play(1,true);
  $('dictHint').after(isolated);
  const sentence=()=>scene && !target;
  function shuffle(items) {
    const a=[...items];
    for (let i=a.length-1;i>0;i--) {
      const j=Math.floor(Math.random()*(i+1));
      [a[i],a[j]]=[a[j],a[i]];
    }
    return a;
  }
  function setPlaying(on, rate=1, single=false) {
    $('dictPlay').classList.toggle('playing', on && !single && rate >= 1);
    $('dictSlow').classList.toggle('playing', on && !single && rate < 1);
    isolated.classList.toggle('playing', on && single);
    if (!on && playLabel) $('dictPlay').textContent = playLabel;
    else if (on && !single && rate >= 1) setIconLabel($('dictPlay'), 'volume', tr('播放中…'));
  }
  function stop() {
    clearInterval(boundary);
    sound++;
    setPlaying(false);
    player.pause();
    player.removeAttribute('src');
    player.load();
    clearSlice();
  }
  async function play(rate=1,single=false) {
    clearInterval(boundary);
    const id=++sound;
    $('dictError').textContent='';
    setPlaying(false);
    player.pause();
    const item=single?null:scene;
    let clip;
    if (item?.clip) {
      $('dictError').textContent=tr('正在定位原音…');
      clip=await storyDictation.original(item);
      if (sound!==id) return;
      $('dictError').textContent='';
      const pageAudio=clip===item.clip && !item.s.whole;
      playLabel=pageAudio?tr('听本页'):tr('听原句');
      $('dictPlay').textContent=playLabel;
      const label=item.synthetic?tr('合成朗读'):pageAudio?tr('整页原音'):tr('原句录音');
      $('sceneInfo').textContent=[item.id,tr('第 {} 页',item.number),tr('第 {} 句',item.n+1),label,
        item.matched?tr('匹配页'):''].filter(Boolean).join(' · ');
    } else if (!single) {
      playLabel=tr('听原句');
      $('dictPlay').textContent=playLabel;
    }
    const src=item?item.audio:'/pronounce/'+word;
    let sliced=null;
    if (clip && typeof audioClips!=='undefined') {
      try { sliced=await audioClips.slice(src, clip.from, clip.to); }
      catch {}
      if (sound!==id) { if (sliced) URL.revokeObjectURL(sliced); return; }
    }
    if (sliced) {
      clearSlice();
      sliceUrl=sliced;
      player.src=sliced;
      player.currentTime=0;
    } else {
      clearSlice();
      if (player.getAttribute('src')!==src) {
        player.src=src;
        if (clip && player.readyState < 1) {
          await new Promise(res => {
            const done = () => { player.removeEventListener('loadedmetadata', done); player.removeEventListener('error', done); res(); };
            player.addEventListener('loadedmetadata', done);
            player.addEventListener('error', done);
          });
          if (sound!==id) return;
        }
      }
      player.currentTime=clip?.from??0;
      if (clip) {
        const {to}=clip;
        boundary=setInterval(()=>{
          if (!player.seeking && player.currentTime>=to) {
            player.pause();
            clearInterval(boundary);
            setPlaying(false);
          }
        },35);
      }
    }
    player.defaultPlaybackRate=player.playbackRate=rate;
    setPlaying(true, rate, single);
    player.play().catch(()=>{
      if (sound!==id) return;
      clearInterval(boundary);
      setPlaying(false);
      $('dictError').textContent=tr('请点重听。若仍无声，请检查本地发音组件。');
    });
  }
  player.onended=()=>{ clearInterval(boundary); setPlaying(false); };
  function panel(id) {
    for (const name of ['dictSetup','dictRound','dictDone']) $(name).hidden=name!==id;
    dialog.classList.toggle('scenic',id==='dictRound');
    dialog.scrollTop=0;
  }
  function updateModeHint() {
    const hints = {
      choose: tr('听原音，从 4 个单词中选出插图里被遮住的词。'),
      tiles: tr('听原音，按顺序点击打乱的字母拼出单词。'),
      type: tr('听原音，用键盘完整拼写出被遮住的单词。'),
      sentence: tr('隐藏整句文字，听原音输入完整英文句子。'),
    };
    if ($('dictModeHint')) $('dictModeHint').textContent = hints[mode.value] || '';
  }
  function updateAudioNote(items) {
    const note = $('dictAudioNote');
    if (!note) return;
    if (!items.length) { note.hidden = true; return; }
    const origCount = items.filter(i => !i.synthetic).length;
    const synthCount = items.length - origCount;
    note.hidden = false;
    if (synthCount === 0) {
      setIconLabel(note, 'headphones', tr('本轮全部使用绘本原版朗读'));
      note.dataset.kind = 'orig';
    } else if (origCount > 0) {
      setIconLabel(note, 'headphones', tr('优先使用绘本原声（{} 题暂无时间点，将用合成音）', synthCount));
      note.dataset.kind = 'mixed';
    } else {
      setIconLabel(note, 'wave', tr('当前范围暂无翻页时间点，将使用合成朗读（可在「⋯ → 智能对齐」添加）'));
      note.dataset.kind = 'synth';
    }
  }
  async function prepare() {
    request?.abort();
    request=new AbortController();
    const {signal}=request;
    panel('dictSetup');
    $('dictStart').disabled=true;
    if ($('dictAudioNote')) $('dictAudioNote').hidden=true;
    updateModeHint();
    const label=$('dictPool');
    const kind=source.value;
    const fixed=kind==='review' || kind==='saved';
    const advanced=mode.querySelector('[value=sentence]');
    mode.disabled=true;
    try {
      const {items,missing,sampledIds}=await storyDictation.collect(kind,signal,label,kind==='group'?usedBooks:null);
      if (signal.aborted) return;
      if (kind==='group' && sampledIds?.length) for (const id of sampledIds) usedBooks.add(id);
      pool=items;
      const empty=kind==='review'?tr('暂无错题。'):kind==='saved'?tr('请先在绘本中收藏单词。'):
        kind==='group'?tr('当前分组暂无可听写内容。'):tr('没有可用原句，请换页或选择整本绘本。');
      const status=items.length?tr('本轮可练习 · ')+items.length+tr('　每轮最多 10 题'):missing?'':empty;
      label.textContent=[status,missing?tr('未匹配原图，已保留 · ')+missing:''].filter(Boolean).join(' · ');
      const fullOnly=fixed && items.length && items.every(item=>!item.target);
      advanced.hidden=advanced.disabled=!!(fixed && !fullOnly);
      if (fullOnly) mode.value='sentence';
      else if (fixed && mode.value==='sentence') mode.value='type';
      mode.disabled=!!fullOnly;
      updateModeHint();
      updateAudioNote(items);
      $('dictStart').disabled=!items.length;
      if (items.length && !$('dictSetup').hidden) $('dictStart').focus({preventScroll:true});
    } catch {
      if (!signal.aborted) label.textContent=tr('提取失败，请重新选择练习范围。');
    }
  }
  function updateGroupOption() {
    const opt=source.querySelector('[value=group]');
    if (!opt) return;
    const list=typeof visibleBooks!=='undefined'?visibleBooks:[];
    opt.hidden=opt.disabled=!list.length;
    if (!list.length) return;
    const levelSel=$('level');
    const levelVal=levelSel?.value;
    const levelText=levelSel?.selectedOptions?.[0]?.textContent?.trim();
    opt.textContent=levelVal && levelText
      ? tr('当前级别（{} · {} 本）', levelText, list.length)
      : tr('当前书架（共 {} 本）', list.length);
  }
  function open(kind) {
    audio.pause();
    learning.stopLoop();
    usedBooks=new Set();
    roundNumber=0;
    updateGroupOption();
    for (const opt of source.options) {
      if (opt.value!=='group') opt.hidden=opt.disabled=!book && ['page','book'].includes(opt.value);
    }
    source.value=kind;
    dialog.showModal();
    prepare();
  }
  function start(words) {
    const offset=words.length>10?Math.floor(Math.random()*(words.length-9)):0;
    round=storyDictation.questions(words,mode.value==='sentence').slice(offset,offset+10);
    missed=[];
    index=0;
    panel('dictRound');
    question();
  }
  function option(label,click,keyHint='') {
    const button=document.createElement('button');
    button.textContent=label;
    if (keyHint) button.dataset.key=keyHint;
    button.onclick=()=>click(button);
    choices.append(button);
  }
  function build() {
    for (const gap of $('sceneLine').querySelectorAll('mark')) {
      gap.textContent=tiles.map(b=>b.textContent).join('')+'·'.repeat(word.length-tiles.length);
    }
    $('dictUndo').disabled=!tiles.length;
    $('dictCheck').disabled=tiles.length!==word.length;
  }
  function question() {
    scene=round[index];
    target=scene.target;
    retry=false;
    word=target || scene.s.text;
    isolated.hidden=!target;
    $('sceneView').hidden=false;
    $('dictPlay').textContent=playLabel=tr('听原句');
    $('dictHint').textContent=sentence()?tr('首词提示'):tr('首字母提示');
    typed.placeholder=sentence()?tr('输入听到的句子'):tr('输入听到的单词');
    typed.setAttribute('aria-label',typed.placeholder);
    typed.maxLength=sentence()?320:64;
    storyDictation.show(scene,target);
    hinted=answered=false;
    tiles=[];
    typed.value='';
    feedback.textContent='';
    feedback.dataset.miss='false';
    $('dictPrompt').textContent=sentence()?tr('进阶 · 整句听写'):mode.selectedOptions[0].textContent;
    $('dictNumber').textContent=(index+1)+' / '+round.length;
    $('dictProgress').max=round.length;
    $('dictProgress').value=index;
    $('dictNext').hidden=true;
    $('dictInput').hidden=$('dictSkip').hidden=$('dictHint').hidden=false;
    const choose=!sentence() && mode.value==='choose', spell=!sentence() && mode.value==='tiles';
    choices.replaceChildren();
    choices.classList.toggle('options',choose);
    $('dictUndo').hidden=!spell;
    typed.hidden=choose || spell;
    $('dictCheck').hidden=choose;
    $('dictCheck').disabled=true;
    if (choose) {
      const candidates=pool.flatMap(item=>item.s.targets);
      const others=new Set([...shuffle(candidates),'train','light','book','green','sun','fish']);
      others.delete(word);
      for (const [i, w] of shuffle([word,...[...others].slice(0,3)]).entries()) option(w,()=>check(w),String(i+1));
    } else if (spell) {
      const letters=shuffle(word);
      if (letters.join('')===word) {
        const other=letters.findIndex(c=>c!==word[0]);
        if (other>0) [letters[0],letters[other]]=[letters[other],letters[0]];
      }
      for (const letter of letters) option(letter,button=>{
        button.disabled=true;
        tiles.push(button);
        build();
      });
      build();
    }
    dialog.scrollTop=0;
    const image=$('sceneImage');
    $('sceneTasks').hidden=false;
    $('dictRound').dataset.loading='true';
    $('sceneTasks').inert=true;
    $('dictError').textContent='';
    image.onerror=()=>{
      delete $('dictRound').dataset.loading;
      $('sceneTasks').inert=false;
      stop();
      panel('dictSetup');
      $('dictPool').textContent=tr('图片加载失败，请换一页。');
    };
    image.onload=()=>{
      image.style.visibility='visible';
      delete $('dictRound').dataset.loading;
      $('sceneTasks').inert=false;
      if (!typed.hidden) typed.focus({preventScroll:true});
      else if (!sentence() && mode.value==='choose') choices.firstElementChild?.focus({preventScroll:true});
      else $('dictPlay').focus({preventScroll:true});
      play();
    };
    image.src=url(scene.id,scene.route);
  }
  function check(answer) {
    if (answered || $('sceneTasks').hidden || $('dictRound').dataset.loading) return;
    const difference=sentence()?storyDictation.compare(answer,word):'';
    const correct=sentence()?!difference:answer===word;
    const row=[scene.id,scene.route,scene.n,scene.s.key,target];
    if (!correct && answer && !retry) {
      learning.logScene(row,'missed');
      retry=hinted=true;
      feedback.dataset.miss='true';
      feedback.textContent=difference || tr('再听一次，看看图中的线索。');
      play(.8);
      if (!typed.hidden) typed.select();
      return;
    }
    answered=true;
    const result=!correct?'missed':hinted?'hint':'correct';
    if (result!=='correct') missed.push(scene);
    if (!retry) learning.logScene(row,result);
    if (result==='correct' && target && Object.hasOwn(learning.missed(),target)) learning.logDictation(target,'correct');
    storyDictation.show(scene,target,true);
    play();
    $('dictInput').hidden=$('dictHint').hidden=$('dictSkip').hidden=true;
    feedback.dataset.miss=String(!correct);
    feedback.textContent=(correct?(hinted?tr('借助提示答对了'):tr('答对了')):sentence()?tr('正确原句'):tr('正确拼写'))+' · '+word+
      (difference && answer?'\n'+difference:'')+
      (!correct && answer?'\n'+tr('你的拼写')+' · '+answer:'');
    typed.value='';
    if (!correct && answer && difference) {
      const entered=storyDictation.words(answer);
      const expected=storyDictation.words(word);
      const details=document.createElement('span');
      details.lang='en';
      expected.forEach((w,i)=>{
        const tag=document.createElement(w===entered[i]?'span':'mark');
        tag.textContent=w;
        details.append(tag,' ');
      });
      if (entered.length>expected.length) {
        const extra=document.createElement('del');
        extra.textContent=entered.slice(expected.length).join(' ');
        details.append(extra);
      }
      feedback.append('\n',details);
    }
    $('dictProgress').value=index+1;
    $('dictNext').textContent=index+1===round.length?tr('查看成绩'):tr('下一题');
    $('dictNext').hidden=false;
    $('dictNext').focus();
  }
  function next() {
    stop();
    feedback.textContent='';
    if (++index<round.length) return question();
    panel('dictDone');
    const okCount = round.length - missed.length;
    if ($('dictDoneBadge')) {
      const [badgeIcon, badgeText] = okCount === round.length
        ? ['award', tr('全部独立答对！')]
        : okCount > 0 ? ['sparkles', tr('本轮完成')] : ['retry', tr('再听一遍试试')];
      setIconLabel($('dictDoneBadge'), badgeIcon, badgeText);
    }
    const groupInfo = source.value==='group' && typeof visibleBooks!=='undefined' && visibleBooks.length
      ? '\n'+tr('第 {} 轮 · 已抽练 {} / {} 本绘本', roundNumber, Math.min(usedBooks.size, visibleBooks.length), visibleBooks.length)
      : '';
    $('dictScore').textContent=tr('独立答对')+' · '+okCount+' / '+round.length+
      '\n'+tr('需要复习')+' · '+missed.length+groupInfo;
    $('dictList').textContent=missed.map(item=>item.target || item.s.text).join(' · ');
    $('dictRetry').hidden=!missed.length;
    if ($('dictNextRound')) {
      $('dictNextRound').hidden=source.value!=='group' || !(typeof visibleBooks!=='undefined' && visibleBooks.length);
      $('dictNextRound').disabled=false;
      $('dictNextRound').textContent=tr('继续下一轮');
    }
    const nextAction = !$('dictNextRound')?.hidden ? $('dictNextRound') : !$('dictRetry').hidden ? $('dictRetry') : $('dictReset');
    nextAction?.focus({preventScroll:true});
  }
  $('openDictation').onclick=async()=>{
    await learning.pull();
    if (!book && !document.querySelector('dialog[open]')) {
      const hasReview=learning.scenes().length || Object.keys(learning.missed()).length;
      const hasGroup=typeof visibleBooks!=='undefined' && visibleBooks.length>0;
      open(hasReview?'review':hasGroup?'group':'saved');
    }
  };
  $('bookDictation').onclick=()=>open('page');
  source.onchange=()=>{ usedBooks=new Set(); roundNumber=0; prepare(); };
  mode.onchange=updateModeHint;
  $('dictStart').onclick=()=>{ roundNumber++; start(pool); };
  $('dictNextRound').onclick=async()=>{
    const btn=$('dictNextRound');
    btn.disabled=true;
    btn.textContent=tr('正在准备下一轮…');
    request?.abort();
    request=new AbortController();
    const {signal}=request;
    try {
      const {items,sampledIds}=await storyDictation.collect('group',signal,$('dictScore'),usedBooks);
      if (signal.aborted) return;
      if (sampledIds?.length) for (const id of sampledIds) usedBooks.add(id);
      if (!items.length) {
        btn.textContent=tr('当前分组暂无可听写内容。');
        return;
      }
      pool=items;
      roundNumber++;
      start(pool);
    } catch {
      if (!signal.aborted) {
        btn.disabled=false;
        btn.textContent=tr('继续下一轮');
      }
    }
  };
  $('dictPlay').onclick=()=>play();
  $('dictSlow').onclick=()=>play(.75);
  $('dictHint').onclick=()=>{
    hinted=true;
    feedback.textContent=sentence()?tr('首词提示')+' · '+storyDictation.words(word)[0]:tr('首字母提示')+' · '+word[0];
  };
  $('dictUndo').onclick=()=>{ tiles.pop().disabled=false; build(); };
  typed.oninput=()=>{ $('dictCheck').disabled=!typed.value.trim(); };
  typed.onkeydown=e=>{
    if (e.key==='Enter' && !e.isComposing && !e.repeat) {
      e.preventDefault();
      $('dictCheck').click();
    }
  };
  $('dictCheck').onclick=()=>check(!sentence() && mode.value==='tiles'?tiles.map(b=>b.textContent).join(''):
    typed.value.trim().toLowerCase().replaceAll('’',"'"));
  $('dictSkip').onclick=()=>check('');
  $('dictNext').onclick=next;
  $('dictRetry').onclick=()=>start(missed);
  $('dictReset').onclick=prepare;
  $('dictClose').onclick=()=>dialog.close();
  dialog.addEventListener('keydown', e => {
    if ($('dictRound').hidden) return;
    if (e.key === 'F2' || (e.ctrlKey && e.code === 'Space')) {
      e.preventDefault();
      play();
      return;
    }
    if (e.altKey && !e.ctrlKey && !e.metaKey) {
      const k = e.key.toLowerCase();
      if (k === 's') { e.preventDefault(); play(.75); return; }
      if (k === 'h' && !$('dictHint').hidden) { e.preventDefault(); $('dictHint').click(); return; }
    }
    if (e.target.matches('input, select, textarea') || e.ctrlKey || e.metaKey || e.altKey) return;
    const key = e.key.toLowerCase();
    if (key === 'r' || (e.key === ' ' && !e.target.matches('button'))) {
      e.preventDefault();
      play();
      return;
    }
    if (key === 's') { e.preventDefault(); play(.75); return; }
    if (key === 'h' && !$('dictHint').hidden) { e.preventDefault(); $('dictHint').click(); return; }
    if (key === 'k' && !$('dictSkip').hidden) { e.preventDefault(); $('dictSkip').click(); return; }
    if (!answered && !$('sceneTasks').hidden && !$('dictRound').dataset.loading) {
      const choose = !sentence() && mode.value === 'choose';
      const spell = !sentence() && mode.value === 'tiles';
      if (choose && /^[1-4]$/.test(e.key)) {
        const btn = choices.children[Number(e.key) - 1];
        if (btn) { e.preventDefault(); btn.click(); }
      } else if (choose && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) {
        const opts = [...choices.children];
        const cur = opts.indexOf(document.activeElement);
        if (opts.length) {
          e.preventDefault();
          const nxt = cur < 0 ? 0 : (cur + (e.key === 'ArrowRight' ? 1 : -1) + opts.length) % opts.length;
          opts[nxt].focus();
        }
      } else if (spell && /^[a-z']$/i.test(e.key)) {
        const btn = [...choices.children].find(b => !b.disabled && b.textContent.toLowerCase() === key);
        if (btn) { e.preventDefault(); btn.click(); }
      } else if (spell && e.key === 'Backspace' && !$('dictUndo').disabled) {
        e.preventDefault();
        $('dictUndo').click();
      } else if (spell && e.key === 'Enter' && !$('dictCheck').disabled && !e.target.closest('#dictPlay,#dictSlow,#dictHint,#dictSkip,#dictUndo')) {
        e.preventDefault();
        $('dictCheck').click();
      }
    } else if (answered && e.key === 'Enter' && !$('dictNext').hidden && !e.target.matches('button')) {
      e.preventDefault();
      $('dictNext').click();
    }
  });
  document.addEventListener('visibilitychange',()=>{
    if (document.hidden && dialog.open) {
      stop();
      typed.value='';
      if (!typed.hidden) $('dictCheck').disabled=true;
      if (answered) feedback.textContent=feedback.textContent.split('\n')[0];
    }
  });
  dialog.onclose=()=>{
    request?.abort();
    stop();
    delete $('dictRound').dataset.loading;
    $('sceneTasks').inert=false;
    typed.value=feedback.textContent=$('dictList').textContent='';
    choices.replaceChildren();
    pool=round=missed=tiles=[];
    $('sceneImage').onload=$('sceneImage').onerror=null;
    $('sceneImage').removeAttribute('src');
    $('sceneLine').replaceChildren();
    scene=word=null;
  };
  return {open};
})();
