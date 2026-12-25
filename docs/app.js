/* 安全培训 · 学习控制台 — landing page interactions (vanilla JS, no dependencies) */
(function () {
  'use strict';
  document.documentElement.classList.add('js');
  var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  /* ---------- nav scroll state + back to top + active link ---------- */
  var nav = $('#nav'), toTop = $('#toTop');
  var sectionIds = ['features', 'showcase', 'modes', 'download', 'start', 'faq'];
  function onScroll() {
    var y = window.scrollY || window.pageYOffset || 0;
    nav.classList.toggle('scrolled', y > 24);
    toTop.classList.toggle('show', y > 620);
    var current = '';
    for (var i = 0; i < sectionIds.length; i++) {
      var el = document.getElementById(sectionIds[i]);
      if (el && el.getBoundingClientRect().top <= Math.max(180, window.innerHeight * 0.32)) current = sectionIds[i];
    }
    $$('#navLinks a').forEach(function (a) { a.classList.toggle('active', a.getAttribute('href') === '#' + current); });
  }
  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();
  toTop.addEventListener('click', function () { window.scrollTo({ top: 0, behavior: reduceMotion ? 'auto' : 'smooth' }); });

  /* ---------- mobile menu ---------- */
  var menuBtn = $('#menuBtn'), navLinks = $('#navLinks');
  function closeMenu() { navLinks.classList.remove('open'); nav.classList.remove('menu-open'); menuBtn.setAttribute('aria-expanded', 'false'); }
  menuBtn.addEventListener('click', function (e) {
    e.stopPropagation();
    var open = navLinks.classList.toggle('open');
    nav.classList.toggle('menu-open', open);
    menuBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
  });
  navLinks.addEventListener('click', function (e) { if (e.target.closest('a')) closeMenu(); });
  document.addEventListener('click', function (e) { if (navLinks.classList.contains('open') && !navLinks.contains(e.target) && e.target !== menuBtn && !menuBtn.contains(e.target)) closeMenu(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeMenu(); });

  /* ---------- reveal on scroll ---------- */
  var reveals = $$('.reveal');
  if (reduceMotion || !('IntersectionObserver' in window)) {
    reveals.forEach(function (el) { el.classList.add('in'); });
  } else {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); } });
    }, { threshold: 0.1, rootMargin: '0px 0px -36px 0px' });
    reveals.forEach(function (el) { io.observe(el); });
  }

  /* ---------- FAQ accordion (only one open at a time) ---------- */
  $$('.faq details').forEach(function (d) {
    d.addEventListener('toggle', function () {
      if (!d.open) return;
      $$('.faq details').forEach(function (other) { if (other !== d && other.open) other.open = false; });
    });
  });

  /* ---------- copy buttons ---------- */
  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(text).then(function () { return true; }).catch(function () { return fallbackCopy(text); });
    }
    return Promise.resolve(fallbackCopy(text));
  }
  function fallbackCopy(text) {
    var ta = document.createElement('textarea');
    ta.value = text; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.top = '-9999px'; ta.style.opacity = '0';
    document.body.appendChild(ta); ta.select();
    var ok = false; try { ok = document.execCommand('copy'); } catch (_e) { ok = false; }
    document.body.removeChild(ta); return ok;
  }
  var copySha = $('#copySha');
  if (copySha) copySha.addEventListener('click', function () {
    var text = $('#shaText').textContent.trim();
    copyText(text).then(function (ok) {
      copySha.classList.toggle('copied', ok);
      copySha.setAttribute('title', ok ? '已复制' : '复制失败，请手动选择');
      copySha.innerHTML = ok ? '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.2 4.2L19 6.8"/></svg>' : '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16.2v.2"/></svg>';
      setTimeout(function () { copySha.classList.remove('copied'); copySha.setAttribute('title', '复制校验值'); copySha.innerHTML = '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15H4a1 1 0 01-1-1V4a1 1 0 011-1h10a1 1 0 011 1v1"/></svg>'; }, 1900);
    });
  });
  var copyCmd = $('#copyCmd');
  if (copyCmd) copyCmd.addEventListener('click', function () {
    var text = $('#cmdBlock').innerText.replace(/\u00a0/g, ' ').trim();
    var label = copyCmd.querySelector('span');
    copyText(text).then(function (ok) {
      copyCmd.classList.toggle('copied', ok); if (label) label.textContent = ok ? '已复制' : '复制失败';
      setTimeout(function () { copyCmd.classList.remove('copied'); if (label) label.textContent = '复制'; }, 1900);
    });
  });

  /* ---------- interactive modes ---------- */
  var ICON_FLASH = '<svg viewBox="0 0 24 24" width="28" height="28" fill="currentColor"><path d="M13 2L4.5 13.5H11L10 22l8.5-11.5H12L13 2z"/></svg>';
  var ICON_TREND = '<svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M4 18V9M4 18h16"/><path d="M8 14l3-3 3 2 4-5"/></svg>';
  var ICON_CLOCK = '<svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12.5" r="8"/><path d="M12 8.5v4.2l2.8 1.8M9.5 2.5h5"/></svg>';
  var MODES = {
    direct: {
      color: 'amber', icon: ICON_FLASH, badgeClass: 'amber', title: '直接模式', badge: '推荐 · 实测可用', tag: '一次报满，几秒完成',
      desc: '在当前进度基础上，一次上报到课件总时长并标记完成，随即上报学时点。整个过程通常只需几秒，适合想尽快完成学习任务的场景。',
      time: '几秒', req: '约 2 次 / 课件', mid: '不产生', label: '执行示意 · 直接模式', sub: '一次提交完整时长并标记完成'
    },
    fast: {
      color: 'blue', icon: ICON_TREND, badgeClass: 'blue', title: '快速渐进', badge: '留下中间记录', tag: '按片累计，短暂间隔',
      desc: '按设定的每片时长逐段累计上报，每片之间可自定义等待间隔。既能留下中间学习记录，又不必真的等待完整视频时长。',
      time: '几秒 ~ 数十秒', req: '每片 1 次 addRecord', mid: '有 · 每片累计', label: '执行示意 · 快速渐进', sub: '每 180 秒一片，短暂间隔连续上报'
    },
    realtime: {
      color: 'teal', icon: ICON_CLOCK, badgeClass: 'teal', title: '拟真渐进', badge: '最接近正常播放', tag: '每片按真实观看秒数等待',
      desc: '同样按片累计上报，但每一片之间按真实观看秒数等待，整体节奏最接近正常视频播放，适合更看重记录自然度的场景。',
      time: '约等于剩余时长', req: '每片 1 次 addRecord', mid: '有 · 按真实时间', label: '执行示意 · 拟真渐进', sub: '每 180 秒一片，按真实秒数等待'
    }
  };
  var stage = $('#modeStage');
  var demoFill = $('#demoFill'), demoMarker = $('#demoMarker'), demoLog = $('#demoLog'), dcPct = $('#dcPct'), dcSub = $('#dcSub');
  var timers = [], modeVisible = false, currentMode = 'direct', loopTimer = null;
  function clearTimers() { timers.forEach(clearTimeout); timers = []; if (loopTimer) { clearTimeout(loopTimer); loopTimer = null; } }
  function addLog(text, cls) {
    var row = document.createElement('div'); if (cls) row.className = cls;
    var b = document.createElement('b'); b.textContent = '15:00:00';
    var sp = document.createElement('span'); sp.textContent = text;
    row.appendChild(b); row.appendChild(sp); demoLog.appendChild(row);
    while (demoLog.children.length > 3) demoLog.removeChild(demoLog.firstElementChild);
  }
  function setBar(pct, pctText) {
    demoFill.style.width = pct + '%'; demoMarker.style.left = pct + '%'; dcPct.textContent = pctText || (pct + '%');
  }
  function resetDemo(mode) {
    var m = MODES[mode];
    demoLog.innerHTML = '';
    var first = document.createElement('div');
    var b = document.createElement('b'); b.textContent = '15:00:00';
    var sp = document.createElement('span'); sp.textContent = '开始处理：示例课程 / 应急管理与风险识别';
    first.appendChild(b); first.appendChild(sp); demoLog.appendChild(first);
    dcSub.textContent = m.sub; setBar(0, '0%');
  }
  function playMode(mode) {
    clearTimers();
    resetDemo(mode);
    var m = MODES[mode];
    if (reduceMotion) { setBar(100, '100%'); dcSub.textContent = '演示完成（已开启减少动态效果）'; addLog('✓ 回查确认：studySecond=1283 / finishCourseWare=1', 'ok'); return; }
    var at = function (delay, fn) { timers.push(setTimeout(fn, delay)); };
    if (mode === 'direct') {
      at(280, function () { dcSub.textContent = '正在提交完整学习进度…'; addLog('▸ addRecord：studySecond=1283 finish=1', ''); });
      at(690, function () { setBar(100, '100%'); dcSub.textContent = '已提交 · 正在回查服务端进度'; addLog('✓ addRecord 成功，接着上报学时点', 'ok'); });
      at(1110, function () { addLog('✓ overtCourseWarePoint：maxStudySecond=1283', 'ok'); });
      at(1530, function () { dcSub.textContent = '回查确认：studySecond=1283 / finishCourseWare=1'; addLog('✓ 回查确认：studySecond=1283 / finish=1', 'ok'); });
    } else if (mode === 'fast') {
      var fp = [25, 50, 75, 100], fd = [520, 1120, 1720, 2320];
      fp.forEach(function (p, i) {
        at(fd[i], function () {
          setBar(p, p + '%');
          if (p < 100) { addLog('· 第 ' + (i + 1) + ' 片已上报：累计进度 ' + p + '%', ''); }
          else { dcSub.textContent = '全时长已上报，正在上报学时点并回查…'; addLog('✓ 达到全时长，上报 overtCourseWarePoint', 'ok'); }
        });
      });
      at(2720, function () { addLog('✓ 回查确认：studySecond=1283 / finishCourseWare=1', 'ok'); dcSub.textContent = '回查确认：studySecond=1283 / finishCourseWare=1'; });
    } else {
      var rp = [25, 50, 75, 100], rd = [620, 1520, 2420, 3320];
      rp.forEach(function (p, i) {
        at(rd[i], function () {
          setBar(p, p + '%');
          if (p < 100) { addLog('⌛ 等待 ' + 180 + ' 秒观看节奏 · 累计进度 ' + p + '%', ''); }
          else { dcSub.textContent = '全时长已上报，正在上报学时点并回查…'; addLog('✓ 达到全时长，上报 overtCourseWarePoint', 'ok'); }
        });
      });
      at(3720, function () { addLog('✓ 回查确认：studySecond=1283 / finishCourseWare=1', 'ok'); dcSub.textContent = '回查确认：studySecond=1283 / finishCourseWare=1'; });
    }
    var replayAt = mode === 'direct' ? 5200 : (mode === 'fast' ? 6300 : 7200);
    loopTimer = setTimeout(function () { if (modeVisible) playMode(currentMode); }, replayAt);
  }
  function applyMode(mode) {
    var m = MODES[mode]; if (!m) return;
    currentMode = mode; stage.setAttribute('data-mode', mode);
    $$('.mode-tab').forEach(function (b) { var on = b.getAttribute('data-mode') === mode; b.classList.toggle('active', on); b.setAttribute('aria-selected', on ? 'true' : 'false'); });
    var ico = $('#stageIco'); ico.className = 'stage-ico ' + m.color; ico.innerHTML = m.icon;
    $('#stageTitle').textContent = m.title;
    var badge = $('#stageBadge'); badge.className = 'stage-badge ' + m.badgeClass; badge.textContent = m.badge;
    $('#stageTag').textContent = m.tag; $('#stageDesc').textContent = m.desc;
    $('#mTime').textContent = m.time; $('#mReq').textContent = m.req; $('#mMid').textContent = m.mid; $('#demoLabel').textContent = m.label;
    playMode(mode);
  }
  $$('.mode-tab').forEach(function (btn) { btn.addEventListener('click', function () { applyMode(btn.getAttribute('data-mode')); }); });
  if ('IntersectionObserver' in window && stage) {
    var mo = new IntersectionObserver(function (entries) { entries.forEach(function (en) { modeVisible = en.isIntersecting; if (modeVisible) { playMode(currentMode); } else { clearTimers(); } }); }, { threshold: 0.18 });
    mo.observe(stage);
  } else { modeVisible = true; playMode('direct'); }
})();
