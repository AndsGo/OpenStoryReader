const storyDictation = (() => {
  async function get(id,path,signal) {
    const res=await fetch(url(id,path),{signal});
    if (!res.ok) throw Error();
    return res.json();
  }
  function pickSome(list, limit) {
    const a=[...list];
    for (let i=a.length-1;i>0;i--) {
      const j=Math.floor(Math.random()*(i+1));
      [a[i],a[j]]=[a[j],a[i]];
    }
    return a.slice(0,limit);
  }
  async function collect(kind,signal,label,excludeIds=null) {
    const review=kind==='review', saved=kind==='saved', group=kind==='group', items=[], sampledIds=[];
    const pending=new Set(Object.keys(saved?learning.vocabulary():review?learning.missed():{}));
    const rows=review?[...learning.scenes()]:[];
    if (!review && !saved && !group) {
      const pages=kind==='page'?[readingPages[page-1]]:readingPages;
      for (const [route] of pages) rows.push([book.id,route]);
    }
    const orders=new Map(), books=new Map(catalog.map(b=>[b.id,b]));
    if (book) orders.set(book.id,readingPages);
    let missing=0;
    async function orderFor(id) {
      if (!orders.has(id)) orders.set(id,await get(id,'reading-pages',signal));
      return orders.get(id);
    }
    async function add(id,route,n,key,target,find=false) {
      const info=books.get(id);
      if (!info) { if (!find) missing++; return; }
      const order=await orderFor(id), number=order.findIndex(([r])=>r===route);
      if (number<0) { if (!find) missing++; return; }
      const data=await get(id,'scene/'+route,signal);
      if (key && data.sentences[n]?.key!==key) { missing++; return; }
      const from=order[number][1];
      const next=order.slice(number+1).find(([,time])=>time!==null)?.[1]??info.audioDurationSeconds;
      const to=Math.min(next, order[number][2]??Infinity);
      const clip=info.hasAudio && from!==null && to>from;
      const synthetic=!clip || order[number][3]===false || info.audioSource==='synthetic' || info.syntheticPages?.includes(Number(route.split('/')[1]));
      for (const [j,s] of data.sentences.entries()) {
        if (key && j!==n) continue;
        const tokens=data.tokens.slice(s.start,s.end);
        if (target && !tokens.includes(target)) { missing++; continue; }
        const item={id,route,n:j,s,data,number:number+1,target,synthetic,
          duration:info.audioDurationSeconds,clip:clip?{from,to}:null,
          audio:clip?url(id,'audio'):url(id,'sentence/'+j+'/'+route)};
        if (!find) {
          items.push(item);
          pending.delete(target);
        } else for (const w of tokens) {
          if (pending.delete(w)) items.push({...item,target:w,matched:true});
        }
      }
    }
    if (group) {
      const candidates=(typeof visibleBooks!=='undefined'?visibleBooks:[]).filter(b=>b && b.id);
      let poolBooks=excludeIds?candidates.filter(b=>!excludeIds.has(b.id)):candidates;
      if (!poolBooks.length && candidates.length) {
        excludeIds?.clear();
        poolBooks=candidates;
      }
      const picked=pickSome(poolBooks, Math.min(6, poolBooks.length));
      for (const [idx, info] of picked.entries()) {
        if (signal.aborted || items.length>=24) break;
        label.textContent=tr('正在抽取绘本 · ')+info.id+` (${idx+1}/${picked.length})`;
        try {
          const order=await orderFor(info.id);
          // Prefer pages whose original narration was verified; covers and credits have no cue.
          const cued=order.filter(([,t,,ok])=>t!==null && ok!==false);
          const routes=pickSome((cued.length?cued:order).map(([r])=>r), Math.min(4, (cued.length||order.length)));
          let added=0;
          for (const route of routes) {
            if (signal.aborted || items.length>=24) break;
            const before=items.length;
            await add(info.id, route);
            if (items.length>before) added++;
          }
          if (added) sampledIds.push(info.id);
        } catch (e) { if (signal.aborted) throw e; missing++; }
      }
      return {items, missing, sampledIds};
    }
    for (const [i,row] of rows.entries()) {
      label.textContent=tr('正在提取单词 · ')+(i+1)+' / '+rows.length;
      try { await add(...row); }
      catch (e) { if (signal.aborted || !review) throw e; missing++; }
    }
    if (pending.size) {
      const history=learning.history();
      const ids=Object.keys(history).sort((a,b)=>history[b].last-history[a].last);
      if (book) ids.unshift(book.id);
      for (const id of new Set(ids)) {
        if (!pending.size || signal.aborted) break;
        if (!books.has(id)) continue;
        label.textContent=tr('正在查找原图 · ')+id;
        try {
          const order=await orderFor(id);
          const cued=order.filter(([,t,,ok])=>t!==null && ok!==false).map(([r])=>r);
          const uncued=order.filter(([,t,,ok])=>t===null || ok===false).map(([r])=>r);
          const seen=history[id]?.seen||[];
          const seenCued=seen.filter(r=>cued.includes(r));
          const routes=new Set([
            ...(cued.includes(history[id]?.route)?[history[id].route]:[]),
            ...seenCued,
            ...cued,
            history[id]?.route,
            ...seen,
            ...uncued,
          ]);
          for (const route of routes) {
            if (!pending.size || signal.aborted) break;
            if (route) await add(id,route,undefined,undefined,undefined,true);
          }
        } catch (e) { if (signal.aborted) throw e; }
      }
    }
    return {items,missing:missing+pending.size,sampledIds};
  }

  // Decode one book at a time. Use the original page if pauses are ambiguous.
  let cachedId, decoded;
  async function original(item) {
    const {id,audio,clip,n,data}=item;
    // A pause cannot establish which side contains the masked word.
    if (item.target || !clip || item.synthetic || data.sentences.length<2 || item.duration>1200) return clip;
    const sentences=data.sentences;
    if (sentences[0].start || sentences.some((s,i)=>i && sentences[i-1].end!==s.start) ||
        data.boxes.slice(sentences.at(-1).end).some(b=>b[2]<.88)) return clip;
    try {
      if (cachedId!==id) {
        cachedId=id;
        decoded=fetch(audio).then(async res=>{
          if (!res.ok || Number(res.headers.get('Content-Length'))>32000000) throw Error();
          const ctx=new OfflineAudioContext(1,1,16000);
          return ctx.decodeAudioData(await res.arrayBuffer());
        });
      }
      const buffer=await decoded;
      const pcm=buffer.getChannelData(0), rate=buffer.sampleRate;
      const gaps=[];
      let quiet=null;
      for (let t=clip.from;t<clip.to;t+=.02) {
        const a=Math.floor(t*rate), b=Math.min(pcm.length,a+Math.round(rate*.02));
        let power=0;
        for (let k=a;k<b;k++) power+=pcm[k]*pcm[k];
        if (power<.0001*(b-a)) {
          quiet??=t;
        } else if (quiet!==null) {
          if (t-quiet>=.32) gaps.push({time:(quiet+t)/2,length:t-quiet});
          quiet=null;
        }
      }
      const cuts=[clip.from], total=sentences.at(-1).end;
      for (const s of sentences.slice(0,-1)) {
        const expected=clip.from+(clip.to-clip.from)*s.end/total;
        const window=Math.min(1.8,(clip.to-clip.from)/sentences.length*.4);
        const options=gaps.filter(g=>Math.abs(g.time-expected)<window &&
          g.time>cuts.at(-1)+.6 && g.time<clip.to-.6);
        const score=g=>Math.min(g.length,1.2)-.28*Math.abs(g.time-expected);
        options.sort((a,b)=>score(b)-score(a));
        if (!options.length || (options[1] && score(options[0])-score(options[1])<.10)) return clip;
        cuts.push(options[0].time);
      }
      cuts.push(clip.to);
      return {from:cuts[n],to:cuts[n+1]};
    } catch {
      return clip;
    }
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
      image.style.visibility='hidden';
      $('sceneInfo').textContent=[id,tr('第 {} 页',number),tr('第 {} 句',n+1),
        synthetic?tr('合成朗读'):tr('本页朗读'),item.matched?tr('匹配页'):''].filter(Boolean).join(' · ');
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
  return {collect,original,questions,show,compare,words};
})();
