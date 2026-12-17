const dictation = (() => {
  const dialog=$('dictation'), source=$('dictSource'), mode=$('dictMode');
  const choices=$('dictChoices'), typed=$('dictTyped'), feedback=$('dictFeedback');
  const player=new Audio();
  let pool=[], round=[], missed=[], tiles=[], index, word, hinted, answered, request, sound=0;

  let scene, target, retry, boundary;
  const scenic=()=>source.value.startsWith('scene');
  const sentence=()=>scene && !target;
  function shuffle(items) {
    const a=[...items];
    for (let i=a.length-1;i>0;i--) {
      const j=Math.floor(Math.random()*(i+1));
      [a[i],a[j]]=[a[j],a[i]];
    }
    return a;
  }
  function stop() {
    clearInterval(boundary);
    sound++;
    player.pause();
    player.removeAttribute('src');
    player.load();
  }
  function play(rate=1) {
    clearInterval(boundary);
    const id=++sound;
    $('dictError').textContent='';
    player.src=scene?scene.audio:'/pronounce/'+word;
    if (scene?.clip) {
      const {from,to}=scene.clip;
      player.currentTime=from;
      boundary=setInterval(()=>{
        if (!player.seeking && player.currentTime>=to) {
          player.pause();
          clearInterval(boundary);
        }
      },35);
    }
    player.defaultPlaybackRate=player.playbackRate=rate;
    player.play().catch(()=>{
      if (sound!==id) return;
      clearInterval(boundary);
      $('dictError').textContent=tr('请点重听。若仍无声，请检查本地发音组件。');
    });
  }
  player.onended=()=>clearInterval(boundary);
  function panel(id) {
    for (const name of ['dictSetup','dictRound','dictDone']) $(name).hidden=name!==id;
    dialog.classList.toggle('scenic',id==='dictRound' && scenic());
    dialog.scrollTop=0;
  }
  async function prepare() {
    request?.abort();
    request=new AbortController();
    const {signal}=request;
    panel('dictSetup');
    $('dictStart').disabled=true;
    const label=$('dictPool');
    const kind=source.value;
    $('dictTitle').textContent=scenic()?tr('情景听写'):tr('单词听写');
    const advanced=mode.querySelector('[value=sentence]');
    advanced.disabled=advanced.hidden=!scenic();
    if (!scenic() && mode.value==='sentence') mode.value='choose';
    const review=kind==='sceneReview';
    mode.disabled=false;
    if (scenic()) {
      try {
        const {items,missing}=await storyDictation.collect(kind,signal,label);
        if (signal.aborted) return;
        pool=items;
        const empty=review?tr('暂无情景错题。'):tr('找不到可用原句。请换页、启用英文 OCR 或切换到单词听写。');
        label.textContent=(pool.length?tr('可用句子 · ')+pool.length+tr('　每轮最多 10 题'):missing?'':empty)+
          (missing?' · '+tr('原页已变更或不可用 · ')+missing:'');
        mode.disabled=review && !pool.some(item=>item.target);
        if (mode.disabled) mode.value='sentence';
        else if (review) {
          advanced.disabled=advanced.hidden=true;
          if (mode.value==='sentence') mode.value='type';
        }
        $('dictStart').disabled=!pool.length;
      } catch {
        if (!signal.aborted) label.textContent=tr('提取失败，请重新选择练习范围。');
      }
      return;
    }
    if (kind==='saved' || kind==='missed') {
      pool=Object.keys(kind==='saved'?learning.vocabulary():learning.missed());
    } else {
      const words=new Set();
      const pages=kind==='page'?[readingPages[page-1]]:readingPages;
      try {
        for (const [i,[route]] of pages.entries()) {
          label.textContent=tr('正在提取单词 · ')+(i+1)+' / '+pages.length;
          const res=await fetch(url(book.id,'dictation/'+route),{signal});
          if (!res.ok) throw Error();
          for (const w of await res.json()) words.add(w);
        }
      } catch {
        if (!signal.aborted) label.textContent=tr('提取失败，请重新选择练习范围。');
        return;
      }
      if (signal.aborted) return;
      pool=[...words];
    }
    const empty=kind==='saved'?tr('请先在绘本中收藏单词。'):kind==='missed'?tr('目前没有待复习的错词。'):
      tr('没有提取到合适的词。扫描页需要英文 OCR，也可以选择生词本。');
    label.textContent=pool.length?tr('可用单词 · ')+pool.length+tr('　每轮最多 10 题'):empty;
    $('dictStart').disabled=!pool.length;
  }
  function open(kind) {
    audio.pause();
    learning.stopLoop();
    for (const opt of source.options) opt.hidden=opt.disabled=!book && ['page','book','sceneBook','scenePage'].includes(opt.value);
    source.value=kind;
    dialog.showModal();
    prepare();
  }
  function start(words) {
    const offset=scenic() && words.length>10?Math.floor(Math.random()*(words.length-9)):0;
    round=scenic()?storyDictation.questions(words,mode.value==='sentence').slice(offset,offset+10):
      shuffle(words).slice(0,10);
    missed=[];
    index=0;
    panel('dictRound');
    question();
  }
  function option(label,click) {
    const button=document.createElement('button');
    button.textContent=label;
    button.onclick=()=>click(button);
    choices.append(button);
  }
  function build() {
    if (scene) for (const gap of $('sceneLine').querySelectorAll('mark')) {
      gap.textContent=tiles.map(b=>b.textContent).join('')+'·'.repeat(word.length-tiles.length);
    }
    $('dictBuilt').textContent=tiles.map(b=>b.textContent).join('')+'·'.repeat(word.length-tiles.length);
    $('dictUndo').disabled=!tiles.length;
    $('dictCheck').disabled=tiles.length!==word.length;
  }
  function question() {
    scene=scenic()?round[index]:null;
    target=scene?.target;
    retry=false;
    word=scene?(target || scene.s.text):round[index];
    $('sceneView').hidden=!scene;
    $('sceneLine').hidden=true;
    $('dictPlay').textContent=scene?tr('听原句'):tr('▶ 重听');
    $('dictHint').textContent=sentence()?tr('首词提示'):tr('首字母提示');
    typed.placeholder=sentence()?tr('输入听到的句子'):tr('输入听到的单词');
    typed.setAttribute('aria-label',typed.placeholder);
    typed.maxLength=sentence()?320:64;
    if (scene) storyDictation.show(scene,target);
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
    $('dictBuilt').hidden=!spell || !!scene;
    typed.hidden=choose || spell;
    $('dictCheck').hidden=choose;
    $('dictCheck').disabled=true;
    if (choose) {
      const candidates=scene?pool.flatMap(item=>item.s.targets):pool;
      const others=new Set([...shuffle(candidates),'train','light','book','green','sun','fish']);
      others.delete(word);
      for (const w of shuffle([word,...[...others].slice(0,3)])) option(w,()=>check(w));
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
    } else typed.focus();
    dialog.scrollTop=0;
    play();
  }
  function check(answer) {
    if (answered) return;
    const difference=sentence()?storyDictation.compare(answer,word):'';
    const correct=sentence()?!difference:answer===word;
    const row=scene && [scene.id,scene.route,scene.n,scene.s.key,target];
    if (scene && !correct && answer && !retry) {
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
    if (result!=='correct') missed.push(scene || word);
    if (scene) {
      if (!retry) learning.logScene(row,result);
      storyDictation.show(scene,target,true);
      play();
    } else learning.logDictation(word,result);
    $('dictInput').hidden=$('dictHint').hidden=$('dictSkip').hidden=true;
    feedback.dataset.miss=String(!correct);
    feedback.textContent=(correct?(hinted?tr('借助提示答对了'):tr('答对了')):sentence()?tr('正确原句'):tr('正确拼写'))+' · '+word+
      (difference && answer?'\n'+difference:'')+
      (!correct && answer?'\n'+tr('你的拼写')+' · '+answer:'');
    typed.value='';
    if (scene && !correct && answer && difference) {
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
    $('dictScore').textContent=tr('独立答对')+' · '+(round.length-missed.length)+' / '+round.length+
      '\n'+tr('需要复习')+' · '+missed.length;
    $('dictList').textContent=missed.map(item=>scenic()?(item.target || item.s.text):item).join(' · ');
    $('dictRetry').hidden=!missed.length;
  }
  $('openDictation').onclick=async()=>{
    await learning.pull();
    if (!book && !document.querySelector('dialog[open]')) open(learning.scenes().length?'sceneReview':Object.keys(learning.missed()).length?'missed':'saved');
  };
  $('sceneOpen').onclick=()=>open('scenePage');
  $('bookDictation').onclick=()=>open('book');
  source.onchange=prepare;
  $('dictStart').onclick=()=>start(pool);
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
    typed.value=feedback.textContent=$('dictList').textContent=$('dictBuilt').textContent='';
    choices.replaceChildren();
    pool=round=missed=tiles=[];
    $('sceneImage').onerror=null;
    $('sceneImage').removeAttribute('src');
    $('sceneLine').replaceChildren();
    scene=word=null;
  };
  return {open};
})();
