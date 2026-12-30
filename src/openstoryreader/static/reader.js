const $ = id => document.getElementById(id);
const audio = $('audio');
let catalog = [], book = null, page = 1, readingPages = [];
let opening = 0, openingCard = null, visibleBooks = [], shelfLimit = 60, groupQueue = [], groupIndex = -1, autoNextTimer = null, autoPlayed = 0, toastTimer = null;
function setOpeningCard(el) {
  if (openingCard) {
    openingCard.classList.remove('opening');
    openingCard.removeAttribute('aria-busy');
  }
  openingCard = el || null;
  if (openingCard) {
    openingCard.classList.add('opening');
    openingCard.setAttribute('aria-busy', 'true');
  }
}
let organizing = false, selectedBooks = new Set();
function canManageShelf() {
  return !!(state?.parent && !state.demo && !state.readOnly && !state.portal);
}
function updateBulkBar() {
  const bar = $('bulkBar');
  if (!bar) return;
  const active = organizing && canManageShelf() && visibleBooks.length > 0;
  bar.hidden = !active;
  if ($('organizeMenuBtn')) {
    $('organizeMenuBtn').hidden = !canManageShelf() || !visibleBooks.length;
    $('organizeMenuBtn').textContent = organizing ? tr('退出整理') : tr('整理绘本');
  }
  if (!active) return;
  const count = selectedBooks.size;
  $('bulkCount').textContent = tr('已选 {} 本', count);
  $('bulkEditBtn').disabled = $('bulkExportBtn').disabled = $('bulkAlignBtn').disabled = $('bulkDeleteBtn').disabled = count === 0;
}
function setOrganizing(on) {
  organizing = !!(on && canManageShelf());
  if (!organizing) selectedBooks.clear();
  shelf(true);
}
function showToast(text) {
  const el = $('toast');
  if (!el || !text) return;
  el.textContent = text;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, 2600);
}
(() => {
  const key = 'openstoryreader.theme';
  let dark = false;
  try { dark = localStorage.getItem(key) === 'dark'; } catch {}
  function apply() {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
    if ($('themeToggle')) $('themeToggle').setAttribute('aria-pressed', String(dark));
  }
  apply();
  if ($('themeToggle')) {
    $('themeToggle').onclick = () => {
      dark = !dark;
      try { localStorage.setItem(key, dark ? 'dark' : 'light'); } catch {}
      apply();
      showToast(dark ? tr('已切换为夜间暖暗模式') : tr('已切换为日间暖纸模式'));
    };
  }
})();
const url = (id, part) => '/book/' + id + '/' + part;
const audioClips = (() => {
  const cache = new Map();
  async function buffer(src) {
    if (cache.has(src)) return cache.get(src);
    if (cache.size >= 4) cache.delete(cache.keys().next().value);
    const job = fetch(src).then(async res => {
      if (!res.ok || Number(res.headers.get('Content-Length')) > 32000000) throw Error();
      const ctx = new OfflineAudioContext(1, 1, 44100);
      return ctx.decodeAudioData(await res.arrayBuffer());
    }).catch(err => { cache.delete(src); throw err; });
    cache.set(src, job);
    return job;
  }
  function mono(decoded) {
    const ch0 = decoded.getChannelData(0);
    if (!decoded.numberOfChannels || decoded.numberOfChannels < 2) return ch0;
    const ch1 = decoded.getChannelData(1), mix = new Float32Array(ch0.length);
    for (let i = 0; i < ch0.length; i++) mix[i] = (ch0[i] + ch1[i]) * 0.5;
    return mix;
  }
  function toWav(pcm, rate, a, b) {
    const len = Math.max(1, b - a), buf = new ArrayBuffer(44 + len * 2), v = new DataView(buf);
    const str = (off, s) => { for (let i = 0; i < s.length; i++) v.setUint8(off + i, s.charCodeAt(i)); };
    str(0, 'RIFF'); v.setUint32(4, 36 + len * 2, true); str(8, 'WAVE');
    str(12, 'fmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
    v.setUint32(24, rate, true); v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true);
    str(36, 'data'); v.setUint32(40, len * 2, true);
    for (let i = 0; i < len; i++) {
      const x = Math.max(-1, Math.min(1, pcm[a + i]));
      v.setInt16(44 + i * 2, x < 0 ? x * 32768 : x * 32767, true);
    }
    return new Blob([buf], {type: 'audio/wav'});
  }
  async function slice(src, from, to) {
    const decoded = await buffer(src);
    const rate = decoded.sampleRate, pcm = mono(decoded);
    const a = Math.max(0, Math.min(pcm.length - 1, Math.floor((from || 0) * rate)));
    const endSec = Number.isFinite(to) ? to : pcm.length / rate;
    const b = Math.max(a + 1, Math.min(pcm.length, Math.ceil(endSec * rate)));
    return URL.createObjectURL(toWav(pcm, rate, a, b));
  }
  return {buffer, slice};
})();
const cleanTitle = s => (s || '').replace(/[\u0000-\u001f\u007f-\u009f\u200b-\u200f\ufeff\ue000-\uf8ff\ufffd\ufffe\uffff]+/g, '').replace(/\s+/g, ' ').trim();
const shelfKey = item => item.series ? item.series + (item.level === item.series ? '' : ' · ' + item.level) : item.level;
const hasCues = item => Boolean(item.hasReadingCues || item.cues);
function shelf(keepLimit = false) {
  const query = $('search').value.trim().toLowerCase();
  const books = learning.filter(catalog,query);
  visibleBooks = books;
  if (!keepLimit) shelfLimit = 60;
  $('count').textContent = countBooks(books.length);
  const multi = books.length > 1;
  $('startGroup').hidden = $('startGroupPractice').hidden = !multi;
  $('exportGroupBtn').hidden = !state?.parent || state.readOnly || state.portal || !books.length;
  $('batchAlignBtn').hidden = !state?.parent || state.demo || state.readOnly || state.portal || !books.some(b => b.hasAudio && !hasCues(b));
  updateBulkBar();
  const shown = books.slice(0, shelfLimit);
  setOpeningCard(null);
  $('shelf').replaceChildren(...shown.map((item, idx) => {
    const button = document.createElement(organizing ? 'div' : 'button');
    button.className = 'book' + (organizing && selectedBooks.has(item.id) ? ' selected' : '');
    if (organizing) {
      button.tabIndex = 0;
      button.setAttribute('role', 'checkbox');
      button.setAttribute('aria-checked', String(selectedBooks.has(item.id)));
      const check = document.createElement('span');
      check.className = 'bookCheck';
      check.textContent = selectedBooks.has(item.id) ? '✓' : '';
      const badge = document.createElement('span');
      badge.className = 'bookBadge' + (hasCues(item) ? ' cued' : '');
      badge.textContent = !item.hasAudio ? tr('无音频') : hasCues(item) ? tr('已对齐') : tr('待对齐');
      button.append(check, badge);
    }
    const cover = new Image();
    cover.loading = 'lazy';
    cover.alt = '';
    cover.src = url(item.id, item.coverPage || 'page/1');
    const label = document.createElement('small');
    label.textContent = item.id + (query || !$('level').value ? ' · ' + shelfKey(item) : '') + (hasCues(item) ? tr(' · 自动翻页') : '') + (item.syntheticPages?.length || item.audioSource === 'synthetic' ? tr(' · 含合成朗读') : '');
    const title = document.createElement('span');
    title.textContent = cleanTitle(item.title);
    button.append(cover, label, title);
    learning.decorate(button,item);
    if (organizing) {
      const quick = document.createElement('div');
      quick.className = 'cardQuick';
      const editBtn = document.createElement('button');
      editBtn.type = 'button';
      editBtn.textContent = tr('编辑');
      editBtn.onclick = e => { e.stopPropagation(); edit(item); };
      const delBtn = document.createElement('button');
      delBtn.type = 'button';
      delBtn.className = 'danger';
      delBtn.textContent = tr('删除');
      delBtn.onclick = e => { e.stopPropagation(); deleteBookItem(item); };
      quick.append(editBtn, delBtn);
      button.append(quick);
      const toggle = () => {
        if (selectedBooks.has(item.id)) selectedBooks.delete(item.id);
        else selectedBooks.add(item.id);
        button.classList.toggle('selected', selectedBooks.has(item.id));
        button.setAttribute('aria-checked', String(selectedBooks.has(item.id)));
        button.querySelector('.bookCheck').textContent = selectedBooks.has(item.id) ? '✓' : '';
        updateBulkBar();
      };
      button.onclick = toggle;
      button.onkeydown = e => { if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); toggle(); } };
    } else {
      button.onclick = () => {
        groupQueue = visibleBooks.slice();
        groupIndex = idx;
        autoPlayed = 0;
        setOpeningCard(button);
        openBook(item);
      };
    }
    return button;
  }));
  const remaining = books.length - shown.length;
  $('loadMoreWrap').hidden = remaining <= 0;
  if (remaining > 0) $('loadMore').textContent = tr('加载更多（剩余 {} 本）', remaining);
  renderLevelChips();
  renderContinueCard(query);
}
let continueTarget = null;
function renderContinueCard(query) {
  const card = $('continueCard');
  if (!card) return;
  if (query || !catalog.length) { card.hidden = true; continueTarget = null; return; }
  const hist = learning.history?.() || {};
  let best = null, bestLast = -1;
  for (const item of catalog) {
    const h = hist[item.id];
    if (h && h.last > bestLast) { bestLast = h.last; best = {item, h}; }
  }
  if (!best) { card.hidden = true; continueTarget = null; return; }
  continueTarget = best.item;
  $('continueCover').src = url(best.item.id, best.item.coverPage || 'page/1');
  $('continueMeta').textContent = tr('接着上次读 · 第 ') + best.h.page + ' / ' + best.h.total + tr(' 页');
  $('continueTitle').textContent = cleanTitle(best.item.title);
  $('continueBtn').textContent = best.item.hasAudio ? tr('▶ 继续听读') : tr('继续阅读');
  card.hidden = false;
}
function openContinue() {
  if (!continueTarget) return;
  groupQueue = visibleBooks.slice();
  const idx = groupQueue.findIndex(b => b.id === continueTarget.id);
  groupIndex = idx;
  autoPlayed = 0;
  const reset = shouldReset(continueTarget);
  setOpeningCard($('continueCard'));
  openBook(continueTarget, reset).then(() => {
    if (book?.hasAudio) audio.play().catch(() => {});
  });
}
$('continueCard').onclick = e => { if (e.target !== $('continueBtn')) openContinue(); };
$('continueBtn').onclick = openContinue;
$('loadMore').onclick = () => { shelfLimit += 60; shelf(true); };
const prefetched = new Set();
function prefetchPages(n) {
  if (!book) return;
  const targets = new Set();
  if (n < readingPages.length) targets.add(n);
  if (n + 1 < readingPages.length) targets.add(n + 1);
  for (let i = n; i < readingPages.length; i++) {
    if (readingPages[i][1] !== null) { targets.add(i); break; }
  }
  targets.forEach(idx => {
    const src = url(book.id, readingPages[idx][0]);
    if (prefetched.has(src)) return;
    prefetched.add(src);
    const img = new Image();
    img.decoding = 'async';
    img.src = src;
  });
}
$('page').addEventListener('load', () => $('paper')?.classList.remove('loading'));
$('page').addEventListener('error', () => $('paper')?.classList.remove('loading'));
function showPage(n) {
  page = n;
  $('page').src = url(book.id, readingPages[n - 1][0]);
  if (!$('page').complete) $('paper').classList.add('loading');
  else $('paper').classList.remove('loading');
  $('page').alt = cleanTitle(book.title) + tr(' 第 ') + n + tr(' 页');
  $('counter').textContent = n + ' / ' + readingPages.length;
  $('prev').disabled = n === 1;
  $('next').disabled = n === readingPages.length;
  prefetchPages(n);
  vocabulary.page();
  story.refresh();
  learning.visit();
  practice.refresh();
  if (book && !book.hasAudio && n === readingPages.length && groupNav.hasNext()) {
    showNextBanner(false);
  }
}
const SYNC_LEAD = 0.15;
function sync() {
  if ($('dictation').open || $('storyDialog').open || $('practiceDialog').open || learning.looping() || !book || !hasCues(book) || !$('auto').checked || audio.seeking) return;
  const targetTime = audio.currentTime + (!audio.paused && !audio.ended ? SYNC_LEAD : 0);
  let current = 1;
  readingPages.forEach(([, time], index) => {
    if (time !== null && time <= targetTime) current = index + 1;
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
    if (request === opening) {
      setOpeningCard(null);
      $('error').textContent = tr('无法加载书页，请重试。');
    }
    return;
  }
  if (request !== opening) return;
  setOpeningCard(null);
  $('error').textContent = '';
  prefetched.clear();
  readingPages = pages;
  book = item;
  $('title').textContent = item.id + ' · ' + cleanTitle(item.title);
  $('status').textContent = hasCues(item) ? tr('有朗读时间点的页面会自动翻页，其余页面可手动查看。') : tr('播放朗读时可手动翻页。');
  if (item.syntheticPages?.length) {
    $('status').textContent += item.syntheticPages.length === 1
      ? tr(' PDF 第 {} 页为合成朗读。',item.syntheticPages[0])
      : tr(' 本书采用合成英文朗读。');
  } else if (item.audioSource === 'synthetic') {
    $('status').textContent += tr(' 本书采用合成朗读。');
  }
  $('align').hidden = state.demo || !item.hasAudio;
  $('bookMenu').hidden = state.demo;
  $('bookMenu').open = false;
  $('autoLabel').hidden = !hasCues(item);
  $('auto').checked = true;
  $('listen').textContent = tr('开始听读');
  $('listen').disabled = !item.hasAudio;
  $('audioBar').hidden = !item.hasAudio;
  $('scrubber').value = 0;
  $('audioTime').textContent = '0:00 / 0:00';
  if (item.hasAudio) audio.src = url(item.id, 'audio');
  else {
    audio.removeAttribute('src');
    audio.load();
    $('status').textContent = tr('这本书暂未匹配到朗读音频。');
  }
  $('library').hidden = true;
  $('reader').hidden = false;
  cancelAutoNext();
  $('nextBookBanner').hidden = true;
  updateGroupBar();
  learning.resume(reset);
  window.scrollTo(0, 0);
}
function firstUnfinished(list) {
  const hist = learning.history?.() || {};
  const idx = list.findIndex(b => {
    const h = hist[b.id];
    return !h || h.seen.length < h.total;
  });
  return idx >= 0 ? idx : 0;
}
function cancelAutoNext() {
  if (autoNextTimer) { clearInterval(autoNextTimer); autoNextTimer = null; }
  $('cancelAutoNext').hidden = true;
}
function updateGroupBar() {
  const inGroup = groupQueue.length > 1 && groupIndex >= 0 && groupQueue[groupIndex]?.id === book?.id;
  $('groupBar').hidden = !inGroup;
  if (!inGroup) return;
  $('groupPos').textContent = tr('本组第 {} 本', (groupIndex + 1) + ' / ' + groupQueue.length);
  $('prevBook').disabled = groupIndex <= 0;
  $('nextBook').disabled = groupIndex >= groupQueue.length - 1;
}
function showNextBanner(fromAudioEnd) {
  if (!groupNav.hasNext()) return;
  const next = groupQueue[groupIndex + 1];
  cancelAutoNext();
  $('nextBookBanner').hidden = false;
  $('goNextBook').textContent = tr('下一本：') + cleanTitle(next.title) + ' →';
  $('goNextBook').onclick = () => { autoPlayed = 0; openGroupIndex(groupIndex + 1, {autoplay: fromAudioEnd && next.hasAudio, reset: true}); };
  if (fromAudioEnd && $('autoNext').checked) {
    const limit = Number($('autoLimit').value) || 0;
    if (limit > 0 && autoPlayed >= limit) {
      $('nextBookText').textContent = tr('已完成本轮连播（{} 本），可点击继续：', limit);
      return;
    }
    if (!next.hasAudio) {
      $('nextBookText').textContent = tr('本书读完！下一本没有朗读音频，请手动切换：');
      return;
    }
    let left = 3;
    $('cancelAutoNext').hidden = false;
    $('nextBookText').textContent = tr('本书读完！{} 秒后自动播放下一本…', left);
    autoNextTimer = setInterval(() => {
      left--;
      if (left <= 0) {
        cancelAutoNext();
        autoPlayed++;
        openGroupIndex(groupIndex + 1, {autoplay: true, reset: true});
      } else {
        $('nextBookText').textContent = tr('本书读完！{} 秒后自动播放下一本…', left);
      }
    }, 1000);
  } else {
    $('nextBookText').textContent = tr('本书读完！继续阅读下一本：');
  }
}
async function openGroupIndex(idx, opts = {}) {
  if (idx < 0 || idx >= groupQueue.length) return;
  cancelAutoNext();
  if (book) {
    story.close();
    practice.close();
    vocabulary.clear();
    learning.leave();
    audio.pause();
  }
  groupIndex = idx;
  await openBook(groupQueue[idx], Boolean(opts.reset));
  if (opts.autoplay && book?.hasAudio) {
    try { await audio.play(); } catch {}
  }
  if (opts.openPractice && book) {
    $('openPractice').click();
  }
}
const groupNav = {
  hasNext: () => groupQueue.length > 1 && groupIndex >= 0 && groupIndex < groupQueue.length - 1 && groupQueue[groupIndex]?.id === book?.id,
  nextTitle: () => (groupNav.hasNext() ? cleanTitle(groupQueue[groupIndex + 1].title) : ''),
  nextPractice: () => {
    if (groupNav.hasNext()) openGroupIndex(groupIndex + 1, {openPractice: true, reset: true});
  },
};
function shouldReset(item) {
  const h = learning.history?.()?.[item.id];
  return Boolean(h && h.page >= h.total);
}
$('startGroup').onclick = () => {
  if (!visibleBooks.length) return;
  groupQueue = visibleBooks.slice();
  autoPlayed = 0;
  const idx = firstUnfinished(groupQueue);
  openGroupIndex(idx, {autoplay: true, reset: shouldReset(groupQueue[idx])});
};
$('startGroupPractice').onclick = () => {
  if (!visibleBooks.length) return;
  groupQueue = visibleBooks.slice();
  autoPlayed = 0;
  const idx = firstUnfinished(groupQueue);
  openGroupIndex(idx, {openPractice: true, reset: shouldReset(groupQueue[idx])});
};
$('prevBook').onclick = () => { autoPlayed = 0; openGroupIndex(groupIndex - 1); };
$('nextBook').onclick = () => { autoPlayed = 0; openGroupIndex(groupIndex + 1); };
$('cancelAutoNext').onclick = () => {
  cancelAutoNext();
  $('nextBookText').textContent = tr('已取消自动连播，可手动进入下一本：');
};
$('search').oninput = shelf;
$('level').onchange = () => { $('search').value = ''; shelf(); };
$('unreadOnly').onchange = shelf;
document.addEventListener('click', e => {
  for (const m of document.querySelectorAll('details.menu[open]')) {
    if (!m.contains(e.target) || e.target.closest('.menuPanel button')) m.open = false;
  }
});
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
function fmtTime(sec) {
  if (!Number.isFinite(sec) || sec < 0) return '0:00';
  const s = Math.floor(sec);
  return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
}
function updateScrubber() {
  const dur = Number.isFinite(audio.duration) && audio.duration > 0 ? audio.duration : (book?.audioDurationSeconds || 0);
  if (dur > 0) $('scrubber').max = dur;
  if (!scrubberDragging) $('scrubber').value = Math.min(dur || 100, audio.currentTime || 0);
  $('audioTime').textContent = fmtTime(audio.currentTime || 0) + ' / ' + fmtTime(dur);
}
let scrubberDragging = false;
$('scrubber').oninput = () => {
  scrubberDragging = true;
  const dur = Number($('scrubber').max) || 0;
  $('audioTime').textContent = fmtTime(Number($('scrubber').value)) + ' / ' + fmtTime(dur);
};
$('scrubber').onchange = () => {
  scrubberDragging = false;
  if (book?.hasAudio) {
    audio.currentTime = Number($('scrubber').value);
    sync();
  }
};
let syncRaf = 0;
function stopSyncLoop() {
  if (syncRaf) { cancelAnimationFrame(syncRaf); syncRaf = 0; }
}
function tickSync() {
  if (audio.paused || audio.ended) { syncRaf = 0; return; }
  sync();
  updateScrubber();
  syncRaf = requestAnimationFrame(tickSync);
}
function startSyncLoop() {
  if (!syncRaf && !audio.paused && !audio.ended) syncRaf = requestAnimationFrame(tickSync);
}
audio.addEventListener('loadedmetadata', updateScrubber);
audio.addEventListener('durationchange', updateScrubber);
audio.addEventListener('timeupdate', updateScrubber);
audio.addEventListener('seeked', updateScrubber);
audio.ontimeupdate = sync;
audio.onseeked = sync;
audio.onplay = () => { $('listen').textContent = tr('暂停'); startSyncLoop(); };
audio.onpause = () => { $('listen').textContent = tr('继续听读'); stopSyncLoop(); };
audio.onended = () => {
  stopSyncLoop();
  $('listen').textContent = tr('再听一遍');
  if (!learning.looping() && groupNav.hasNext()) showNextBanner(true);
};
$('listen').onclick = async () => {
  try {
    if (audio.paused) {
      if (audio.ended) {
        audio.currentTime = 0;
        if (hasCues(book)) { $('auto').checked = true; sync(); }
      }
      await audio.play();
    } else audio.pause();
  } catch { $('status').textContent = tr('音频播放失败，请重试。'); }
};
$('back').onclick = () => {
  stopSyncLoop();
  cancelAutoNext();
  autoPlayed = 0;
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
  if (document.querySelector('dialog[open]') || !book || event.target.closest('input,select,textarea,audio')) return;
  if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
    event.preventDefault();
    turn(event.key === 'ArrowLeft' ? -1 : 1);
  } else if (event.key === ' ' && !event.target.closest('button')) {
    event.preventDefault();
    $('listen').click();
  }
});
let state, editing, pdf, mp3, counts, scan = 0, batch = [];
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
  renderLevelChips();
  const item = catalog.find(b=>b.id===id);
  if (item) { $('level').value = shelfKey(item); learning.all(); }
  else if (levels.includes(selected)) $('level').value = selected;
  $('search').value = '';
  shelf();
  if (item && book) { book = item; $('title').textContent = item.id + ' · ' + cleanTitle(item.title); }
}
let levelsExpanded = false;
function renderLevelChips() {
  const bar = $('levelBar'), box = $('levelChips'), toggle = $('toggleLevels');
  const opts = [...$('level').options];
  const show = !$('level').hidden && opts.length > 2;
  bar.hidden = !show;
  if (!show) return;
  const cur = $('level').value;
  const many = opts.length > 10;
  box.classList.toggle('collapsed', many && !levelsExpanded);
  toggle.hidden = !many;
  toggle.textContent = levelsExpanded ? tr('收起 ▴') : tr('全部 {} 级 ▾', opts.length - 1);
  box.replaceChildren(...opts.map(opt => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.role = 'tab';
    btn.textContent = opt.value ? opt.textContent.replace(/^.+\s·\s/, '') : opt.textContent;
    btn.title = opt.textContent;
    btn.setAttribute('aria-selected', String(opt.value === cur));
    btn.onclick = () => {
      $('level').value = opt.value;
      $('search').value = '';
      levelsExpanded = false;
      shelf();
    };
    return btn;
  }));
}
$('toggleLevels').onclick = () => { levelsExpanded = !levelsExpanded; renderLevelChips(); };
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
    if (!info.whisper && !info.whisperCli) missing.push(tr('Whisper 引擎（带滤镜的 FFmpeg 或独立引擎）'));
    if (!selected) missing.push(tr('英文 Whisper 模型'));
    const scanOK = ocr==='auto' ? info.windows || info.tesseract : info[ocr];
    node.textContent = (missing.length ? tr('缺少 ')+missing.join(tr('、'))+tr('。') :
      tr('✓ 转写环境就绪 · ')+models[selected]) + '\n' +
      (scanOK?tr('✓ 扫描页可使用 OCR。'):tr('扫描页需要另配英文 OCR，文本页无需 OCR。')) +
      (missing.length?tr(' 可先手动标记或直接上架听读。'):'');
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
  $('drop').textContent = pdf?.name || tr('拖入 PDF / MP3 / 绘本包 (.osr.zip) 或文件夹，或点击选择');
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
  batch = [];
  $('details').reset();
  $('files').value = '';
  $('folderInput').value = '';
  $('nameLabel').hidden = false;
  $('nameInput').required = true;
  $('batchList').hidden = true;
  $('batchList').textContent = '';
  $('batchProgress').hidden = true;
  $('steps').hidden = !!item;
  $('steps').textContent = tr('1　选择 PDF，可同时或分开添加 MP3，或直接拖入文件夹　→　2　核对书目　→　3　制作朗读');
  audioStep();
  $('problem').textContent = '';
  $('heading').textContent = item ? tr('编辑书目') : tr('导入与制作绘本');
  $('save').textContent = item ? tr('保存修改') : tr('确认上架');
  $('save').disabled = !item;
  $('drop').hidden = $('pickFolder').hidden = $('options').hidden = !!item;
  $('exportBox').hidden = !item;
  $('exportCues').hidden = !(item && hasCues(item));
  $('sourceLabel').hidden = true;
  $('drop').textContent = tr('拖入 PDF / MP3 / 绘本包 (.osr.zip) 或文件夹，或点击选择');
  $('summary').textContent = item ? tr('保留原编号、页序、音频和翻页时间。') : tr('支持单本导入、整个文件夹批量配对，或直接拖入 .osr.zip / .osr-cues.zip 绘本包。');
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
$('pickFolder').onclick = () => $('folderInput').click();
$('files').onchange = e => addEntries([...e.target.files].map(file => ({file, dir: ''})));
$('folderInput').onchange = e => {
  const list = [...e.target.files];
  const root = list[0]?.webkitRelativePath?.split('/')[0] || '';
  addEntries(list.map(file => ({file, dir: (file.webkitRelativePath || '').split('/').slice(0, -1).join('/')})), root);
};
$('drop').ondragover = e => { e.preventDefault(); $('drop').classList.add('over'); };
$('drop').ondragleave = () => $('drop').classList.remove('over');
async function readEntry(entry, dir, out) {
  if (entry.isFile) {
    out.push({file: await new Promise((res, rej) => entry.file(res, rej)), dir});
  } else if (entry.isDirectory) {
    const reader = entry.createReader();
    const sub = dir ? dir + '/' + entry.name : entry.name;
    let chunk;
    do {
      chunk = await new Promise((res, rej) => reader.readEntries(res, rej));
      for (const child of chunk) await readEntry(child, sub, out);
    } while (chunk.length);
  }
}
$('drop').ondrop = async e => {
  e.preventDefault();
  if ($('drop').disabled) return;
  $('drop').classList.remove('over');
  const items = e.dataTransfer.items ? [...e.dataTransfer.items].map(i => i.webkitGetAsEntry?.()).filter(Boolean) : [];
  if (items.length) {
    const out = [];
    for (const entry of items) await readEntry(entry, '', out);
    const folder = items.length === 1 && items[0].isDirectory ? items[0].name : '';
    addEntries(out, folder);
  } else {
    addEntries([...e.dataTransfer.files].map(file => ({file, dir: ''})));
  }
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
async function importPacks(zips) {
  $('problem').textContent = '';
  $('details').inert = true;
  $('save').disabled = $('cancel').disabled = true;
  let imported = [], applied = [], skipped = [], errors = [];
  for (let i = 0; i < zips.length; i++) {
    $('summary').textContent = tr('正在导入绘本包 ') + (i + 1) + ' / ' + zips.length + ' · ' + zips[i].name;
    const data = new FormData();
    data.set('pack', zips[i]);
    try {
      const res = await post('import-pack', data);
      imported.push(...(res.imported || []));
      applied.push(...(res.cuesApplied || []));
      skipped.push(...(res.skipped || []));
      errors.push(...(res.errors || []));
    } catch (e) {
      errors.push(zips[i].name + '：' + e.message);
    }
  }
  await refresh(imported[imported.length - 1] || applied[applied.length - 1] || null);
  $('details').inert = false;
  $('cancel').disabled = false;
  const notes = [...skipped, ...errors];
  if (!notes.length && (imported.length || applied.length)) {
    $('editor').close();
    const msg = tr('绘本包导入完成：新增 {} 本', imported.length) +
      (applied.length ? tr('，更新 {} 份时间点', applied.length) : '') + '。';
    $('status').textContent = msg;
    showToast(msg);
  } else {
    $('summary').textContent = tr('绘本包处理完成：新增 {} 本', imported.length) +
      (applied.length ? tr('，更新 {} 份时间点', applied.length) : '') +
      (notes.length ? tr('，跳过或失败 {} 项。', notes.length) : '。');
    $('batchList').hidden = !notes.length;
    $('batchList').style.whiteSpace = 'pre-line';
    $('batchList').textContent = notes.join('\n');
  }
}
$('exportFull').onclick = () => { if (editing) location.href = '/export/' + encodeURIComponent(editing.id); };
$('exportCues').onclick = () => { if (editing) location.href = '/export/' + encodeURIComponent(editing.id) + '?mode=cues'; };
async function deleteBookItem(target) {
  if (!target) return;
  if (!confirm(tr('确定永久删除「{}」吗？此操作无法撤销。', cleanTitle(target.title)))) return;
  $('details').inert = true;
  try {
    const data = new FormData();
    data.set('id', target.id);
    data.set('revision', target.revision);
    await post('delete', data);
    if ($('editor').open) $('editor').close();
    if (book?.id === target.id) $('back').click();
    await refresh();
    showToast(tr('已删除绘本。'));
  } catch (err) {
    if ($('editor').open) $('problem').textContent = err.message;
    else showToast(err.message);
  } finally {
    $('details').inert = false;
  }
}
$('deleteBook').onclick = () => deleteBookItem(editing);
$('deleteBookMenu').onclick = () => deleteBookItem(book);
async function addEntries(entries, folderName = '') {
  const zips = entries.filter(e => /\.zip$/i.test(e.file.name)).map(e => e.file);
  if (zips.length && zips.length === entries.length) {
    return importPacks(zips);
  }
  const docs = entries.filter(e => /\.pdf$/i.test(e.file.name));
  const tracks = entries.filter(e => /\.mp3$/i.test(e.file.name));
  $('problem').textContent = '';
  if (!entries.length) return;
  if (!docs.length && !tracks.length) {
    $('problem').textContent = tr('未找到 PDF 或 MP3 文件。');
    return;
  }
  const ignored = entries.length - docs.length - tracks.length;
  if (docs.length > 1 || tracks.length > 1 || (batch.length && docs.length)) {
    if (!docs.length) {
      $('problem').textContent = tr('请同时包含 PDF 文件。');
      return;
    }
    scan++;
    pdf = mp3 = counts = null;
    const byDir = new Map(), byStem = new Map(), used = new Set();
    for (const t of tracks) {
      const stem = t.file.name.slice(0, -4).trim().toLowerCase();
      byDir.set(t.dir + '\0' + stem, t);
      if (!byStem.has(stem)) byStem.set(stem, t);
    }
    docs.sort((a, b) => (a.dir + '/' + a.file.name).localeCompare(b.dir + '/' + b.file.name, 'en', {numeric: true}));
    batch = docs.map(d => {
      const title = d.file.name.slice(0, -4).trim();
      const stem = title.toLowerCase();
      let match = byDir.get(d.dir + '\0' + stem);
      if (!match || used.has(match)) match = byStem.get(stem);
      if (match && used.has(match)) match = null;
      if (match) used.add(match);
      return {pdf: d.file, mp3: match?.file || null, title};
    });
    const paired = batch.filter(b => b.mp3).length;
    const leftover = tracks.length - used.size;
    $('nameLabel').hidden = true;
    $('nameInput').required = false;
    $('audioSetup').hidden = true;
    $('makeBook').hidden = true;
    $('sourceLabel').hidden = !paired;
    $('drop').textContent = (folderName ? folderName + ' · ' : '') + tr('已选择 {} 本绘本', batch.length);
    const lines = batch.slice(0, 30).map(b => (b.mp3 ? '♪ ' : '□ ') + b.title);
    if (batch.length > 30) lines.push(tr('… 另有 {} 本', batch.length - 30));
    $('batchList').hidden = false;
    $('batchList').style.whiteSpace = 'pre-line';
    $('batchList').style.maxHeight = '28vh';
    $('batchList').style.overflow = 'auto';
    $('batchList').textContent = lines.join('\n');
    $('steps').textContent = tr('批量模式 · 共 {} 本', batch.length) + tr('（{} 本含配音）', paired);
    $('summary').textContent = (leftover ? tr('另有 {} 个未配对的 MP3 将跳过。', leftover) : '') +
      (ignored ? tr('已忽略 {} 个其他文件。', ignored) : '') +
      tr(' 确认系列和版式后点击批量导入。');
    if (!$('seriesInput').value.trim()) $('seriesInput').value = folderName || tr('我的绘本');
    $('save').textContent = tr('批量导入 {} 本', batch.length);
    $('save').classList.add('primary');
    $('save').disabled = false;
    return;
  }
  batch = [];
  $('nameLabel').hidden = false;
  $('nameInput').required = true;
  $('batchList').hidden = true;
  const pdfFile = docs[0]?.file, mp3File = tracks[0]?.file;
  if (pdfFile && pdf && pdf !== pdfFile) mp3 = null;
  pdf = pdfFile || pdf;
  mp3 = mp3File || mp3;
  audioStep();
  $('drop').textContent = [pdf?.name || tr('请添加 PDF'), mp3?.name || tr('可继续添加 MP3')].join(' · ');
  if (!pdfFile) return describe();
  if (!$('seriesInput').value.trim()) $('seriesInput').value = folderName || tr('我的绘本');
  $('steps').textContent = tr('1　检查文件和版式…');
  const token = ++scan;
  counts = null;
  $('makeBook').disabled = $('save').disabled = true;
  $('nameInput').value = pdf.name.slice(0, -4);
  $('summary').textContent = tr('正在检查重复并识别版式…');
  const data = new FormData();
  data.set('pdf', pdf);
  try {
    const result = await post('inspect', data);
    if (token !== scan) return;
    ocrPages = result.ocrPages;
    counts = result.counts;
    describe();
    $('makeBook').disabled = $('save').disabled = false;
  } catch (e) {
    if (token === scan) { $('steps').textContent = tr('1　请重新选择文件'); $('summary').textContent = ''; $('problem').textContent = e.message; }
  }
}
$('details').onsubmit = async e => {
  e.preventDefault();
  if (batch.length && !editing) {
    const queue = batch.slice();
    const series = $('seriesInput').value.trim() || tr('我的绘本');
    const level = $('levelInput').value.trim();
    const layout = $('layout').value;
    const audioSource = $('details').elements.audioSource.value;
    const prog = $('batchProgress');
    prog.hidden = false;
    prog.max = queue.length;
    prog.value = 0;
    $('details').inert = true;
    $('save').disabled = $('cancel').disabled = true;
    let ok = 0, lastId = null;
    const notes = [];
    for (let i = 0; i < queue.length; i++) {
      const item = queue[i];
      $('problem').textContent = '';
      $('summary').textContent = tr('正在导入 ') + (i + 1) + ' / ' + queue.length + ' · ' + item.title;
      const data = new FormData();
      data.set('title', item.title);
      data.set('series', series);
      if (level) data.set('level', level);
      data.set('layout', layout);
      data.set('pdf', item.pdf);
      if (item.mp3) { data.set('audio', item.mp3); data.set('audioSource', audioSource); }
      try {
        const res = await post('import', data);
        if (res.conflict) notes.push(item.title + '：' + tr('同系列已存在，已跳过'));
        else { ok++; lastId = res.id; }
      } catch (err) {
        notes.push(item.title + '：' + err.message);
      }
      prog.value = i + 1;
    }
    await refresh(lastId);
    $('details').inert = false;
    $('cancel').disabled = false;
    batch = [];
    if (!notes.length) {
      $('editor').close();
    } else {
      $('summary').textContent = tr('批量导入完成：成功 {} 本', ok) + tr('，跳过或失败 {} 本。', notes.length);
      $('batchList').textContent = notes.join('\n');
      $('save').disabled = true;
    }
    return;
  }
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
  }
  if (!await permissions.init()) return;
  await learning.init(state.scope);
  $('openPlan').hidden=false;
  $('manageMenu').hidden = !state.parent || state.readOnly;
  if (state.portal) {
    $('library').hidden=false;
    $('manageMenu').open=true;
    $('portalHelp').textContent=tr('选择读者管理档案与每日目标。打开「家长管理」可备份或恢复全部学习记录。');
    return;
  }
  $('openDictation').hidden=$('notebook').hidden=false;
  if (!state.parent) {
    $('openPlan').textContent=tr('学习计划');
    $('goalSettings').hidden=$('backupSettings').hidden=true;
  }
  $('libraryName').textContent = state.demo ? tr('示例书库') : (state.name === 'library' ? tr('我的书库') : state.name);
  $('dismiss').textContent = state.setup ? tr('先看示例') : tr('取消');
  $('edit').hidden = state.demo;
  for (const id of ['switch','environment','newBook','shareBtn','checkUpdate']) $(id).hidden = !state.parent;
  $('manageMenu').hidden = !state.parent || state.readOnly;
  if (state.readOnly || state.portal) { $('shareBtn').hidden = true; $('checkUpdate').hidden = true; }
  if (state.portal) $('manageMenu').open = true;
  if (state.readOnly) {
    $('family').hidden = false;
    $('family').textContent=location.protocol==='https:'?tr('家庭书库 · HTTPS'):tr('家庭书库 · HTTP 未加密');
  }
  if (state.setup && state.parent) $('picker').showModal();
  await refresh();
}
(() => {
  const dlg = $('shareDialog');
  if (!dlg) return;
  let lastData = null;
  function renderShare(data) {
    lastData = data;
    $('shareError').textContent = '';
    $('shareOff').hidden = !!data.active;
    $('shareOn').hidden = !data.active;
    $('shareBtn').textContent = data.active ? tr('手机/平板 · 已开启') : tr('手机/平板阅读');
    if (!data.active) return;
    const sel = $('shareUrlSelect');
    sel.replaceChildren(...data.urls.map(u => new Option(u, u)));
    $('sharePass').textContent = data.password || '';
    $('shareTlsNote').textContent = data.tls
      ? tr('已启用 HTTPS，安装并信任家庭根证书后可在手机上逐页跟读录音。')
      : tr('当前为 HTTP，适合听读与同步。如需在手机上跟读录音，请配置家庭 HTTPS 证书。');
    updateQr();
  }
  function updateQr() {
    const u = $('shareUrlSelect').value;
    const svg = lastData?.qrs?.[u] || '';
    $('shareQr').hidden = !svg;
    if (svg) $('shareQr').src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
  }
  $('shareUrlSelect').onchange = updateQr;
  $('shareBtn').onclick = async () => {
    dlg.showModal();
    $('shareError').textContent = '';
    try { renderShare(await post('share-status')); }
    catch (e) { $('shareError').textContent = e.message; }
  };
  $('shareStart').onclick = async () => {
    $('shareStart').disabled = true;
    $('shareError').textContent = '';
    try {
      const form = new FormData();
      const pw = $('sharePasswordInput').value.trim();
      if (pw) form.set('password', pw);
      renderShare(await post('share-start', form));
    } catch (e) { $('shareError').textContent = e.message; }
    finally { $('shareStart').disabled = false; }
  };
  $('shareStop').onclick = async () => {
    $('shareStop').disabled = true;
    try { renderShare(await post('share-stop')); }
    catch (e) { $('shareError').textContent = e.message; }
    finally { $('shareStop').disabled = false; }
  };
  async function copyText(text, btn) {
    try {
      await navigator.clipboard.writeText(text);
      const old = btn.textContent;
      btn.textContent = tr('已复制');
      setTimeout(() => { btn.textContent = old; }, 1200);
    } catch { $('shareError').textContent = tr('请手动选中并复制。'); }
  }
  $('copyShareUrl').onclick = () => copyText($('shareUrlSelect').value, $('copyShareUrl'));
  $('copySharePass').onclick = () => copyText($('sharePass').textContent, $('copySharePass'));
  $('closeShare').onclick = () => dlg.close();
})();
(() => {
  const dlg = $('exportDialog');
  if (!dlg) return;
  let exportTargets = [];
  let exportName = 'openstoryreader-books';
  function openExport(list, label) {
    if (!list.length) return;
    exportTargets = list;
    exportName = label || 'openstoryreader-books';
    const withCues = list.filter(hasCues).length;
    $('exportSummary').textContent = tr('当前范围：') + exportName + tr(' · 共 {} 本', list.length) +
      tr('（其中 {} 本含翻页时间）', withCues);
    $('exportGroupCues').disabled = !withCues;
    $('exportStatus').className = 'muted';
    $('exportStatus').textContent = '';
    dlg.showModal();
  }
  $('exportGroupBtn').onclick = () => {
    const label = $('search').value.trim() || $('level').selectedOptions[0]?.textContent || tr('全部绘本');
    openExport(visibleBooks, label);
  };
  if ($('bulkExportBtn')) $('bulkExportBtn').onclick = () => {
    const list = visibleBooks.filter(b => selectedBooks.has(b.id));
    openExport(list, tr('已选绘本'));
  };
  async function runExport(mode) {
    const ids = exportTargets.map(b => b.id);
    const label = exportName;
    $('exportGroupFull').disabled = $('exportGroupCues').disabled = true;
    $('exportStatus').className = 'muted';
    $('exportStatus').textContent = tr('正在打包 {} 本绘本，请稍候…', ids.length);
    try {
      const data = new FormData();
      data.set('generation', state.generation);
      data.set('ids', JSON.stringify(ids));
      data.set('mode', mode);
      data.set('name', label);
      const res = await fetch('/export-pack', {
        method: 'POST',
        headers: {...permissions.headers(), 'X-Reader': 'manage'},
        body: data,
      });
      const ct = res.headers.get('Content-Type') || '';
      if (!res.ok || ct.includes('application/json')) {
        const err = await res.json().catch(() => ({}));
        throw Error(serverText(err.error || '导出失败。'));
      }
      const blob = await res.blob();
      const disp = res.headers.get('Content-Disposition') || '';
      const match = disp.match(/filename="([^"]+)"/);
      const filename = match ? match[1] : (mode === 'cues' ? 'books.osr-cues.zip' : 'books.osr.zip');
      const href = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = href;
      a.download = filename;
      document.body.append(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(href), 5000);
      $('exportStatus').textContent = tr('已开始下载：') + filename;
    } catch (e) {
      $('exportStatus').className = 'warn';
      $('exportStatus').textContent = e.message;
    } finally {
      $('exportGroupFull').disabled = false;
      $('exportGroupCues').disabled = !exportTargets.some(hasCues);
    }
  }
  $('exportGroupFull').onclick = () => runExport('full');
  $('exportGroupCues').onclick = () => runExport('cues');
  $('closeExport').onclick = () => dlg.close();
})();
(() => {
  const dlg = $('batchAlignDialog');
  if (!dlg) return;
  let poll = null;
  let alignTargets = [];
  function currentCandidates() {
    const overwrite = !!$('batchAlignOverwrite')?.checked;
    return alignTargets.filter(b => b.hasAudio && (overwrite || !hasCues(b)));
  }
  function render(job) {
    const running = !!job.running;
    $('startBatchAlign').disabled = running || !currentCandidates().length;
    if ($('batchAlignOverwrite')) $('batchAlignOverwrite').disabled = running;
    $('stopBatchAlign').hidden = !running;
    const prog = $('batchAlignProgress');
    if (job.total > 0) {
      prog.hidden = false;
      prog.max = job.total;
      prog.value = job.done || 0;
    } else {
      prog.hidden = true;
    }
    const lines = [serverText(job.message || '')].filter(Boolean);
    if (job.failed?.length) lines.push(...job.failed.slice(0, 10));
    $('batchAlignStatus').style.whiteSpace = 'pre-line';
    $('batchAlignStatus').textContent = lines.join('\n') || tr('后台逐本生成候选时间草稿，完成后可打开绘本快速复核并发布。可关闭本窗口继续阅读。');
    clearTimeout(poll);
    if (running && dlg.open) poll = setTimeout(check, 1200);
  }
  async function check() {
    try { render(await post('batch-align-status')); }
    catch (e) { $('batchAlignStatus').textContent = e.message; }
  }
  function openAlign(list) {
    alignTargets = list;
    const pending = list.filter(b => b.hasAudio && !hasCues(b)).length;
    const withAudio = list.filter(b => b.hasAudio).length;
    if ($('batchAlignOverwrite')) $('batchAlignOverwrite').checked = pending === 0 && withAudio > 0;
    $('batchAlignSummary').textContent = tr('当前选择中有 {} 本待对齐的有声绘本（共 {} 本含音频）。', pending, withAudio);
    dlg.showModal();
    check();
  }
  $('batchAlignBtn').onclick = () => openAlign(visibleBooks);
  if ($('bulkAlignBtn')) $('bulkAlignBtn').onclick = () => openAlign(visibleBooks.filter(b => selectedBooks.has(b.id)));
  if ($('batchAlignOverwrite')) $('batchAlignOverwrite').onchange = () => {
    $('startBatchAlign').disabled = !currentCandidates().length;
  };
  $('startBatchAlign').onclick = async () => {
    const ids = currentCandidates().map(b => b.id);
    const data = new FormData();
    data.set('ids', JSON.stringify(ids));
    if ($('batchAlignOverwrite')?.checked) data.set('overwrite', 'yes');
    $('startBatchAlign').disabled = true;
    try { render(await post('batch-align', data)); }
    catch (e) { $('batchAlignStatus').textContent = e.message; $('startBatchAlign').disabled = false; }
  };
  $('stopBatchAlign').onclick = async () => {
    $('stopBatchAlign').disabled = true;
    try { render(await post('batch-align-stop')); }
    catch (e) { $('batchAlignStatus').textContent = e.message; }
    finally { $('stopBatchAlign').disabled = false; }
  };
  $('closeBatchAlign').onclick = () => { clearTimeout(poll); dlg.close(); };
  dlg.onclose = () => clearTimeout(poll);
})();
(() => {
  if ($('organizeMenuBtn')) $('organizeMenuBtn').onclick = () => {
    $('manageMenu').open = false;
    setOrganizing(!organizing);
  };
  if ($('bulkExit')) $('bulkExit').onclick = () => setOrganizing(false);
  if ($('bulkClear')) $('bulkClear').onclick = () => { selectedBooks.clear(); shelf(true); };
  if ($('bulkSelectAll')) $('bulkSelectAll').onclick = () => {
    for (const item of visibleBooks.slice(0, shelfLimit)) selectedBooks.add(item.id);
    shelf(true);
  };
  const editDlg = $('batchEditDialog'), delDlg = $('batchDeleteDialog');
  if (editDlg) {
    $('bulkEditBtn').onclick = () => {
      for (const key of ['series', 'level']) {
        const values = new Set(catalog.filter(b => key === 'series' || b.levelSet).map(b => b[key]));
        $(key + 'Options').replaceChildren(...[...values].map(v => new Option(v, v)));
      }
      $('batchEditForm').reset();
      $('batchEditError').textContent = '';
      $('batchEditSummary').textContent = tr('将修改选中的 {} 本绘本。', selectedBooks.size);
      editDlg.showModal();
    };
    $('closeBatchEdit').onclick = () => editDlg.close();
    $('batchEditForm').onsubmit = async e => {
      e.preventDefault();
      $('batchEditError').textContent = '';
      $('saveBatchEdit').disabled = true;
      try {
        const data = new FormData();
        data.set('ids', JSON.stringify([...selectedBooks]));
        data.set('series', $('batchSeriesInput').value.trim());
        data.set('level', $('batchLevelInput').value.trim());
        if ($('batchClearLevel').checked) data.set('clearLevel', 'yes');
        const res = await post('batch-edit', data);
        editDlg.close();
        await refresh();
        showToast(tr('已更新 {} 本绘本的系列/级别。', res.updated?.length || 0));
      } catch (err) {
        $('batchEditError').textContent = err.message;
      } finally {
        $('saveBatchEdit').disabled = false;
      }
    };
  }
  if (delDlg) {
    $('bulkDeleteBtn').onclick = () => {
      const list = visibleBooks.filter(b => selectedBooks.has(b.id));
      $('batchDeleteError').textContent = '';
      $('batchDeleteSummary').textContent = tr('将永久删除以下 {} 本绘本及其音频和翻页记录，此操作无法撤销：', list.length);
      $('batchDeleteList').textContent = list.map(b => `${b.id} · ${cleanTitle(b.title)}`).join('\n');
      delDlg.showModal();
    };
    $('closeBatchDelete').onclick = () => delDlg.close();
    $('confirmBatchDelete').onclick = async () => {
      $('batchDeleteError').textContent = '';
      $('confirmBatchDelete').disabled = true;
      try {
        const data = new FormData();
        data.set('ids', JSON.stringify([...selectedBooks]));
        const res = await post('batch-delete', data);
        for (const id of res.deleted || []) selectedBooks.delete(id);
        delDlg.close();
        await refresh();
        showToast(tr('已删除 {} 本绘本。', res.deleted?.length || 0));
      } catch (err) {
        $('batchDeleteError').textContent = err.message;
      } finally {
        $('confirmBatchDelete').disabled = false;
      }
    };
  }
})();
(() => {
  const btn = $('checkUpdate'), out = $('updateStatus');
  if (!btn) return;
  btn.onclick = async () => {
    btn.disabled = true;
    out.textContent = tr('正在检查更新…');
    try {
      const info = await post('check-update');
      if (info.hasUpdate) {
        const link = document.createElement('a');
        link.href = info.url;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        link.textContent = tr('前往下载 v{}', info.latest);
        out.replaceChildren(document.createTextNode(tr('发现新版 ') + 'v' + info.latest + ' · '), link);
      } else {
        out.textContent = tr('已是最新版 (v{})', info.current);
      }
    } catch (e) { out.textContent = e.message; }
    finally { btn.disabled = false; }
  };
})();
