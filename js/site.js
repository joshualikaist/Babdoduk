(function () {
  var STR = window.BABDODUK_STR || { ko: {}, en: {} };

  function applyLang(lang) {
    if (lang !== 'en') lang = 'ko';
    document.documentElement.lang = lang;
    try { localStorage.setItem('babdoduk-lang', lang); } catch (e) {}
    var T = STR[lang] || {};
    if (T.docTitle !== undefined) document.title = T.docTitle;
    document.querySelectorAll('[data-i18n]').forEach(function (el) {
      var k = el.getAttribute('data-i18n');
      if (T[k] !== undefined) el.textContent = T[k];
    });
    document.querySelectorAll('[data-i18n-html]').forEach(function (el) {
      var k = el.getAttribute('data-i18n-html');
      if (T[k] !== undefined) el.innerHTML = T[k];
    });
    document.querySelectorAll('[data-i18n-aria-key]').forEach(function (el) {
      var k = el.getAttribute('data-i18n-aria-key');
      if (T[k] !== undefined) el.setAttribute('aria-label', T[k]);
    });
    document.querySelectorAll('[data-i18n-alt]').forEach(function (el) {
      var k = el.getAttribute('data-i18n-alt');
      if (T[k] !== undefined) el.setAttribute('alt', T[k]);
    });
    var navInner = document.getElementById('siteNavInner');
    if (navInner && T['nav.navAria']) navInner.setAttribute('aria-label', T['nav.navAria']);
    var sp = document.getElementById('scrollProgressWrap');
    if (sp && T['a11y.scrollProgress']) sp.setAttribute('aria-label', T['a11y.scrollProgress']);
    try {
      document.dispatchEvent(new CustomEvent('babdoduk-lang', { detail: lang }));
    } catch (e) {}
  }
  window.babdodukApplyLang = applyLang;
  window.babdodukGetLang = function () {
    return document.documentElement.lang === 'en' ? 'en' : 'ko';
  };
  var school = new URLSearchParams(location.search).get('school');
  var isHome = !!document.getElementById('schoolEntry');
  const seoulCampuses = {
    snu: {
      map: 'https://map.snu.ac.kr/web/main.action',
      notices: 'https://www.snu.ac.kr/snunow/events',
      dining: 'https://snuco.snu.ac.kr/foodmenu/',
      halls: ["63", "109", "75-1", "301", "302", "220"],
      weekly: true
    },
    yonsei: {
      map: 'https://admission.yonsei.ac.kr/seoul/upload/guide/20231230095301glgpca.pdf#page=62',
      notices: 'https://www.yonsei.ac.kr/sc/254/subview.do',
      dining: 'https://www.yonsei.ac.kr/sc/366/subview.do',
      halls: ["207"],
      weekly: false
    },
    korea: {
      map: 'https://www.korea.ac.kr/campusMap/ko/view.do',
      notices: 'https://www.korea.ac.kr/ko/566/subview.do',
      dining: 'https://www.korea.ac.kr/ko/508/subview.do',
      halls: ["A1", "A2"],
      weekly: true
    },
    skku: {
      map: 'https://www.skku.edu/skku/about/campusInfo/campusMap.do',
      notices: 'https://www.skku.edu/skku/campus/skk_comm/notice01.do',
      dining: 'https://www.skku.edu/skku/campus/support/welfare_11.do',
      halls: ["1", "33", "20"],
      weekly: true
    },
    sogang: {
      map: 'https://admission3.sogang.ac.kr/upload/GUIDES/20231211100655A3C6GB.pdf#page=18',
      notices: 'https://www.sogang.ac.kr/ko/story/notification-general',
      dining: 'https://www.sogang.ac.kr/ko/menu-life-info',
      halls: ["BW"],
      weekly: true
    },
    hanyang: {
      map: 'https://www.hanyang.ac.kr/documents/20122/223827120/map_seoul_kor.pdf/c488e526-760d-0827-ecac-36b746ae24bd?download=true&t=1772521578173',
      notices: 'https://www.hanyang.ac.kr/notice_all',
      dining: 'https://fnb.hanyang.ac.kr/fnbmMdMenu',
      halls: ["105", "401", "804", "204"],
      weekly: true
    },
  };
  const partners = ['cnu', 'hanbat', 'hannam', ...Object.keys(seoulCampuses)];
  if (isHome && location.pathname.endsWith('/') && school === null) {
    try { school = localStorage.getItem('babdoduk-school'); } catch (e) {}
  } else if (isHome && (school === 'kaist' || partners.includes(school))) {
    try { localStorage.setItem('babdoduk-school', school); } catch (e) {}
  } else if (school === null) school = 'kaist';
  // A single set of routes for every school. Explicit links keep their campus even
  // when another tab has since changed the remembered school.
  const campusPages = ['index', 'choose', 'ggongbab', 'event', 'history', 'mukbang', 'privacy', 'my', 'tip', 'worldcup'];
  const sharedPage = campusPages.some(name => location.pathname.endsWith('/' + name + '.html'));
  var partner = partners.includes(school) && (isHome || sharedPage);
  window.babdodukPartner = partner;
  window.babdodukSchool = partner ? school : school === 'kaist' || !isHome ? 'kaist' : null;
  if (partner) {
    const seoul = Object.hasOwn(seoulCampuses, school) ? seoulCampuses[school] : null;
    window.babdodukSeoul = seoul;
    window.babdodukCampusMap = seoul ? seoul.map : {
      hanbat: 'https://www.hanbat.ac.kr/cyber/tour/',
      hannam: 'https://www.hannam.ac.kr/data/building.html',
      cnu: 'https://plus.cnu.ac.kr/Upl/kr/campusmap03.pdf?ver=20241120#page=1'
    }[school];
    window.babdodukNotices = seoul ? seoul.notices : {
      hanbat: 'https://www.hanbat.ac.kr/bbs/BBSMSTR_000000000050/list.do?mno=sub07_01',
      hannam: 'https://www.hannam.ac.kr/kor/community/community_01_1.html',
      cnu: 'https://plus.cnu.ac.kr/_prog/_board/?code=sub07_0701&site_dvs_cd=kr&menu_dvs_cd=0701'
    }[school];
    for (const pack of [STR.ko, STR.en]) {
      if (pack['home.campusMap']) {
        pack['home.map.title'] = pack['home.map.show'] = pack['home.campusMap'];
        pack['home.cal.all'] = pack['home.campusPrograms'];
      }
    }
    if (school !== 'cnu') {
      const prefix = seoul ? school : school === 'hanbat' ? 'hb' : 'hn';
      for (const pack of [STR.ko, STR.en]) {
        for (const key of Object.keys(pack)) {
          const [group, name] = key.split('.');
          if (['home', 'footer'].includes(group) && name.startsWith(prefix)) {
            pack[group + '.cnu' + name.slice(prefix.length)] = pack[key];
          }
        }
      }
      document.body.classList.add('school-' + school);
    }
    for (const other of partners) {
      if (other !== school) document.getElementById(other + 'FreeExtras')?.remove();
    }
    document.body.classList.add('school-cnu');
    const url = (page, suffix = '') => page + '.html?school=' + school + suffix;
    const text = key => STR[window.babdodukGetLang()][key === school ? 'nav.school.' + key : 'campus.' + key];
    const today = () => new Date(Date.now() + 9 * 3600000).toISOString().slice(0, 10);
    const validDay = day => typeof day === 'string' && /^20\d\d-\d\d-\d\d$/.test(day) &&
      Number.isFinite(Date.parse(day)) && new Date(day).toISOString().slice(0, 10) === day;
    const keyOf = group => group === 'halls' ? 'babdoduk-menu-favorites-' + school : 'babdoduk-' + school + '-' + group;
    const label = s => typeof s === 'string' && s.trim() && s.length <= 160 && !/[\r\n]/.test(s);
    const validators = {
      notes: r => r && /^[0-9a-f-]{36}$/.test(r.id) && validDay(r.date) && /^([01]\d|2[0-3]):[0-5]\d$/.test(r.time) && label(r.name) && label(r.place),
      dishes: r => r && label(r.name) && label(r.en),
      places: r => r && typeof r.code === 'string' && /^[A-Za-z0-9-]{1,12}$/.test(r.code) && label(r.name) && label(r.en),
      halls: r => typeof r === 'string' && r.startsWith(school + '-')
    };
    function read(group) {
      const list = JSON.parse(localStorage.getItem(keyOf(group)) || '[]');
      if (!Array.isArray(list) || !list.every(validators[group])) throw Error('invalid campus records');
      return list;
    }
    function list(group) {
      try { return read(group); } catch { return []; }
    }
    function change(group, item, remove = false) {
      try {
        const records = read(group);
        if (!validators[group](item)) return false;
        const same = r => group === 'places' ? r.code === item.code : group === 'dishes' ? r.name === item.name :
          group === 'halls' ? r === item : r.id === item.id;
        const next = records.filter(r => !same(r));
        if (!remove) next.unshift(item);
        localStorage.setItem(keyOf(group), JSON.stringify(next));
        return true;
      } catch { return false; }
    }
    function notes() {
      return list('notes').sort((a,b) => (a.date + a.time).localeCompare(b.date + b.time));
    }
    function el(tag, value, cls) {
      const node = document.createElement(tag);
      if (cls) node.className = cls;
      if (value) node.textContent = value;
      return node;
    }
    function link(title, href) {
      const a = el('a', title, 'campus-link');
      a.href = href;
      return a;
    }
    function noteList(items) {
      const ul = el('ul', '', 'campus-list');
      for (const item of items) {
        const li = el('li');
        const copy = el('div');
        copy.append(el('strong', item.name), el('small', item.date + ' · ' + item.time + ' · ' + item.place));
        li.append(copy, link(text('edit'), url('tip', '&edit=' + item.id)));
        ul.append(li);
      }
      return ul;
    }
    const search = dish => 'https://map.naver.com/p/search/' + encodeURIComponent(STR.ko['nav.school.' + school] + ' ' + dish);
    window.babdodukCampus = { school, search, text, url, today, validDay, list, change, notes, el, link, noteList };
    document.querySelectorAll('a[href]').forEach(function (link) {
      var href = link.getAttribute('href');
      const page = href.split('.html')[0];
      if (campusPages.includes(page) && (href === page + '.html' || href.startsWith(page + '.html#'))) {
        link.setAttribute('href', url(page, href.slice(page.length + 5)));
      } else if (href === 'https://naver.me/5NeqUPzI') {
        link.href = window.babdodukCampusMap;
        (link.querySelector('[data-i18n]') || link).dataset.i18n = 'nav.cnuMap';
      }
    });
    ['sources', 'tagline', 'unofficial'].forEach(function (key, i) {
      var item = document.querySelector('[data-i18n="footer.' + key + '"]');
      if (item) item.dataset.i18n = ['footer.cnuSources', 'footer.cnuTagline', 'footer.cnuDisclaimer'][i];
    });
  }
  var LAB_HOST = 'babdoduk-lab.vercel.app';
  var LAB_LINKS = [
    ['monthly.html', 'nav.labMonthly', '이달의 꽁밥왕'],
    ['cardnews.html', 'nav.labCards', '카드뉴스'],
    ['panel.html', 'nav.labPanel', '가상 평가단']
  ];
  var morePanel = document.getElementById('navMorePanel');
  if (partner && morePanel) {
    for (const [key,href] of [['nav.nearby', 'https://map.naver.com/p/search/' +
      encodeURIComponent(STR.ko['nav.school.' + school] + ' 맛집')], ['nav.changeSchool', '/?school=choose']]) {
      const link = document.createElement('a');
      link.className = 'nav-mega-link';
      link.dataset.i18n = key;
      link.href = href;
      if (key === 'nav.nearby') { link.target = '_blank'; link.rel = 'noreferrer'; }
      morePanel.append(link);
    }
  }
  if (!partner && location.hostname === LAB_HOST && morePanel) {
    LAB_LINKS.forEach(function (link) {
      if (morePanel.querySelector('a[href="' + link[0] + '"]')) return;
      var a = document.createElement('a');
      a.className = 'nav-mega-link';
      a.href = link[0];
      a.setAttribute('data-i18n', link[1]);
      a.textContent = link[2];
      morePanel.appendChild(a);
    });
  }
  var insta = document.getElementById('navInstagram');
  if ((partner || window.babdodukSchool === 'kaist') && insta && !document.getElementById('navMy')) {
    var signedIn = partner;
    if (!partner) try {
      for (var i = 0; i < localStorage.length; i++) {
        if (/^sb-[a-z0-9]+-auth-token$/.test(localStorage.key(i) || '')) signedIn = true;
      }
    } catch (e) {}
    var my = document.createElement('a');
    my.id = partner ? 'navCampusMy' : 'navMy';
    my.className = 'site-nav-insta site-nav-my';
    my.href = partner ? window.babdodukCampus.url('my') : 'my.html';
    my.setAttribute('data-i18n-aria-key', signedIn ? 'nav.myAria' : 'nav.loginAria');
    my.setAttribute('aria-label', signedIn ? '마이 밥도둑' : '로그인');
    if (/\/my\.html$/.test(location.pathname)) my.setAttribute('aria-current', 'page');
    my.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">' +
      '<circle cx="12" cy="8" r="4"/><path d="M4.5 20.5c0-4 3.4-6.5 7.5-6.5s7.5 2.5 7.5 6.5"/></svg>';
    insta.insertAdjacentElement('afterend', my);
  }

  var saved = 'ko';
  try { saved = localStorage.getItem('babdoduk-lang') || 'ko'; } catch (e) {}
  applyLang(saved === 'en' ? 'en' : 'ko');

  function visitInfo(loc, nav) {
    if (!/^(www\.babdodukms\.com|babdoduk-lab\.vercel\.app)$/.test(loc.hostname)) return null;
    if (nav.webdriver || nav.globalPrivacyControl || nav.doNotTrack === '1' || window.doNotTrack === '1') return null;
    var off = false;
    try {
      var opt = new URLSearchParams(loc.search).get('nocount');
      if (opt === '1') localStorage.setItem('babdoduk-nocount', '1');
      if (opt === '0') localStorage.removeItem('babdoduk-nocount');
      off = localStorage.getItem('babdoduk-nocount') === '1';
    } catch (e) {}
    if (off) return null;
    var page = (loc.pathname.split('/').pop() || 'index').replace(/\.html$/, '') || 'index';
    if (!/^[a-z0-9]+(-[a-z0-9]+)*$/.test(page) || page === 'panel' || page === 'monthly') return null;
    var ua = nav.userAgent || '';
    var tablet = /iPad|Tablet/i.test(ua) || (/Macintosh/.test(ua) && nav.maxTouchPoints > 1) ||
      (/Android/.test(ua) && !/Mobile/.test(ua));
    var device = tablet ? 'tablet' : /Mobi|iPhone|iPod|Android/i.test(ua) ? 'phone' : 'computer';
    return { page: page, lang: document.documentElement.lang === 'en' ? 'en' : 'ko', device: device };
  }
  window.BabdodukVisit = { info: visitInfo };
  var visit = null;
  try { visit = visitInfo(location, navigator); } catch (e) {}
  if (visit && navigator.sendBeacon) {
    var sendVisit = function () {
      try { navigator.sendBeacon('/api/visit', JSON.stringify(visit)); } catch (e) {}
    };
    if (document.readyState === 'complete') sendVisit();
    else window.addEventListener('load', sendVisit, { once: true });
  }

  var drawerBtn = document.getElementById('navDrawerToggle');
  var drawer = document.getElementById('siteNavLinks');
  if (drawerBtn && drawer) {
    var backdrop = document.createElement('div');
    backdrop.className = 'nav-drawer-backdrop';
    backdrop.hidden = true;
    document.body.appendChild(backdrop);
    var isOpen = function () { return drawerBtn.getAttribute('aria-expanded') === 'true'; };
    var setDrawer = function (open, focusBack) {
      var nav = document.querySelector('.site-nav');
      if (open && nav) {
        var top = Math.round(nav.querySelector('.site-nav-inner').getBoundingClientRect().bottom);
        document.documentElement.style.setProperty('--nav-drawer-top', top + 'px');
      }
      document.documentElement.classList.toggle('nav-drawer-open', open);
      backdrop.hidden = !open;
      drawerBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
      var key = open ? 'nav.menuClose' : 'nav.menuOpen';
      drawerBtn.setAttribute('data-i18n-aria-key', key);
      var label = (STR[window.babdodukGetLang()] || {})[key];
      if (label) drawerBtn.setAttribute('aria-label', label);
      if (open) {
        var first = drawer.querySelector('[aria-current="page"]') || drawer.querySelector('a');
        if (first) first.focus();
      } else if (focusBack) {
        drawerBtn.focus();
      }
    };
    drawerBtn.addEventListener('click', function (e) {
      e.stopPropagation();
      setDrawer(!isOpen());
    });
    backdrop.addEventListener('click', function () { setDrawer(false, true); });
    drawer.addEventListener('click', function (e) {
      if (e.target.closest && e.target.closest('a')) setDrawer(false);
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && isOpen()) setDrawer(false, true);
    });
    document.addEventListener('focusin', function (e) {
      if (isOpen() && !drawer.contains(e.target) && e.target !== drawerBtn) setDrawer(false);
    });
    var phone = window.matchMedia ? window.matchMedia('(max-width: 520px)') : null;
    if (phone && phone.addEventListener) {
      phone.addEventListener('change', function () { if (!phone.matches && isOpen()) setDrawer(false); });
    }
  }
  var langBtnEl = document.getElementById('langToggle');
  if (langBtnEl) {
    langBtnEl.addEventListener('click', function () {
      applyLang(window.babdodukGetLang() === 'ko' ? 'en' : 'ko');
    });
  }

  var bar = document.getElementById('scrollProgressBar');
  var wrap = bar && bar.parentElement;
  var queued = false, shownPct = -1;
  function update() {
    queued = false;
    var el = document.documentElement;
    var total = el.scrollHeight - el.clientHeight;
    var pct = total <= 0 ? 0 : (el.scrollTop / total) * 100;
    bar.style.width = pct + '%';
    var rounded = Math.round(pct);
    if (wrap && rounded !== shownPct) { wrap.setAttribute('aria-valuenow', String(rounded)); shownPct = rounded; }
  }
  function onScroll() {
    if (!bar || queued) return;
    queued = true;
    requestAnimationFrame(update);
  }
  window.addEventListener('scroll', onScroll, { passive: true });
  window.addEventListener('resize', onScroll);
  if (bar) update();

  var navHome = document.getElementById('navHome');
  if (navHome) {
    navHome.addEventListener('click', function (e) {
      if (navHome.getAttribute('href') === '#') {
        e.preventDefault();
        var still = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        window.scrollTo({ top: 0, behavior: still ? 'auto' : 'smooth' });
      }
    });
  }

  document.querySelectorAll('[data-mega]').forEach(function (mega) {
    mega.addEventListener('click', function (e) {
      e.stopPropagation();
    });
    var trigger = mega.querySelector('.nav-mega-trigger');
    var panel = mega.querySelector('.nav-mega-panel');
    if (!trigger || !panel) return;
    trigger.addEventListener('click', function (e) {
      e.stopPropagation();
      var willOpen = !mega.classList.contains('is-open');
      document.querySelectorAll('[data-mega].is-open').forEach(function (m) {
        m.classList.remove('is-open');
        var t = m.querySelector('.nav-mega-trigger');
        if (t) t.setAttribute('aria-expanded', 'false');
      });
      if (willOpen) {
        mega.classList.add('is-open');
        trigger.setAttribute('aria-expanded', 'true');
      }
    });
  });
  document.addEventListener('click', function () {
    document.querySelectorAll('[data-mega].is-open').forEach(function (m) {
      m.classList.remove('is-open');
      var t = m.querySelector('.nav-mega-trigger');
      if (t) t.setAttribute('aria-expanded', 'false');
    });
  });
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape') return;
    document.querySelectorAll('[data-mega].is-open').forEach(function (m) {
      m.classList.remove('is-open');
      var t = m.querySelector('.nav-mega-trigger');
      if (t) {
        t.setAttribute('aria-expanded', 'false');
        t.focus();
      }
    });
  });
})();
