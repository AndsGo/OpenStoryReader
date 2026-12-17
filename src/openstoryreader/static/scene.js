const storyDictation = (() => {
  async function get(id,path,signal) {
    const res=await fetch(url(id,path),{signal});
    if (!res.ok) throw Error();
    return res.json();
  }
  async function collect(kind,signal,label) {
    const review=kind==='sceneReview', items=[];
    const rows=review?learning.scenes():readingPages.map(([route])=>[book.id,route]);
    const pages=new Map(), cache=new Map();
    let missing=0;
    for (const [i,[id,route,n,key,target]] of rows.entries()) {
      if (kind==='scenePage' && i!==page-1) continue;
      label.textContent=tr('正在提取单词 · ')+(i+1)+' / '+rows.length;
      const info=catalog.find(b=>b.id===id);
      if (!info) { missing++; continue; }
      try {
        if (!pages.has(id)) pages.set(id,review?await get(id,'reading-pages',signal):readingPages);
        const order=pages.get(id), number=order.findIndex(([r])=>r===route);
        if (number<0) { missing++; continue; }
        const path=id+'/'+route;
        if (!cache.has(path)) cache.set(path,await get(id,'scene/'+route,signal));
        const data=cache.get(path);
        if (review && (data.sentences[n]?.key!==key || (target && !data.sentences[n].targets.includes(target)))) {
          missing++;
          continue;
        }
        const from=order[number][1], to=order[number+1]?.[1]??info.audioDurationSeconds;
        for (const [j,s] of data.sentences.entries()) {
          if (review && j!==n) continue;
          const clip=s.whole && info.hasAudio && from!==null && to>from &&
            (number===order.length-1 || order[number+1][1]!==null) && to-from<25;
          const synthetic=!clip || info.audioSource==='synthetic' || info.syntheticPages?.includes(Number(route.split('/')[1]));
          items.push({id,route,n:j,s,data,number:number+1,target,synthetic,
            clip:clip?{from,to}:null, audio:clip?url(id,'audio'):url(id,'sentence/'+j+'/'+route)});
        }
      } catch (e) {
        if (signal.aborted || !review) throw e;
        missing++;
      }
    }
    return {items,missing};
  }

  function questions(items,full) {
    const counts=new Map();
    for (const {s} of items) for (const w of s.targets) counts.set(w,(counts.get(w)||0)+1);
    return items.map(item=>{
      if (item.target!==undefined) return item;
      const targets=item.s.targets;
      const least=Math.min(...targets.map(w=>counts.get(w)));
      const options=targets.filter(w=>counts.get(w)===least);
      return {...item,target:full?'':options[Math.floor(Math.random()*options.length)]};
    });
  }

  function show(item,target,reveal=false) {
    const {data,s,id,route,n,number,synthetic}=item;
    const image=$('sceneImage'), masks=$('sceneMasks'), line=$('sceneLine');
    if (!reveal) {
      image.onerror=()=>{ $('dictError').textContent=tr('图片加载失败，请换一页。'); };
      image.src=url(id,route);
      $('sceneInfo').textContent=[id,tr('第 {} 页',number),tr('第 {} 句',n+1),
        synthetic?tr('合成朗读'):tr('本页朗读')].join(' · ');
    }
    masks.replaceChildren();
    data.boxes.forEach(([,x,y,w,h],i)=>{
      if (target && data.tokens[i]!==target) return;
      if (reveal && (i<s.start || i>=s.end)) return;
      const patch=document.createElement('i');
      if (reveal) patch.className='reveal';
      const left=Math.max(0,x-.004), top=Math.max(0,y-.003);
      Object.assign(patch.style,{left:left*100+'%',top:top*100+'%',
        width:(Math.min(1,x+w+.004)-left)*100+'%',height:(Math.min(1,y+h+.003)-top)*100+'%'});
      masks.append(patch);
    });
    line.hidden=!target && !reveal;
    line.replaceChildren();
    for (let i=s.start;i<s.end;i++) {
      if (i>s.start) line.append(' ');
      const raw=data.boxes[i][0];
      if (target && data.tokens[i]===target) {
        const gap=document.createElement('mark');
        gap.textContent=reveal?raw:raw.replace(/[a-z']+/i,'____');
        line.append(gap);
      } else if (target || reveal) line.append(raw);
    }
  }
  function words(text) {
    return text.toLowerCase().replaceAll('’',"'").replace(/[.,!?;:"“”()\s-]+/g,' ').trim()
      .split(' ').map(w=>w.replace(/^'+|'+$/g,'')).filter(Boolean);
  }
  function compare(answer,text) {
    const typed=words(answer), expected=words(text);
    const first=expected.findIndex((w,i)=>typed[i]!==w);
    if (first<0 && typed.length===expected.length) return '';
    return tr('请检查第 {} 个词的拼写或顺序。',first<0?expected.length+1:first+1);
  }
  return {collect,questions,show,compare,words};
})();
