const $ = id => document.getElementById(id);
const audio = $('audio');
let catalog = [], book = null, page = 1, readingPages = [];
let opening = 0;
const url = (id, part) => '/book/' + id + '/' + part;
const shelfKey = item => item.series ? item.series + (item.level === item.series ? '' : ' · ' + item.level) : item.level;
const hasCues = item => Boolean(item.hasReadingCues || item.cues);
function shelf() {
  const query = $('search').value.trim().toLowerCase();
  const books = learning.filter(catalog,query);
  $('count').textContent = books.length + ' 本';
  $('shelf').replaceChildren(...books.map(item => {
    const button = document.createElement('button');
    button.className = 'book';
    const cover = new Image();
    cover.loading = 'lazy';
    cover.alt = '';
    cover.src = url(item.id, item.coverPage || 'page/1');
    const label = document.createElement('small');
    label.textContent = item.id + (query || !$('level').value ? ' · ' + shelfKey(item) : '') + (hasCues(item) ? ' · 自动翻页' : '') + (item.syntheticPages?.length || item.audioSource === 'synthetic' ? ' · 含合成朗读' : '');
    const title = document.createElement('span');
    title.textContent = item.title;
    button.append(cover, label, title);
    learning.decorate(button,item);
    button.onclick = () => openBook(item);
    return button;
  }));
}
function showPage(n) {
  page = n;
  $('page').src = url(book.id, readingPages[n - 1][0]);
  $('page').alt = book.title + ' 第 ' + n + ' 页';
  $('counter').textContent = n + ' / ' + readingPages.length;
  $('prev').disabled = n === 1;
  $('next').disabled = n === readingPages.length;
  learning.visit();
}
function sync() {
  if (learning.looping() || !book || !hasCues(book) || !$('auto').checked || audio.seeking) return;
  let current = 1;
  readingPages.forEach(([, time], index) => {
    if (time !== null && time <= audio.currentTime) current = index + 1;
  });
  if (current !== page) showPage(current);
}
function turn(delta) {
  const n = page + delta;
  if (!book || n < 1 || n > readingPages.length) return;
  learning.stopLoop();
  if (hasCues(book) && $('auto').checked) {
    const time = readingPages[n - 1][1];
    if (time !== null) audio.currentTime = time;
    else $('auto').checked = false;
  }
  showPage(n);
}
async function openBook(item, reset=false) {
  const request = ++opening;
  let pages;
  try {
    if (!book) await learning.pull();
    const response = await fetch(url(item.id, 'reading-pages'));
    if (!response.ok) throw Error(response.status);
    pages = await response.json();
  } catch {
    if (request === opening) $('error').textContent = '无法加载书页，请重试。';
    return;
  }
  if (request !== opening) return;
  $('error').textContent = '';
  readingPages = pages;
  book = item;
  $('title').textContent = item.id + ' · ' + item.title;
  $('status').textContent = hasCues(item) ? '有朗读时间点的页面会自动翻页，其余页面可手动查看。' : '播放朗读时可手动翻页。';
  if (item.syntheticPages?.length) {
    $('status').textContent += item.syntheticPages.length === 1
      ? ` PDF 第 ${item.syntheticPages[0]} 页为合成朗读。`
      : ' 本书采用合成英文朗读。';
  } else if (item.audioSource === 'synthetic') {
    $('status').textContent += ' 本书采用合成朗读。';
  }
  $('align').hidden = state.demo || !item.hasAudio;
  $('autoLabel').hidden = !hasCues(item);
  $('auto').checked = true;
  $('listen').textContent = '开始听读';
  $('listen').disabled = !item.hasAudio;
  audio.hidden = !item.hasAudio;
  if (item.hasAudio) audio.src = url(item.id, 'audio');
  else {
    audio.removeAttribute('src');
    audio.load();
    $('status').textContent = '这本书暂未匹配到朗读音频。';
  }
  $('library').hidden = true;
  $('reader').hidden = false;
  learning.resume(reset);
  window.scrollTo(0, 0);
}
$('search').oninput = shelf;
$('level').onchange = () => { $('search').value = ''; shelf(); };
let touchStart;
$('page').addEventListener('touchstart', e => {
  touchStart = e.touches.length === 1 ? e.touches[0] : null;
}, {passive:true});
$('page').addEventListener('touchend', e => {
  if (!touchStart || e.touches.length || window.visualViewport?.scale > 1) return;
  const dx = e.changedTouches[0].clientX - touchStart.clientX;
  const dy = e.changedTouches[0].clientY - touchStart.clientY;
  touchStart = null;
  if (Math.abs(dx) > 52 && Math.abs(dx) > 2*Math.abs(dy)) turn(dx < 0 ? 1 : -1);
}, {passive:true});
$('prev').onclick = () => turn(-1);
$('next').onclick = () => turn(1);
$('auto').onchange = () => { learning.stopLoop(); sync(); learning.save(); };
audio.ontimeupdate = sync;
audio.onseeked = sync;
audio.onplay = () => $('listen').textContent = '暂停';
audio.onpause = () => $('listen').textContent = '继续听读';
audio.onended = () => $('listen').textContent = '再听一遍';
$('listen').onclick = async () => {
  try {
    if (audio.paused) {
      if (audio.ended) audio.currentTime = 0;
      await audio.play();
    } else audio.pause();
  } catch { $('status').textContent = '音频播放失败，请重试。'; }
};
$('back').onclick = () => {
  learning.leave();
  book = null;
  audio.pause();
  audio.removeAttribute('src');
  audio.load();
  $('reader').hidden = true;
  $('library').hidden = false;
  shelf();
};
document.addEventListener('keydown', event => {
  if (document.querySelector('dialog[open]') || !book || !['ArrowLeft','ArrowRight'].includes(event.key) ||
      event.target.closest('input,button,audio')) return;
  event.preventDefault();
  turn(event.key === 'ArrowLeft' ? -1 : 1);
});
let state, editing, pdf, mp3, counts, scan = 0;
async function post(action, data = new FormData()) {
  data.set('generation', state.generation);
  const res = await fetch('/' + action, {method:'POST', headers:{...permissions.headers(),'X-Reader':'manage'}, body:data});
  if (!res.ok) throw Error('操作失败，请刷新后重试。');
  const result = await res.json();
  if (result.error) throw Error(result.error);
  return result;
}
async function refresh(id) {
  const selected = $('level').value;
  const res = await fetch('/catalog');
  if (!res.ok) throw Error('无法加载书架');
  catalog = await res.json();
  const levels = [...new Set(catalog.map(shelfKey))].sort((a,b)=>a.localeCompare(b,'en',{numeric:true}));
  const options = levels.map(l=>new Option(l,l));
  if (levels.length > 1) options.unshift(new Option('全部绘本',''));
  $('level').replaceChildren(...options);
  const item = catalog.find(b=>b.id===id);
  if (item) { $('level').value = shelfKey(item); learning.all(); }
  else if (levels.includes(selected)) $('level').value = selected;
  $('search').value = '';
  shelf();
  if (item && book) { book = item; $('title').textContent = item.id + ' · ' + item.title; }
}
$('switch').onclick = () => $('picker').showModal();
$('dismiss').onclick = () => $('picker').close();
$('browse').onclick = async () => {
  $('browse').disabled = true;
  try {
    const {path} = await post('choose');
    if (path) $('location').value = path;
  } catch(e) { $('pickError').textContent = e.message; }
  finally { $('browse').disabled = false; }
};
$('chooseForm').onsubmit = async e => {
  e.preventDefault();
  $('use').disabled = true;
  $('pickError').textContent = '正在读取并校验书库，大书库可能需要几分钟…';
  try { await post('select',new FormData(e.target)); window.location.reload(); }
  catch(err) { $('pickError').textContent = err.message; $('use').disabled = false; }
};
function edit(item) {
  if (state.demo) return $('picker').showModal();
  editing = item;
  if (item) audio.pause();
  scan++;
  pdf = mp3 = counts = null;
  $('details').reset();
  $('problem').textContent = '';
  $('heading').textContent = item ? '编辑书目' : '导入绘本';
  $('save').textContent = item ? '保存修改' : '确认上架';
  $('save').disabled = !item;
  $('drop').hidden = $('options').hidden = !!item;
  $('sourceLabel').hidden = true;
  $('drop').textContent = '拖入或点击选择 PDF 和可选的 MP3';
  $('summary').textContent = item ? '保留原编号、页序、音频和翻页时间。' : '每次一本。新音轨可手动翻页，打开绘本后点击「智能对齐」。';
  const current = item || catalog.find(b=>shelfKey(b)===$('level').value);
  $('nameInput').value = item?.title || '';
  $('seriesInput').value = current?.series || '';
  $('levelInput').value = current?.levelSet ? current.level : '';
  for (const key of ['series','level']) {
    const values = new Set(catalog.filter(b=>key==='series'||b.levelSet).map(b=>b[key]));
    $(key+'Options').replaceChildren(...[...values].map(v=>new Option(v,v)));
  }
  $('editor').showModal();
}
$('newBook').onclick = () => edit(null);
$('edit').onclick = () => edit(book);
$('editor').oncancel = e => { if ($('cancel').disabled) e.preventDefault(); };
$('cancel').onclick = () => $('editor').close();
$('drop').onclick = () => $('files').click();
$('files').onchange = e => addFiles([...e.target.files]);
$('drop').ondragover = e => { e.preventDefault(); $('drop').classList.add('over'); };
$('drop').ondragleave = () => $('drop').classList.remove('over');
$('drop').ondrop = e => {
  e.preventDefault();
  if ($('drop').disabled) return;
  $('drop').classList.remove('over');
  addFiles([...e.dataTransfer.files]);
};
function describe() {
  if (!counts) return;
  const {single=0,horizontal=0,vertical=0} = counts;
  const total = single + horizontal + vertical;
  const mode = $('layout').value;
  const pages = mode==='auto' ? 2*total-single : total*(mode==='single'?1:2);
  $('summary').textContent = '识别结果 · 单页 '+single+'，左右 '+horizontal+'，上下 '+vertical+
    '。预计 '+pages+' 个阅读页。可手动指定全书版式。'+(mp3?' 上架后打开绘本即可智能对齐。':'');
}
$('layout').onchange = describe;
async function addFiles(files) {
  const docs = files.filter(f=>/\.pdf$/i.test(f.name));
  const tracks = files.filter(f=>/\.mp3$/i.test(f.name));
  $('problem').textContent = '';
  if (docs.length>1 || tracks.length>1 || docs.length+tracks.length!==files.length) {
    $('problem').textContent = '请一次选择一个 PDF 和最多一个 MP3。';
    return;
  }
  if (docs.length && pdf && pdf!==docs[0]) mp3 = null;
  pdf = docs[0] || pdf;
  mp3 = tracks[0] || mp3;
  $('sourceLabel').hidden = !mp3;
  $('drop').textContent = [pdf?.name||'请添加 PDF',mp3?.name||'可继续添加 MP3'].join(' · ');
  if (!docs.length) return describe();
  const token = ++scan;
  counts = null;
  $('save').disabled = true;
  $('nameInput').value = pdf.name.slice(0,-4);
  $('summary').textContent = '正在检查重复并识别版式…';
  const data = new FormData();
  data.set('pdf',pdf);
  try {
    const result = await post('inspect',data);
    if (token!==scan) return;
    counts = result.counts;
    describe();
    $('save').disabled = false;
  } catch(e) {
    if (token===scan) { $('summary').textContent=''; $('problem').textContent=e.message; }
  }
}
$('details').onsubmit = async e => {
  e.preventDefault();
  const data = new FormData(e.target);
  if (editing) {
    data.set('id',editing.id);
    data.set('revision',editing.revision);
  } else {
    data.set('pdf',pdf);
    if (mp3) data.set('audio',mp3);
  }
  $('save').disabled = $('drop').disabled = $('cancel').disabled = true;
  $('problem').textContent = '正在保存…';
  try {
    let result = await post(editing?'edit':'import',data);
    if (result.conflict) {
      $('problem').textContent = '';
      if (!confirm('同系列已有同名书 '+result.conflict+'，仍作为不同版本导入？')) return;
      data.set('allowTitle','yes');
      result = await post('import',data);
    }
    await refresh(result.id);
    $('editor').close();
  } catch(err) { $('problem').textContent = err.message; }
  finally { $('save').disabled = $('drop').disabled = $('cancel').disabled = false; }
};
async function init() {
  state = await (await fetch('/library')).json();
  if (state.portal) {
    $('library').hidden=$('mediaShelf').hidden=true;
    $('portalIntro').hidden=false;
    $('lock').textContent='锁定管理页';
  }
  if (!await permissions.init()) return;
  await learning.init(state.scope);
  $('openPlan').hidden=false;
  if (state.portal) {
    $('library').hidden=false;
    $('portalHelp').textContent='选择读者管理档案与每日目标。打开「家长管理」可备份或恢复全部学习记录。';
    return;
  }
  if (!state.parent) {
    $('openPlan').textContent='学习计划';
    $('goalSettings').hidden=$('backupSettings').hidden=true;
  }
  $('libraryName').textContent = state.demo ? '示例书库' : state.name;
  $('dismiss').textContent = state.setup ? '先看示例' : '取消';
  $('edit').hidden = state.demo;
  for (const id of ['switch','environment','newBook']) $(id).hidden = !state.parent;
  if (state.readOnly) {
    $('family').hidden = false;
  }
  if (state.setup && state.parent) $('picker').showModal();
  await refresh();
}
