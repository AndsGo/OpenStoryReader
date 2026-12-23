const vocabulary = (() => {
  const dialog=$('words'), list=$('wordList'), voice=new Audio();
  let generation=0, boxes=[], current, review=[], source, cardId=0, entry=null, showSecondary=false;
  const saved=()=>learning.vocabulary();
  function clear() {
    generation++;
    boxes=[];
    $('hotspots').replaceChildren();
    $('wordHint').textContent='';
    $('pageWords').disabled=true;
    $('pageWords').textContent=tr('点读查词');
  }
  async function load(scan=false) {
    clear();
    const id=generation;
    $('wordHint').textContent=scan?tr('正在本机识别英文…'):'';
    try {
      const route=readingPages[page-1][0];
      const res=await fetch(url(book.id,(scan?'scan/':'words/')+route));
      if (!res.ok) throw Error();
      const items=await res.json();
      if (id!==generation) return;
      boxes=items;
      $('hotspots').replaceChildren(...items.map(([word,x,y,w,h])=>{
        const button=document.createElement('button');
        button.setAttribute('aria-label',tr('点读 ')+word);
        Object.assign(button.style,{left:x*100+'%',top:y*100+'%',width:w*100+'%',height:h*100+'%'});
        button.onclick=()=>openCard(word);
        return button;
      }));
      $('wordHint').textContent=items.length ? tr('轻点英文单词听发音，也可以从「点读查词」选词。') :
        scan?tr('未识别到英文，请确认已配置英文 OCR，或手动输入。'):tr('本页未检测到英文文本，可在「点读查词」中识别扫描页或输入单词。');
    } catch {
      if (id===generation) $('wordHint').textContent=tr('无法提取单词，请通过「点读查词」手动输入。');
    } finally {
      if (id===generation) {
        $('pageWords').disabled=false;
        story.ready();
      }
    }
  }
  function stop() {
    cardId++;
    voice.pause();
    voice.removeAttribute('src');
    voice.load();
  }
  function speak() {
    const id=cardId;
    $('voiceError').textContent='';
    voice.src='/pronounce/'+current;
    voice.play().catch(e=>{
      if (id===cardId && e.name!=='AbortError') $('voiceError').textContent=tr('发音失败，请检查本机语音组件后重试。');
    });
  }
  const POS_RE=/^(vt|vi|aux|pron|prep|conj|art|adv|adj|num|int|pl|n|v|a)\.?\s+(.+)$/i;
  function renderSenses(container,text,label='') {
    container.replaceChildren();
    if (label) {
      const head=document.createElement('div');
      head.className='glossLabel';
      head.textContent=label;
      container.append(head);
    }
    const rawLines=text.includes('\n')?text.split('\n'):text.split(/;\s+/);
    const lines=rawLines.map(s=>s.trim()).filter(Boolean);
    const ul=document.createElement('ul');
    ul.className='senseList';
    for (const line of lines) {
      const li=document.createElement('li');
      li.className='senseItem';
      const match=POS_RE.exec(line);
      if (match) {
        const badge=document.createElement('span');
        badge.className='posTag';
        badge.textContent=match[1].toLowerCase()+'.';
        const body=document.createElement('span');
        body.className='senseText';
        body.textContent=match[2];
        li.append(badge,body);
      } else {
        const body=document.createElement('span');
        body.className='senseText';
        body.textContent=line;
        li.append(body);
      }
      ul.append(li);
    }
    container.append(ul);
  }
  function renderGloss(testing=false) {
    const gloss=$('gloss'), sec=$('glossSecondary'), toggle=$('glossToggle'), ipa=$('ipa');
    if (!entry || (!entry.en && !entry.zh)) {
      ipa.hidden=true;
      ipa.textContent='';
      gloss.lang=language;
      gloss.textContent=tr('本地词典暂未收录，可继续听读和收藏。');
      sec.hidden=true;
      toggle.hidden=true;
      return;
    }
    if (entry.ipa) {
      ipa.textContent='/'+entry.ipa+'/';
      ipa.hidden=false;
    } else {
      ipa.textContent='';
      ipa.hidden=true;
    }
    const isEn=language==='en';
    const primary=isEn?(entry.en||entry.zh):(entry.zh||entry.en);
    const primaryLang=isEn?(entry.en?'en':'zh-CN'):(entry.zh?'zh-CN':'en');
    const secondary=isEn?(entry.en&&entry.zh?entry.zh:''):(entry.zh&&entry.en?entry.en:'');
    const secondaryLang=isEn?'zh-CN':'en';
    gloss.lang=primaryLang;
    renderSenses(gloss,primary);
    if (secondary && !testing) {
      sec.lang=secondaryLang;
      renderSenses(sec,secondary,isEn?'中文释义':'English');
      sec.hidden=!showSecondary;
      toggle.textContent=showSecondary
        ?(isEn?tr('收起中文释义'):tr('收起英英释义'))
        :(isEn?tr('显示中文释义'):tr('显示英英释义'));
      toggle.hidden=false;
    } else {
      sec.hidden=true;
      toggle.hidden=true;
    }
  }
  function openCard(word,mode='page') {
    if (!dialog.open) {
      source='page';
      audio.pause();
      dialog.showModal();
    }
    stop();
    const id=cardId, testing=mode==='review';
    current=word.toLowerCase();
    entry=null;
    showSecondary=false;
    list.hidden=true;
    $('card').hidden=false;
    $('wordsHeading').textContent=testing?tr('单词复习 · 剩余 ')+review.length:tr('点读查词');
    $('term').textContent=word;
    $('ipa').hidden=true;
    $('ipa').textContent='';
    $('saveWord').textContent=Object.hasOwn(saved(),current)?tr('移出生词本'):tr('＋ 加入生词本');
    $('saveWord').hidden=testing;
    $('reveal').hidden=!testing;
    $('gloss').hidden=testing;
    $('glossSecondary').hidden=true;
    $('glossToggle').hidden=true;
    $('grade').hidden=true;
    $('gloss').lang=language;
    $('gloss').textContent=tr('正在查词…');
    fetch('/meaning/'+current).then(r=>r.json()).then(data=>{
      if (id!==cardId) return;
      entry=typeof data==='string'?{word:current,ipa:'',en:'',zh:data}:data;
      renderGloss(testing);
    }).catch(()=>{ if (id===cardId) $('gloss').textContent=tr('查词失败，请重试。'); });
    speak();
  }
  function add(label,fn,primary=false) {
    const button=document.createElement('button');
    button.textContent=label;
    if (primary) button.className='primary';
    button.onclick=fn;
    list.append(button);
  }
  function note(text) {
    const p=document.createElement('p');
    p.textContent=text;
    list.append(p);
  }
  function show(mode,done=false) {
    stop();
    source=mode;
    if (book) audio.pause();
    $('card').hidden=true;
    list.hidden=false;
    list.replaceChildren();
    $('wordsHeading').textContent=mode==='page'?tr('本页点读'):tr('我的生词本');
    if (mode==='page') {
      const form=document.createElement('form');
      form.className='controls';
      const input=document.createElement('input');
      input.placeholder=tr('输入英文单词');
      input.setAttribute('aria-label',input.placeholder);
      input.required=true;
      input.maxLength=48;
      input.pattern="[a-zA-Z]+('[a-zA-Z]+)?";
      const submit=document.createElement('button');
      submit.textContent=tr('查词');
      form.append(input,submit);
      form.onsubmit=e=>{ e.preventDefault(); openCard(input.value); };
      list.append(form);
      if (!boxes.length) add(tr('识别扫描页'),()=>{ dialog.close(); load(true); },true);
      for (const word of new Set(boxes.map(b=>b[0]))) add(word,()=>openCard(word));
    } else {
      const all=Object.keys(saved()), pending=all.filter(w=>!saved()[w]);
      note((done?tr('本轮完成 · '):'')+tr('待复习 ')+pending.length+tr(' · 已掌握 ')+(all.length-pending.length));
      if (!all.length) note(tr('轻点绘本中的英文单词，选择「加入生词本」。'));
      if (all.length) add(tr('生词听写'),()=>{ dialog.close(); dictation.open('saved'); });
      if (all.length) add(pending.length?tr('开始复习'):tr('复习全部'),()=>{
        review=pending.length?pending:all;
        openCard(review[0],'review');
      },true);
      for (const word of all) add((saved()[word]?'✓ ':'')+word,()=>openCard(word));
    }
    if (!dialog.open) dialog.showModal();
  }
  function grade(status) {
    learning.mark(current,status);
    review.shift();
    if (review.length) openCard(review[0],'review');
    else show('saved',true);
  }
  $('say').onclick=speak;
  $('reveal').onclick=()=>{
    $('reveal').hidden=true;
    $('grade').hidden=$('gloss').hidden=false;
    renderGloss(false);
  };
  $('glossToggle').onclick=()=>{
    showSecondary=!showSecondary;
    renderGloss(false);
  };
  $('known').onclick=()=>grade('known');
  $('practiceAgain').onclick=()=>grade('new');
  $('saveWord').onclick=()=>{
    const remove=Object.hasOwn(saved(),current);
    learning.mark(current,remove?'remove':'new');
    $('saveWord').textContent=remove?tr('＋ 加入生词本'):tr('✓ 已收藏 · 移除');
  };
  $('notebook').onclick=async()=>{await learning.pull(); show('saved');};
  $('pageWords').onclick=()=>show('page');
  $('returnWords').onclick=()=>show(source);
  $('closeWords').onclick=()=>dialog.close();
  dialog.onclose=stop;
  return {page:()=>load(),clear,tokens:()=>boxes.map(b=>b[0].toLowerCase())};
})();
