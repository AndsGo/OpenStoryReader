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
  $('count').textContent = countBooks(books.length);
  $('shelf').replaceChildren(...books.map(item => {
    const button = document.createElement('button');
    button.className = 'book';
    const cover = new Image();
    cover.loading = 'lazy';
    cover.alt = '';
    cover.src = url(item.id, item.coverPage || 'page/1');
    const label = document.createElement('small');
    label.textContent = item.id + (query || !$('level').value ? ' · ' + shelfKey(item) : '') + (hasCues(item) ? tr(' · 自动翻页') : '') + (item.syntheticPages?.length || item.audioSource === 'synthetic' ? tr(' · 含合成朗读') : '');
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
  $('page').alt = book.title + tr(' 第 ') + n + tr(' 页');
  $('counter').textContent = n + ' / ' + readingPages.length;
  $('prev').disabled = n === 1;
  $('next').disabled = n === readingPages.length;
  vocabulary.page();
  story.refresh();
  learning.visit();
  practice.refresh();
}
function sync() {
  if ($('dictation').open || $('storyDialog').open || $('practiceDialog').open || learning.looping() || !book || !hasCues(book) || !$('auto').checked || audio.seeking) return;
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
    if (request === opening) $('error').textContent = tr('无法加载书页，请重试。');
    return;
  }
  if (request !== opening) return;
  $('error').textContent = '';
  readingPages = pages;
  book = item;
  $('title').textContent = item.id + ' · ' + item.title;
  $('status').textContent = hasCues(item) ? tr('有朗读时间点的页面会自动翻页，其余页面可手动查看。') : tr('播放朗读时可手动翻页。');
  if (item.syntheticPages?.length) {
    $('status').textContent += item.syntheticPages.length === 1
      ? tr(' PDF 第 {} 页为合成朗读。',item.syntheticPages[0])
      : tr(' 本书采用合成英文朗读。');
  } else if (item.audioSource === 'synthetic') {
    $('status').textContent += tr(' 本书采用合成朗读。');
  }
  $('align').hidden = state.demo || !item.hasAudio;
  $('autoLabel').hidden = !hasCues(item);
  $('auto').checked = true;
  $('listen').textContent = tr('开始听读');
  $('listen').disabled = !item.hasAudio;
  audio.hidden = !item.hasAudio;
  if (item.hasAudio) audio.src = url(item.id, 'audio');
  else {
    audio.removeAttribute('src');
    audio.load();
    $('status').textContent = tr('这本书暂未匹配到朗读音频。');
  }
  $('library').hidden = true;
  $('reader').hidden = false;
  learning.resume(reset);
  window.scrollTo(0, 0);
}
$('search').oninput = shelf;
$('level').onchange = () => { $('search').value = ''; shelf(); };
let touchStart;
$('paper').addEventListener('touchstart', e => {
  touchStart = e.touches.length === 1 ? e.touches[0] : null;
}, {passive:true});
$('paper').addEventListener('touchend', e => {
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
audio.onplay = () => $('listen').textContent = tr('暂停');
audio.onpause = () => $('listen').textContent = tr('继续听读');
audio.onended = () => $('listen').textContent = tr('再听一遍');
$('listen').onclick = async () => {
  try {
    if (audio.paused) {
      if (audio.ended) audio.currentTime = 0;
      await audio.play();
    } else audio.pause();
  } catch { $('status').textContent = tr('音频播放失败，请重试。'); }
};
$('back').onclick = () => {
  story.close();
  practice.close();
  vocabulary.clear();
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
  if (!res.ok) throw Error(tr('操作失败，请刷新后重试。'));
  const result = await res.json();
  if (result.error) throw Error(serverText(result.error));
  return result;
}
async function refresh(id) {
  const selected = $('level').value;
  const res = await fetch('/catalog');
  if (!res.ok) throw Error(tr('无法加载书架'));
  catalog = await res.json();
  const levels = [...new Set(catalog.map(shelfKey))].sort((a,b)=>a.localeCompare(b,'en',{numeric:true}));
  const options = levels.map(l=>new Option(l,l));
  if (levels.length > 1) options.unshift(new Option(tr('全部绘本'),''));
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
  $('pickError').textContent = tr('正在读取并校验书库，大书库可能需要几分钟…');
  try { await post('select',new FormData(e.target)); window.location.reload(); }
  catch(err) { $('pickError').textContent = err.message; $('use').disabled = false; }
};
let checkSequence = 0, ocrPages;
async function readiness() {
  const importing = $('editor').open;
  const node = importing ? $('preflight') : $('readyCheck');
  const sequence = ++checkSequence;
  node.textContent = tr('正在检测本机环境…');
  try {
    const {info,selected,models,ocr} = await post('environment');
    if (sequence !== checkSequence) return;
    const missing = [];
    if (!info.ffprobe) missing.push(tr('ffprobe（导入 MP3 和发布必需）'));
    if (!info.whisper) missing.push(tr('带 Whisper 滤镜的 FFmpeg'));
    if (!selected) missing.push(tr('英文 Whisper 模型'));
    const scanOK = ocr==='auto' ? info.windows || info.tesseract : info[ocr];
    node.textContent = (missing.length ? tr('缺少 ')+missing.join(tr('、'))+tr('。') :
      tr('✓ 转写环境就绪 · ')+models[selected]) + '\n' +
      (scanOK?tr('✓ 扫描页可使用 OCR。'):tr('扫描页需要另配英文 OCR，文本页无需 OCR。')) +
      (!info.ffprobe?tr(' 请安装 FFmpeg 工具并重启服务，或移除 MP3。'):missing.length?tr(' 可先手动标记。'):'');
  } catch(e) {
    if (sequence===checkSequence) node.textContent=e.message;
  }
}
function audioStep() {
  $('audioSetup').hidden = $('makeBook').hidden = !mp3;
  $('sourceLabel').hidden = !mp3;
  $('save').textContent = mp3?tr('仅上架'):tr('确认上架');
  $('save').classList.toggle('primary', !mp3);
  $('makeBook').disabled = !counts;
  if (mp3) readiness();
}
$('removeTrack').onclick = () => {
  mp3=null;
  $('files').value='';
  $('details').elements.audioSource.selectedIndex=0;
  $('drop').textContent = pdf?.name || tr('拖入或点击选择 PDF 和可选的 MP3');
  audioStep();
  describe();
};
$('configureImport').onclick = () => $('environment').click();
function edit(item) {
  if (state.demo) return $('picker').showModal();
  editing = item;
  if (item) audio.pause();
  scan++;
  pdf = mp3 = counts = null;
  $('details').reset();
  $('steps').hidden = !!item;
  $('steps').textContent = tr('1　选择 PDF，可同时或分开添加 MP3　→　2　核对书目　→　3　制作朗读');
  audioStep();
  $('problem').textContent = '';
  $('heading').textContent = item ? tr('编辑书目') : tr('导入与制作绘本');
  $('save').textContent = item ? tr('保存修改') : tr('确认上架');
  $('save').disabled = !item;
  $('drop').hidden = $('options').hidden = !!item;
  $('sourceLabel').hidden = true;
  $('drop').textContent = tr('拖入或点击选择 PDF 和可选的 MP3');
  $('summary').textContent = item ? tr('保留原编号、页序、音频和翻页时间。') : tr('每次导入一本，PDF 和 MP3 可以分开选择。');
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
  $('steps').innerHTML = tr('✓ 已选择文件　→　<strong>2　核对书目和版式</strong>　→　')+(mp3?tr('3　制作朗读'):tr('确认上架'));
  const {single=0,horizontal=0,vertical=0} = counts;
  const total = single + horizontal + vertical;
  const mode = $('layout').value;
  const pages = mode==='auto' ? 2*total-single : total*(mode==='single'?1:2);
  $('summary').textContent = tr('识别结果 · 单页 ')+single+tr('，左右 ')+horizontal+tr('，上下 ')+vertical+
    tr('。预计 ')+pages+tr(' 个阅读页。')+
    (mp3 && mode==='auto' ? (ocrPages ? ocrPages+tr(' 页未检出英文，自动对齐需 OCR。') : tr('已检测到英文文本，无需 OCR。')) : '')+(mp3?tr(' 选择「上架并制作」后可自动对齐或手动标记。'):'');
}
$('layout').onchange = describe;
async function addFiles(files) {
  const docs = files.filter(f=>/\.pdf$/i.test(f.name));
  const tracks = files.filter(f=>/\.mp3$/i.test(f.name));
  $('problem').textContent = '';
  if (docs.length>1 || tracks.length>1 || docs.length+tracks.length!==files.length) {
    $('problem').textContent = tr('请一次选择一个 PDF 和最多一个 MP3。');
    return;
  }
  if (docs.length && pdf && pdf!==docs[0]) mp3 = null;
  pdf = docs[0] || pdf;
  mp3 = tracks[0] || mp3;
  audioStep();
  $('drop').textContent = [pdf?.name||tr('请添加 PDF'),mp3?.name||tr('可继续添加 MP3')].join(' · ');
  if (!docs.length) return describe();
  $('steps').textContent = tr('1　检查文件和版式…');
  const token = ++scan;
  counts = null;
  $('makeBook').disabled = $('save').disabled = true;
  $('nameInput').value = pdf.name.slice(0,-4);
  $('summary').textContent = tr('正在检查重复并识别版式…');
  const data = new FormData();
  data.set('pdf',pdf);
  try {
    const result = await post('inspect',data);
    if (token!==scan) return;
    ocrPages = result.ocrPages;
    counts = result.counts;
    describe();
    $('makeBook').disabled = $('save').disabled = false;
  } catch(e) {
    if (token===scan) { $('steps').textContent=tr('1　请重新选择文件'); $('summary').textContent=''; $('problem').textContent=e.message; }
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
  const make = e.submitter === $('makeBook') && !!mp3 && !editing;
  $('details').inert = true;
  $('save').disabled = $('makeBook').disabled = $('cancel').disabled = true;
  $('problem').textContent = tr('正在保存…');
  try {
    let result = await post(editing?'edit':'import',data);
    if (result.conflict) {
      $('problem').textContent = '';
      if (!confirm(tr('同系列已有同名书 ')+result.conflict+tr('，仍作为不同版本导入？'))) return;
      data.set('allowTitle','yes');
      result = await post('import',data);
    }
    await refresh(result.id);
    $('editor').close();
    if (make) {
      await openBook(catalog.find(item=>item.id===result.id),true);
      if (book?.id===result.id) $('align').click();
    }
  } catch(err) { $('problem').textContent = err.message; }
  finally { $('details').inert = $('save').disabled = $('makeBook').disabled = $('cancel').disabled = false; }
};
async function init() {
  state = await (await fetch('/library')).json();
  if (state.portal) {
    $('library').hidden=$('mediaShelf').hidden=true;
    $('portalIntro').hidden=false;
    $('lock').textContent=tr('锁定管理页');
  }
  if (!await permissions.init()) return;
  await learning.init(state.scope);
  $('openPlan').hidden=false;
  if (state.portal) {
    $('library').hidden=false;
    $('portalHelp').textContent=tr('选择读者管理档案与每日目标。打开「家长管理」可备份或恢复全部学习记录。');
    return;
  }
  $('openDictation').hidden=$('notebook').hidden=false;
  if (!state.parent) {
    $('openPlan').textContent=tr('学习计划');
    $('goalSettings').hidden=$('backupSettings').hidden=true;
  }
  $('libraryName').textContent = state.demo ? tr('示例书库') : state.name;
  $('dismiss').textContent = state.setup ? tr('先看示例') : tr('取消');
  $('edit').hidden = state.demo;
  for (const id of ['switch','environment','newBook']) $(id).hidden = !state.parent;
  if (state.readOnly) {
    $('family').hidden = false;
    $('family').textContent=location.protocol==='https:'?tr('家庭书库 · HTTPS'):tr('家庭书库 · HTTP 未加密');
  }
  if (state.setup && state.parent) $('picker').showModal();
  await refresh();
}
