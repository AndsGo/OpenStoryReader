// Only curated prompts and vocabulary are shown. Never quote arbitrary PDF text.
const story = (() => {
  const dialog=$('storyDialog'), choices=$('storyChoices'), reply=$('storyReply');
  const modes=Array.from($('storyModes').children);
  const samples=[
    ['Pip sets sail.', 'How does Pip travel?', tr('皮普怎样出发？'), 'By boat|By train|By bike', tr('sets sail 表示扬帆出发。'), tr('如果船帆垂下来，小船会怎样？')],
    ['The wind fills the sail.', 'What fills the sail?', tr('什么让帆鼓起来？'), 'The wind|The rain|The sun', tr('找一找 fills 前面的词。'), tr('看不见风，可以怎样画出它的力量？')],
    ['Pip finds a friend.', 'Who does Pip find?', tr('皮普遇到了谁？'), 'A friend|A teacher|A farmer', tr('找一找 finds 后面的词。'), tr('皮普可以怎样用英语向新朋友打招呼？')],
    ['What can you see? A red train.', 'What color is the train?', tr('火车是什么颜色？'), 'Red|Green|Blue', tr('看看 train 前面的颜色词。'), tr('如果能听到火车，你觉得它听起来像什么？')],
    ['What can you see? A green light.', 'What is green?', tr('什么东西是绿色的？'), 'A light|A train|A tree', tr('看看 green 后面的名词。'), tr('这一页和前一页的问句相同，答案有什么变化？')],
    ['We are home.', 'Where are we now?', tr('我们到哪里了？'), 'Home|At school|At the park', tr('最后一个词告诉你地点。'), tr('你觉得这一趟旅程结束了吗？从哪里看出来？')],
    ['Good night!', 'What do they say at the end?', tr('故事最后说了什么？'), 'Good night!|Good morning!|Hello!', tr('留意表示夜晚的词。'), tr('为什么用这句话结束故事？换一句会怎样？')],
    ['One lamp wakes.', 'How many lamps wake up?', tr('几盏灯醒来了？'), 'One|Two|Three', tr('第一个词是数量。'), tr('灯真的会醒来吗？这里的 wakes 是什么意思？')],
    ['Two lamps glow.', 'What do the two lamps do?', tr('两盏灯在做什么？'), 'Glow|Sleep|Sing', tr('句末的动词表示发光。'), tr('如果再多一盏灯，画面会有什么变化？')],
    ['Three lamps dance.', 'Which action describes the lamps?', tr('作者用哪个动作描写灯？'), 'Dance|Run|Jump', tr('看看句尾的动作词。'), tr('灯光怎样移动才像在跳舞？用手比一比。')],
    ['Four lamps guide us home.', 'How do the lamps help?', tr('灯怎样帮助我们？'), 'Show the way home|Make lunch|Tell a joke', tr('guide 表示引路。'), tr('回想第一盏灯，最后一页有什么不同？')]
  ];
  const groups=[
    ['color',tr('颜色'),'red blue green yellow orange black white pink purple brown gray grey'],
    ['animal',tr('动物'),'dog cat rabbit fox bear lion tiger elephant giraffe mouse monkey zebra horse duck bird fish frog turtle whale penguin panda owl bee butterfly'],
    ['food',tr('食物'),'apple banana bread milk rice cake egg cheese corn carrot sandwich soup pizza fruit honey'],
    ['place',tr('地点'),'school park zoo farm forest beach garden city house home playground library river ocean mountain'],
    ['vehicle',tr('交通工具'),'train car bus boat truck plane bike bicycle ship airplane'],
    ['number',tr('数字'),'one two three four five six seven eight nine ten'],
    ['weather',tr('天气'),'rain snow wind sun fog cloud storm rainbow sunny cloudy cold hot'],
    ['action',tr('动作'),'run jump swim fly play read sing dance walk climb write eat sleep look see help grow find go make ride draw open close watch build'],
    ['thing',tr('事物'),'ball book tree flower leaf water sky moon star light lamp kite chair table door window shoe hat box toy friend family mother father sister brother children boy girl baby schoolbag']
  ];
  const words=new Map();
  for (const [kind,zh,list] of groups) {
    for (const word of list.split(' ')) {
      words.set(word,[kind,zh]);
      if (['animal','thing','vehicle','place'].includes(kind) && !word.endsWith('s') && !['mouse','fish','children','family','baby','leaf','butterfly','city','library','box','fox','beach','water','sky'].includes(word))
        words.set(word+'s',[kind,zh]);
    }
  }
  const prompts=[
    ['What do you notice first?', tr('你第一眼看到了什么？指给同伴看。'), tr('先说一个物品，再描述它的颜色或位置。')],
    ['What changed?', tr('和上一页相比，什么变了？'), tr('比较人物、动作或画面里的数量。也可以说哪里没变。')],
    ['What might happen next?', tr('猜猜接下来会发生什么。'), tr('找一个能支持猜想的细节，再想一种可能。')],
    ['What is the main idea?', tr('这一页最想告诉我们什么？'), tr('用一句话概括，再找一处图文线索支持它。')],
    ['How would you end the story?', tr('你会怎样给这本书收尾？'), tr('想想开头提出的问题或出现的事物。')]
  ];
  let mode=0, step=0, round;
  function rotate(items) {
    const offset=mode===0?page%items.length:1+(page-1)%(items.length-1);
    return items.slice(offset).concat(items.slice(0,offset));
  }
  function phrase(tokens) {
    for (let i=1; i<tokens.length; i++) {
      const noun=tokens[i], detail=tokens[i-1];
      const type=words.get(detail)?.[0];
      if (!['color','number'].includes(type) ||
          !['animal','thing','vehicle','food'].includes(words.get(noun)?.[0])) continue;
      if (type==='number' && detail!=='one' && !noun.endsWith('s') && noun!=='children') continue;
      const alternatives=groups.find(g=>g[0]===type)[2].split(' ').filter(w=>!tokens.includes(w));
      if (alternatives.length<2) continue;
      const pair=detail+' '+noun;
      const question=type==='color'?`What color word comes before “${noun}”?`:`What number comes before “${noun}”?`;
      return {quiz:[question,tr('找到 {}，看看前面描述它的词。',noun),[detail,...alternatives.slice(0,2)].join('|'),
        tr('在原文找这个词组，首字母是 ')+detail[0].toUpperCase()+tr('。')],
        topic:tr('找一找 “{}”。去掉第一个词，会少了什么信息？',pair),
        sentence:`I found the phrase “${pair}”.`};
    }
  }
  function activity(tokens) {
    const text=tokens.join(' ');
    const sample=samples.find(s=>s[0].toLowerCase().match(/[a-z]+/g).join(' ')===text);
    const present=tokens.filter(t=>words.has(t));
    const target=present.find(t=>!['thing','action'].includes(words.get(t)[0])) || present[0];
    if (sample) return {quiz:sample.slice(1,5),topic:sample[5],sentence:sample[0].split('? ').pop()};
    const pair=phrase(tokens);
    if (pair) return pair;
    if (!target) return {topic:page===readingPages.length?tr('回到开头，想想这本书最想告诉我们什么。'):
      page===1?tr('从封面或画面猜一猜，这本书会讲什么？'):tr('选一个细节，想象它不见了，这一页会有什么不同？')};
    for (let i=1; i<tokens.length; i++) {
      const who=tokens[i-1], verb=tokens[i];
      if (!['i','we','they','you'].includes(who) || words.get(verb)?.[0]!=='action') continue;
      const subject=who[0].toUpperCase()+who.slice(1);
      const others=groups.find(g=>g[0]==='action')[2].split(' ').filter(w=>!tokens.includes(w));
      if (others.length<2) break;
      return {quiz:[`Which action follows “${subject}”?`,tr('找出本页跟在 {} 后面的动作词。',subject),
        [verb,...others.slice(0,2)].join('|'),tr('找一找代词后面紧跟的动词。')],
        topic:tr('“{}” 在这里指谁？结合前后页，说说你的依据。',subject),
        sentence:`${subject} can ${verb}.`};
    }
    const [kind,zh]=words.get(target);
    const absent=groups.find(g=>g[0]===kind)[2].split(' ').filter(w=>!tokens.includes(w));
    const quiz=absent.length>=2 ? [`Which ${kind} word is on this page?`,tr('本页识别出的英文中，哪个词表示「{}」？',zh),
      [target,...absent.slice(0,2)].join('|'),tr('对照书页，找首字母为 ')+target[0].toUpperCase()+tr(' 的词。')] : null;
    return {quiz,topic:tr('在书页上找找 “{}”。它和这一页的主要内容有什么关系？',target),
      sentence:`I found the word ${target}.`};
  }
  function button(label,action) {
    const node=document.createElement('button');
    node.textContent=label;
    if (/[a-z]/i.test(label)) node.lang='en';
    node.onclick=()=>action(node);
    choices.append(node);
  }
  function prompt(en,zh,hint) {
    $('storyQuestion').textContent=en;
    $('storyGuide').textContent=zh;
    $('storyHelp').onclick=()=>reply.textContent=hint;
  }
  function quiz() {
    if (step || !round.quiz) {
      const focus=page===1?0:page===readingPages.length?4:page%2?3:1;
      prompt(...prompts[focus]);
      $('storyMore').textContent=tr('聊一聊');
      button(tr('我从图中看出'),()=>reply.textContent=tr('指给同伴看。试着说：I see …，再解释它和这一页的关系。'));
      button(tr('我从文字读到'),()=>reply.textContent=tr('读出支持你想法的那一句。换成自己的话，意思还一样吗？'));
      button(tr('还不确定'),()=>reply.textContent=tr('先指出一个细节。再想想，去掉它会不会影响你理解这一页？'));
      return;
    }
    $('storyMore').textContent=tr('找依据');
    const [en,zh,options,hint]=round.quiz;
    const list=options.split('|');
    prompt(en,zh,hint);
    for (const label of rotate(list)) button(label,node=>{
      for (const b of choices.children) b.setAttribute('aria-pressed',String(b===node));
      const correct=label===list[0];
      reply.textContent=correct?tr('答对了！')+label+tr('。试着在书页上指出你的依据。'):tr('再看看书页。')+hint;
      if (correct) for (const b of choices.children) b.disabled=true;
    });
  }
  function discuss() {
    if (step===0) {
      prompt('What do you think?',round.topic,tr('可以从图里看到的细节或书里的一个词说起。'));
      button(tr('我有一个想法'),()=>{ step=1; draw(); });
      button(tr('换个问题'),()=>{ step=2; draw(); });
    } else {
      const follow=step===1?['What makes you think so?', tr('哪一处图画或文字支持你的想法？'), tr('试试用 I think … because … 说出理由。')]:
        prompts[page===readingPages.length?3:page===1?2:1];
      prompt(...follow);
      button(tr('再聊一轮'),()=>{ step=0; draw(); });
      button(tr('听听同伴的想法'),()=>reply.textContent=tr('轮到同伴说一说。你们的想法哪里相同，哪里不同？'));
    }
  }
  function speak() {
    const sentence=round.sentence || (page===readingPages.length?'I noticed a new detail.':'I can see a picture.');
    if (step) {
      prompt('Now say it your way.', tr('看图说一句新的英文。任选一个开头，自己接下去。'),tr('先说看到的事物，再用 because 加一个理由。'));
      for (const start of ['I see …','I think …','I wonder …']) button(start,()=>{
        reply.textContent=start+tr('　说完后想一想，还能加一个颜色、动作或地点吗？');
      });
      return;
    }
    const parts=sentence.split(' ');
    const built=[];
    prompt('Build the sentence.', tr('依次点词拼句，再大声读一遍。'),tr('参考句 · ')+sentence);
    for (const word of rotate(parts)) button(word,node=>{
      if (word!==parts[built.length]) {
        reply.textContent=tr('再试一次。下一个词以 ')+parts[built.length][0]+tr(' 开头。');
        return;
      }
      node.disabled=true;
      built.push(word);
      reply.textContent=built.join(' ')+(built.length===parts.length?tr('　拼对了！请读一遍。'):' …');
    });
  }
  function draw() {
    choices.replaceChildren();
    reply.textContent='';
    modes.forEach((b,i)=>b.setAttribute('aria-pressed',String(i===mode)));
    $('storyStep').textContent=[tr('观察与理解'),tr('说出你的理由'),tr('开口练习')][mode]+' · '+(mode+1)+' / 3';
    $('storyMore').textContent=mode===1?tr('练习表达'):step?tr('完成本页'):tr('自己说一句');
    [quiz,discuss,speak][mode]();
  }
  function ready() {
    if (!dialog.open) return;
    const loading=$('pageWords').disabled;
    for (const b of [...modes,$('storyHelp'),$('storyMore')]) b.disabled=loading;
    if (loading) {
      choices.replaceChildren();
      $('storyQuestion').textContent='…';
      $('storyGuide').textContent=tr('正在读取本页线索…');
      reply.textContent='';
      return;
    }
    round=activity(vocabulary.tokens());
    draw();
  }
  function refresh() {
    if (!dialog.open) return;
    $('storyPage').textContent=page+' / '+readingPages.length;
    $('storyImage').src=$('page').src;
    $('storyImage').alt=$('page').alt;
    $('storyPrev').disabled=page===1;
    $('storyNext').disabled=page===readingPages.length;
    step=0;
    dialog.scrollTop=0;
    ready();
  }
  function close() {
    if (!dialog.open) return;
    dialog.close();
    $('storyHelp').onclick=null;
    choices.replaceChildren();
    reply.textContent='';
    round=null;
  }
  modes.forEach((b,i)=>b.onclick=()=>{ mode=i; step=0; draw(); });
  $('storyMore').onclick=()=>{
    if (!mode && !step && round.quiz) step=1;
    else if (mode<2) { mode++; step=0; }
    else if (!step) step=1;
    else { close(); return; }
    draw();
  };
  $('openStory').onclick=()=>{
    audio.pause();
    learning.stopLoop();
    mode=0;
    dialog.showModal();
    refresh();
  };
  $('storyPrev').onclick=()=>turn(-1);
  $('storyNext').onclick=()=>turn(1);
  $('exitStory').onclick=close;
  dialog.oncancel=e=>{ e.preventDefault(); close(); };
  document.addEventListener('visibilitychange',()=>{ if (document.hidden && dialog.open) close(); });
  window.addEventListener('pagehide',close);
  return {refresh,ready,close};
})();
