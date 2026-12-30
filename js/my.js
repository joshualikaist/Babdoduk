(function () {
  'use strict';

  if (window.babdodukPartner) {
    const C = window.babdodukCampus;
    const { text, url, el, link } = C;
    const app = document.getElementById('myApp');
    const title = document.getElementById('myTitle');
    const lead = document.querySelector('.my-lead');
    title.removeAttribute('data-i18n');
    lead.removeAttribute('data-i18n');
    const schoolLink = link('', '/?school=choose');
    title.before(schoolLink);
    function section(key, action, href) {
      const card = el('section', '', 'my-card');
      const head = el('div', '', 'campus-actions');
      head.append(el('h2', text(key), 'my-h2'), link(text(action) + ' →', href));
      card.append(head);
      app.append(card);
      return card;
    }
    function remove(group, item, label) {
      const button = el('button', text(group === 'notes' ? 'delete' : 'remove'), 'campus-remove');
      button.setAttribute('aria-label', button.textContent + ' · ' + label);
      button.onclick = () => {
        if (group === 'notes' && !button.dataset.confirm) {
          button.dataset.confirm = 'true';
          button.textContent = text('confirm');
          button.removeAttribute('aria-label');
          button.onblur = () => { button.textContent = text('delete'); delete button.dataset.confirm; };
          return;
        }
        if (!C.change(group, item, true)) { button.textContent = text('failed'); return; }
        render();
        schoolLink.focus({preventScroll:true});
      };
      return button;
    }
    function calendar(items) {
      // UTC timestamps from Korean local times. User text is one escaped iCalendar value.
      const stamp = d => d.toISOString().replace(/[-:]/g,'').split('.')[0] + 'Z';
      const clean = s => s.replace(/[\\,;]/g, '\\$&');
      const lines = ['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Babdoduk//Campus//KO'];
      for (const r of items) {
        lines.push('BEGIN:VEVENT','UID:' + r.id + '@babdodukms.com','DTSTAMP:' + stamp(new Date()),
          'DTSTART:' + stamp(new Date(r.date + 'T' + r.time + ':00+09:00')),
          'SUMMARY:' + clean(r.name),'LOCATION:' + clean(r.place),'END:VEVENT');
      }
      lines.push('END:VCALENDAR','');
      const bytes = new TextEncoder();
      const content = lines.map(line => {
        let result = '', size = 0;
        for (const ch of line) {
          const n = bytes.encode(ch).length;
          if (size + n > 75) { result += '\r\n '; size = 1; }
          result += ch;
          size += n;
        }
        return result;
      }).join('\r\n');
      const a = el('a');
      a.download = 'babdoduk-' + C.school + '.ics';
      a.href = URL.createObjectURL(new Blob([content], {type:'text/calendar;charset=utf-8'}));
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    }
    function render() {
      const lang = window.babdodukGetLang();
      schoolLink.textContent = text(C.school) + ' · ' + text('change');
      title.textContent = text('goMy');
      lead.textContent = text('lead');
      app.replaceChildren();
      const plans = section('personal','add',url('tip'));
      const items = C.notes();
      if (items.length) {
        const list = C.noteList(items);
        items.forEach((r,i) => list.children[i].append(remove('notes', r, r.name)));
        const exportButton = el('button', text('export'), 'campus-action');
        exportButton.onclick = () => calendar(items);
        plans.append(list, exportButton);
      } else plans.append(el('p',text('empty'),'my-text'));
      const halls = section('halls','goMenu',url('ggongbab','#menu'));
      const places = section('places','goMap',url('index','#homeMap'));
      const dishes = section('dishes','goPick',url('choose'));
      const keys = {'W8-2':'hall1',E5:'hall2',N7:'hall3',E9:'hall4',N14:'life',B1:'hnHall',S2:'hbHall'};
      for (const [group,card,empty] of [['halls',halls,'noHalls'],['places',places,'noPlaces'],['dishes',dishes,'noDishes']]) {
        const ul = el('ul', '', 'campus-list');
        for (const item of C.list(group)) {
          const li = el('li');
          let name, href;
          if (group === 'halls') {
            const code = item.slice(C.school.length + 1);
            const key = window.babdodukSeoul ? C.school + 'Hall' + code : keys[code];
            name = window.BABDODUK_STR[lang]['cnu.' + key];
            if (!name) continue;
            href = url('ggongbab','&building=' + encodeURIComponent(code) + '#menu');
          } else if (group === 'places') {
            name = item.code + ' · ' + (lang === 'en' ? item.en : item.name);
            href = url('index','&building=' + item.code);
          } else {
            name = lang === 'en' ? item.en : item.name;
            href = C.search(item.name);
          }
          li.append(link(name,href), remove(group,item,name));
          ul.append(li);
        }
        card.append(ul.childElementCount ? ul : el('p',text(empty),'my-text'));
      }
    }
    document.addEventListener('babdoduk-lang', render);
    window.addEventListener('pageshow', render);
    window.addEventListener('storage', render);
    render();
    return;
  }


  var A = window.BabdodukAccount;
  var P = window.BabdodukPush || null;
  var L = window.BabdodukLive;
  var F = window.BabdodukFreeFood;
  var app = document.getElementById('myApp');
  var toast = document.getElementById('myToast');
  if (!app || !A) return;

  var state = {
    view: 'loading',
    user: null,
    client: null,
    events: [],
    places: null,
    cal: null,
    calTap: '',
    calFallback: false,
    push: 'hidden',
    profile: null,
    merge: null,
    feed: null,
    archive: null,
    listsOk: false,
    panel: '',
    showHidden: false,
    editing: false,
    busy: false,
    loginError: /[?&#]error(=|_description=)/.test(location.search + location.hash),
    next: (location.search.match(/[?&]next=([a-z-]{1,20})/) || [])[1] || ''
  };

  var KAKAO_MARK = '<svg class="my-login-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path fill="#000" d="M12 3C6.48 3 2 6.58 2 11c0 2.86 1.88 5.37 4.7 6.78-.2.74-.74 2.7-.85 3.12-.13.52.19.51.4.37.17-.11 2.62-1.78 3.68-2.5.67.1 1.36.15 2.07.15 5.52 0 10-3.58 10-8S17.52 3 12 3z"/></svg>';
  var GOOGLE_MARK = '<svg class="my-login-icon" viewBox="0 0 48 48" aria-hidden="true" focusable="false"><path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"/><path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"/><path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"/><path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"/></svg>';

  // ---- text --------------------------------------------------------------------------------------
  function lang() { return document.documentElement.lang === 'en' ? 'en' : 'ko'; }
  function t(key, fallback, vars) {
    var table = (window.BABDODUK_STR || {})[lang()] || {};
    var text = table[key] !== undefined ? table[key] : (fallback !== undefined ? fallback : key);
    Object.keys(vars || {}).forEach(function (name) { text = text.split('{' + name + '}').join(String(vars[name])); });
    return text;
  }
  function esc(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, function (ch) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch];
    });
  }
  function announce(text) {
    if (!toast) return;
    toast.textContent = '';
    setTimeout(function () { toast.textContent = text; }, 30);
  }
  function providerLabel(p) { return p === 'google' ? 'Google' : t('my.provider.kakao', '카카오'); }
  function dateText(iso) {
    var d = new Date(iso);
    if (isNaN(d)) return '';
    return new Intl.DateTimeFormat(lang() === 'en' ? 'en-US' : 'ko-KR', {
      timeZone: 'Asia/Seoul', month: 'short', day: 'numeric', weekday: 'short', hour: '2-digit', minute: '2-digit', hour12: false
    }).format(d);
  }

  // ---- data ----------------------------------------------------------------------------------------
  function loadFeed() {
    function get(url) {
      return fetch(url, { cache: 'no-cache' }).then(function (r) { if (!r.ok) throw new Error(url); return r.json(); });
    }
    return Promise.all([
      get('data/ggongbab/latest.json').catch(function () { return null; }),
      get('data/ggongbab/archive/index.json').catch(function () { return null; })
    ]).then(function (res) {
      var pub = function (list) { return F ? F.occurrences((list || []).filter(F.isPublic)) : (list || []); };
      state.feed = res[0] ? pub(res[0].events) : [];
      state.archive = res[1] ? pub(res[1].events) : [];
      state.listsOk = !!(res[0] && res[1]);
    });
  }
  function find(list, id) {
    for (var i = 0; i < (list || []).length; i++) if (list[i].id === id) return list[i];
    return null;
  }
  function savedRows(now) {
    var today = F ? F.nowKst() : null;
    return state.events.map(function (item) {
      var live = find(state.feed, item.id);
      var past = find(state.archive, item.id);
      var seen = item.seen || {};
      var ev = live || past || { id: item.id, title: seen.title, startAt: seen.startAt, endAt: seen.endAt || null };
      var end = F ? F.eventEnd(ev) : null;
      var kind;
      if (live && F && F.isUpcoming(live, now)) kind = 'upcoming';
      else if (live || past || (end && end < now)) kind = 'ended';
      else if (state.feed === null || !state.listsOk) kind = 'checking';
      else kind = 'missing';
      var changed = kind === 'upcoming' && L ? L.changes(item, live).length > 0 : false;
      return { item: item, ev: ev, kind: kind, changed: changed };
    }).filter(function (row) {
      return !(row.kind === 'ended' && L && L.dayPassed(row.ev, today));
    }).sort(function (a, b) {
      var order = { upcoming: 0, checking: 1, ended: 2, missing: 3 };
      if (order[a.kind] !== order[b.kind]) return order[a.kind] - order[b.kind];
      var x = Date.parse(a.ev.startAt) || 0, y = Date.parse(b.ev.startAt) || 0;
      return a.kind === 'ended' ? y - x : x - y;
    });
  }


  // ---- views -----------------------------------------------------------------------------------------
  function guestCount() {
    try {
      var v = JSON.parse(localStorage.getItem('babdoduk-ggongbab-saved') || 'null');
      if (!v || v.v !== 1 || !Array.isArray(v.items)) return 0;
      var today = F ? F.nowKst() : null;
      return v.items.filter(function (item) {
        var seen = item && item.seen || {};
        return !(L && today && L.dayPassed({ startAt: seen.startAt, endAt: seen.endAt || null }, today));
      }).length;
    } catch (e) { return 0; }
  }
  function guestNoteHtml() {
    var n = guestCount();
    return '<p class="my-note">' + esc(n
      ? t('my.guest.count', '저장한 꽁밥 {n}개', { n: n })
      : t('my.guest.none', '저장한 꽁밥이 없어요')) +
      ' <a href="ggongbab.html#saved">' + esc(t('my.guest.open', '저장한 꽁밥 보기')) + '</a></p>';
  }
  function offHtml() {
    return '<section class="my-card" aria-labelledby="myOffTitle">' +
      '<h2 class="my-h2" id="myOffTitle">' + esc(t('my.off.title', '로그인은 준비 중이에요')) + '</h2>' +
      '<p class="my-text">' + esc(t('my.off.body', '로그인이 열리면 알려 드릴게요.')) + '</p>' +
      guestNoteHtml() + '</section>';
  }
  function outHtml() {
    var inTalk = L && L.inTalkApp && L.inTalkApp(navigator.userAgent);
    var html = '<section class="my-card" aria-labelledby="myOutTitle">';
    html += '<h2 class="my-h2" id="myOutTitle">' + esc(t('my.out.title', '로그인')) + '</h2>';
    if (state.loginError) html += '<p class="my-alert" role="alert">' + esc(t('my.out.failed', '로그인하지 못했어요. 다시 시도해 주세요.')) + '</p>';
    html += '<div class="my-login">';
    html += '<button type="button" class="my-login-btn is-kakao" data-my-login="kakao">' + KAKAO_MARK + '<span>' + esc(t('my.out.kakao', '카카오로 계속하기')) + '</span></button>';
    if (inTalk) {
      html += '<p class="my-note">' + esc(t('my.out.googleTalk', '카카오톡에선 Google 로그인이 안 돼요.')) +
        ' <a href="' + esc(L.openExternalUrl(location.href)) + '">' + esc(t('my.out.openExternal', '기본 브라우저로 열기')) + '</a></p>';
    } else {
      html += '<button type="button" class="my-login-btn is-google" data-my-login="google">' + GOOGLE_MARK + '<span>' + esc(t('my.out.google', 'Google로 계속하기')) + '</span></button>';
    }
    html += '</div>';
    if (guestCount()) html += guestNoteHtml();
    return html + '</section>';
  }
  function mergeHtml() {
    var m = state.merge;
    if (!m || (!m.events && !m.places && !(m.conflicts || []).length)) return '';
    var parts = [];
    if (m.events) parts.push(t('my.merge.events', '꽁밥 {n}개', { n: m.events }));
    if (m.places) parts.push(t('my.merge.places', '식당 {n}곳', { n: m.places }));
    var html = '<div class="my-merge" role="status">';
    if (parts.length) {
      html += '<p>' + esc(t('my.merge.done', '{what}을 계정에 합쳤어요.', { what: parts.join(', ') })) + '</p>';
      html += '<button type="button" class="btn btn-secondary my-small" data-my-undo>' + esc(t('my.merge.undo', '되돌리기')) + '</button>';
    }
    if ((m.conflicts || []).length) {
      html += '<p class="my-fine">' + esc(t('my.merge.conflicts', '식당 {n}곳은 계정 메모를 그대로 뒀어요.', { n: m.conflicts.length })) + '</p>';
    }
    return html + '<button type="button" class="my-close" data-my-merge-close aria-label="' + esc(t('my.close', '닫기')) + '"><span aria-hidden="true">×</span></button></div>';
  }
  function savedRowHtml(row) {
    var tag = { upcoming: '', checking: t('my.saved.checking', '확인 중'), ended: t('my.saved.ended', '지난 꽁밥'), missing: '' }[row.kind];
    var tags = (row.changed ? '<span class="my-tag is-changed">' + esc(t('my.saved.changed', '변경됨')) + '</span>' : '') +
      (tag ? '<span class="my-tag is-' + row.kind + '">' + esc(tag) + '</span>' : '');
    var title = esc(row.ev.title || (row.item.seen || {}).title || '');
    var body = '<span class="my-when">' + esc(dateText(row.ev.startAt)) + '</span><span class="my-what">' + title + '</span>';
    var main = row.kind === 'upcoming'
      ? '<a class="my-row-link" href="' + esc(L ? L.eventLink(row.item.id) : 'ggongbab.html') + '">' + body + '</a>'
      : '<p class="my-row-link is-static">' + body + '</p>';
    var unstar = '<button type="button" class="my-unstar" data-my-unstar="' + esc(row.item.id) + '" aria-pressed="true" aria-label="' +
      esc(t('my.saved.remove', '저장 취소: {title}', { title: row.ev.title || (row.item.seen || {}).title || '' })) +
      '"><span aria-hidden="true">★</span></button>';
    return '<li class="my-row is-' + row.kind + '">' + main + (tags ? '<span class="my-tags">' + tags + '</span>' : '') + unstar + '</li>';
  }
  function savedHtml(now) {
    var all = savedRows(now);
    var rows = all.filter(function (row) { return row.kind !== 'missing'; });
    var hidden = all.filter(function (row) { return row.kind === 'missing'; });
    if (!hidden.length) state.showHidden = false;
    var html = '<section class="my-card" aria-labelledby="mySavedTitle">';
    html += '<h2 class="my-h2" id="mySavedTitle"><span aria-hidden="true">★</span> ' + esc(t('my.saved.title', '저장한 꽁밥')) +
      ' <span class="my-n">' + rows.length + '</span></h2>';
    if (rows.length) html += '<ol class="my-list">' + rows.map(savedRowHtml).join('') + '</ol>';
    else if (!hidden.length) html += '<p class="my-text">' + esc(t('my.saved.empty', '아직 저장한 꽁밥이 없어요. 오늘의 꽁밥에서 ☆를 눌러 보세요.')) + '</p>';
    if (hidden.length) {
      html += '<div class="my-hidden"><p class="my-hidden-line">' + esc(t('my.saved.hidden', '지금 목록에 없는 꽁밥 {n}개를 숨겼어요', { n: hidden.length })) +
        ' <button type="button" class="my-link-btn" data-my-hidden aria-expanded="' + state.showHidden + '" aria-controls="mySavedHidden">' +
        esc(state.showHidden ? t('my.saved.hideHidden', '다시 숨기기') : t('my.saved.showHidden', '다시 보기')) + '</button></p>';
      html += '<ol class="my-list is-hidden" id="mySavedHidden"' + (state.showHidden ? '' : ' hidden') + '>' +
        (state.showHidden ? hidden.map(savedRowHtml).join('') : '') + '</ol></div>';
    }
    html += '<p class="my-fine"><a href="ggongbab.html">' + esc(t('my.saved.manage', '오늘의 꽁밥에서 저장·삭제하기')) + '</a></p>';
    return html + '</section>';
  }
  var CAL_TAP_KEY = 'babdoduk-calendar-tap';
  var CAL_STALE_MS = 3 * 86400000;
  function calPath() { return '/cal/' + state.cal.token + '.mobileconfig'; }
  function calHref() { return inSafari() ? calPath() : 'x-safari-' + location.protocol.replace(':', '') + '://' + location.host + calPath(); }
  function isIos() {
    var ua = navigator.userAgent || '';
    return /iPhone|iPad|iPod/.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1);
  }
  var CAL_HANDOFF_MS = 2500;
  function inSafari() { return !/CriOS|FxiOS|EdgiOS|OPiOS|KAKAOTALK|NAVER|Instagram|FBAN|FBAV|Line\/|DaumApps|Whale/i.test(navigator.userAgent || ''); }
  function calTapMark(token) { return String(token || '').slice(0, 10); }
  function calTapped() {
    if (!state.cal) return false;
    var mark = state.calTap;
    if (!mark) { try { mark = localStorage.getItem(CAL_TAP_KEY) || ''; } catch (e) { mark = ''; } }
    return mark === calTapMark(state.cal.token);
  }
  function rememberCalTap() {
    state.calTap = calTapMark(state.cal.token);
    try { localStorage.setItem(CAL_TAP_KEY, state.calTap); } catch (e) {  }
  }
  function calState() {
    var cal = state.cal;
    if (calTapped()) return 'pending';
    if (cal.known && cal.readAt) return Date.now() - Date.parse(cal.readAt) > CAL_STALE_MS ? 'stale' : 'on';
    return 'off';
  }
  function calLink(cls, label) {
    return '<a class="' + cls + '" data-my-cal href="' + esc(calHref()) + '">' + esc(label) + '</a>';
  }
  function calendarHtml() {
    if (!state.cal || !state.cal.token || !isIos()) return '';
    var s = calState();
    var html = '<section class="my-card" id="myCal" aria-labelledby="myCalTitle">';
    html += '<h2 class="my-h2" id="myCalTitle"><span aria-hidden="true">📅</span> ' + esc(t('my.cal.title', '아이폰 캘린더 연결')) + '</h2>';
    if (s === 'on') {
      html += '<p class="my-cal-state is-on" role="status"><span aria-hidden="true">✓</span> ' + esc(t('my.cal.on', '연결됨')) + '</p>';
      html += '<p class="my-text">' + esc(t('my.cal.onBody', '별 누르면 캘린더에 저장!')) + '</p>';
      html += '<p class="my-fine">' + esc(t('my.cal.checked', '최종 동기화 시간 : {time}', { time: dateText(state.cal.readAt) })) + '</p>';
      html += '<a class="btn btn-secondary my-cal-open" href="calshow://" data-my-cal-open>' + esc(t('my.cal.open', '캘린더 열기')) + '</a>';
      html += '<p class="my-fine">' + esc(t('my.cal.pull', '캘린더 누르고, 아래로 스크롤 해서 새로고침')) + '</p>';
    } else if (s === 'pending') {
      html += '<p class="my-cal-state" role="status">' + esc(t('my.cal.pending', '설치를 기다리는 중')) + '</p>';
      html += '<p class="my-text">' + esc(t('my.cal.pendingBody', '설정 앱 맨 위의 "프로필이 다운로드됨"을 눌러 "설치"를 마쳐 주세요.')) + '</p>';
    } else if (s === 'stale') {
      html += '<p class="my-cal-state" role="status">' + esc(t('my.cal.stale', '한동안 확인이 없었어요')) + '</p>';
      html += '<p class="my-text">' + esc(t('my.cal.staleBody', '프로필을 지웠다면 다시 설치해 주세요. 캘린더는 하나만 남아요.')) + '</p>';
    } else {
      html += '<p class="my-text">' + esc(t('my.cal.body', '한 번만 설치하면 돼요. 그다음부터는 별만 누르면 캘린더에 알아서 들어가요.')) + '</p>';
    }
    if (state.calFallback && !inSafari()) {
      html += '<div class="my-cal-box" role="note"><p class="my-note"><strong>' + esc(t('my.cal.noSafari', '사파리가 열리지 않았어요.')) + '</strong></p>' +
        '<p class="my-fine">' + esc(t('my.cal.fileHow', '아래 "파일로 받기"를 누른 뒤, 파일 앱의 "다운로드"에서 받은 파일을 한 번 누르세요. 그다음 설정 앱 맨 위의 "프로필이 다운로드됨"에서 설치해요.')) + '</p>' +
        '<p class="my-fine"><a data-my-cal-file href="' + esc(calPath()) + '" download="babdoduk-calendar.mobileconfig">' + esc(t('my.cal.file', '파일로 받기')) + '</a></p></div>';
    }
    if (s === 'off' || s === 'stale') {
      var chrome = !inSafari();
      html += calLink('btn btn-primary my-cal-btn', s === 'stale' ? t('my.cal.reconnect', '다시 설치하기') : t('my.cal.apple', '아이폰 캘린더에 연결하기'));
      html += '<ol class="my-steps">' +
        '<li>' + esc(chrome ? t('my.cal.step1Chrome', '버튼을 누르면 사파리가 잠깐 열려요. "허용"을 눌러요.') : t('my.cal.step1', '버튼을 누르고 "허용"을 눌러요.')) + '</li>' +
        '<li>' + esc(t('my.cal.step2', '설정 앱 맨 위의 "프로필이 다운로드됨"을 눌러 "설치"를 눌러요.')) + '</li>' +
        '<li>' + esc(chrome ? t('my.cal.step3Chrome', '끝이에요. 크롬으로 돌아오면 "연결됨"으로 바뀌어요. 다시 설치해도 하나만 남아요.') :
          t('my.cal.step3', '끝이에요. 다시 설치해도 예전 것과 바뀌어서 캘린더는 하나만 남아요.')) + '</li></ol>';
    } else {
      html += '<p class="my-fine">' + calLink('', s === 'pending' ? t('my.cal.reopen', '프로필 다시 받기') : t('my.cal.again', '캘린더에 안 보이면 다시 설치')) + '<br>' +
        esc(t('my.cal.againNote', '다시 설치하면 예전 것과 바뀌어서 하나만 남아요.')) + '</p>';
      if (s === 'on') html += '<p class="my-fine">' + esc(t('my.cal.remove', '연결을 끊으려면: 설정 → 일반 → VPN 및 기기 관리 → 밥도둑 캘린더 → 프로필 제거')) + '</p>';
    }
    return html + '</section>';
  }
  function recheckCalendar() {
    if (state.view !== 'in' || !state.cal || !state.client || !calTapped() || document.visibilityState === 'hidden') return;
    A.calendarLink(state.client).then(function (cal) {
      if (!cal || state.view !== 'in') return;
      var was = calState();
      state.cal = cal;
      if (calState() !== was) {
        render();
        if (calState() === 'on') announce(t('my.cal.nowOn', '캘린더가 연결됐어요'));
      }
    }, function () {  });
  }
  document.addEventListener('visibilitychange', recheckCalendar);
  function pushIds() { return (state.store ? state.store.list() : state.events).map(function (item) { return item.id; }); }
  function pushHtml() {
    var s = state.push;
    if (s !== 'on' && s !== 'off' && s !== 'home' && s !== 'denied') return '';
    var html = '<section class="my-card" aria-labelledby="myPushTitle">';
    html += '<h2 class="my-h2" id="myPushTitle"><span aria-hidden="true">🔔</span> ' + esc(t('push.title', '30분 전 알림')) + '</h2>';
    if (s === 'on' || s === 'off') {
      var on = s === 'on';
      html += '<button type="button" class="btn ' + (on ? 'btn-secondary' : 'btn-primary') + ' my-cal-btn" data-my-push aria-pressed="' + on + '">' +
        esc(on ? t('push.turnOff', '알림 끄기') : t('push.turnOn', '알림 켜기')) + '</button>';
      if (on) html += '<p class="my-fine">' + esc(t('push.isOn', '켜져 있어요')) + '</p>';
    } else if (s === 'home') {
      html += '<p class="my-fine">' + esc(t('push.home', '홈 화면에 추가한 밥도둑에서 알림을 켤 수 있어요.')) + '</p>';
    } else {
      html += '<p class="my-fine">' + esc(t('push.blocked', '알림이 막혀 있어요. 휴대폰 설정에서 허용해 주세요.')) + '</p>';
    }
    return html + '</section>';
  }
  function placesHtml() {
    var p = state.places;
    var html = '<section class="my-card" aria-labelledby="myPlacesTitle">';
    html += '<h2 class="my-h2" id="myPlacesTitle"><span aria-hidden="true">🍜</span> ' + esc(t('my.places.title', '먹킷리스트')) + '</h2>';
    if (!p) {
      html += '<p class="my-text">' + esc(t('my.places.off', '먹킷리스트를 불러오지 못했어요.')) + '</p>';
    } else if (!p.want && !p.been && !p.again) {
      html += '<p class="my-text">' + esc(t('my.places.empty', '아직 저장한 식당이 없어요.')) + '</p>';
    } else {
      html += '<ul class="my-counts">' +
        '<li><span>' + esc(t('my.places.want', '가고 싶어')) + '</span><b>' + p.want + '</b></li>' +
        '<li><span>' + esc(t('my.places.been', '가봤어')) + '</span><b>' + p.been + '</b></li>' +
        '<li><span>' + esc(t('my.places.again', '또 갈래')) + '</span><b>' + p.again + '</b></li></ul>';
    }
    html += '<p class="my-fine"><a href="bobyak.html">' + esc(t('my.places.open', '밥약 메이커 열기')) + '</a></p>';
    return html + '</section>';
  }
  function accountHtml() {
    var user = state.user;
    var linked = A.providersOf(user);
    var name = state.profile && state.profile.display_name;
    var html = '<section class="my-card" aria-labelledby="myAccountTitle">';
    html += '<h2 class="my-h2" id="myAccountTitle"><span aria-hidden="true">👤</span> ' + esc(t('my.account.title', '내 정보')) + '</h2>';
    html += '<dl class="my-facts">';
    html += '<dt>' + esc(t('my.account.name', '표시 이름')) + '</dt><dd>';
    if (state.editing) {
      html += '<form class="my-name-form" data-my-name-form><label class="my-sr" for="myName">' + esc(t('my.account.name', '표시 이름')) + '</label>' +
        '<input id="myName" class="my-input" maxlength="40" autocomplete="nickname" value="' + esc(name || A.providerName(user)) + '" />' +
        '<button type="submit" class="btn btn-primary my-small">' + esc(t('my.account.save', '저장')) + '</button>' +
        '<button type="button" class="btn btn-secondary my-small" data-my-name-cancel>' + esc(t('my.cancel', '취소')) + '</button></form>';
    } else {
      html += '<span>' + esc(name || t('my.account.noName', '정하지 않음')) + '</span> ' +
        '<button type="button" class="my-link-btn" data-my-name-edit>' + esc(t('my.account.edit', '바꾸기')) + '</button>';
    }
    html += '</dd>';
    html += '<dt>' + esc(t('my.account.with', '로그인 방법')) + '</dt><dd>' +
      (linked.length ? linked.map(function (p) { return '<span class="my-chip">' + esc(providerLabel(p)) + '</span>'; }).join(' ') : '—') + '</dd>';
    html += '</dl>';
    var missing = A.PROVIDERS.filter(function (p) { return linked.indexOf(p) === -1; });
    var inTalk = L && L.inTalkApp && L.inTalkApp(navigator.userAgent);
    var linkable = missing.filter(function (p) { return !(inTalk && p === 'google'); });
    if (missing.length) {
      if (linkable.length) {
        html += '<div class="my-row-actions">' + linkable.map(function (p) {
          return '<button type="button" class="btn btn-secondary my-small" data-my-link="' + p + '">' +
            esc(t('my.account.link', '{p} 로그인도 연결', { p: providerLabel(p) })) + '</button>';
        }).join('') + '</div>';
      }
      if (linkable.length < missing.length) {
        html += '<p class="my-note">' + esc(t('my.account.linkGoogleTalk', '카카오톡에선 Google 연결이 안 돼요. 기본 브라우저에서 해 주세요.')) +
          ' <a href="' + esc(L.openExternalUrl(location.href)) + '">' + esc(t('my.out.openExternal', '기본 브라우저로 열기')) + '</a></p>';
      }
    }
    html += '<div class="my-row-actions"><button type="button" class="btn btn-secondary" data-my-signout>' + esc(t('my.account.signout', '로그아웃')) + '</button></div>';
    return html + '</section>';
  }
  function dangerHtml(now) {
    var html = '<section class="my-card is-danger" aria-labelledby="myDangerTitle">';
    html += '<h2 class="my-h2" id="myDangerTitle">' + esc(t('my.danger.title', '데이터 지우기·탈퇴')) + '</h2>';
    if (state.panel === 'clear') {
      html += '<div class="my-confirm" role="group" aria-labelledby="myClearQ"><p id="myClearQ" class="my-text">' +
        esc(t('my.clear.q', '계정에 저장한 꽁밥, 먹킷리스트, 메모를 모두 지울까요? 계정은 남아요.')) + '</p>' +
        '<label class="my-check"><input type="checkbox" id="myClearBrowser" /> ' + esc(t('my.clear.browser', '이 브라우저에 저장한 목록도 지우기')) + '</label>' +
        '<div class="my-row-actions"><button type="button" class="btn btn-primary my-small" data-my-clear-yes>' + esc(t('my.clear.yes', '모두 지우기')) + '</button>' +
        '<button type="button" class="btn btn-secondary my-small" data-my-panel="">' + esc(t('my.cancel', '취소')) + '</button></div></div>';
    } else if (state.panel === 'leave') {
      var fresh = A.signedInRecently(state.user, now);
      html += '<div class="my-confirm" role="group" aria-labelledby="myLeaveQ"><p id="myLeaveQ" class="my-text">' +
        esc(t('my.leave.q', '탈퇴하면 계정과 저장한 모든 것이 지워지고 되돌릴 수 없어요.')) + '</p>';
      if (!fresh) {
        html += '<p class="my-text">' + esc(t('my.leave.reauth', '본인 확인을 위해 한 번 더 로그인해 주세요.')) + '</p>' +
          '<div class="my-row-actions">' + A.providersOf(state.user).map(function (p) {
            return '<button type="button" class="btn btn-primary my-small" data-my-reauth="' + p + '">' +
              esc(t('my.leave.reauthWith', '{p}로 다시 로그인', { p: providerLabel(p) })) + '</button>';
          }).join('') + '<button type="button" class="btn btn-secondary my-small" data-my-panel="">' + esc(t('my.cancel', '취소')) + '</button></div>';
      } else {
        html += '<label class="my-check"><input type="checkbox" id="myLeaveSure" /> ' + esc(t('my.leave.sure', '모두 지워지는 것을 확인했어요')) + '</label>' +
          '<label class="my-check"><input type="checkbox" id="myLeaveBrowser" /> ' + esc(t('my.clear.browser', '이 브라우저에 저장한 목록도 지우기')) + '</label>' +
          '<div class="my-row-actions"><button type="button" class="btn btn-primary my-small" data-my-leave-yes>' + esc(t('my.leave.yes', '탈퇴하기')) + '</button>' +
          '<button type="button" class="btn btn-secondary my-small" data-my-panel="">' + esc(t('my.cancel', '취소')) + '</button></div>';
      }
      html += '</div>';
    } else {
      html += '<div class="my-row-actions"><button type="button" class="btn btn-secondary my-small" data-my-panel="clear">' + esc(t('my.clear.open', '저장한 데이터 지우기')) + '</button>' +
        '<button type="button" class="btn btn-secondary my-small" data-my-panel="leave">' + esc(t('my.leave.open', '탈퇴하기')) + '</button></div>';
    }
    return html + '</section>';
  }
  function render() {
    var now = new Date();
    var html = '';
    if (state.view === 'loading') html = '<p class="my-status">' + esc(t('my.loading', '불러오는 중')) + '</p>';
    else if (state.view === 'off') html = offHtml();
    else if (state.view === 'out') html = outHtml();
    else if (state.view === 'left') html = '<section class="my-card"><h2 class="my-h2">' + esc(t('my.left.title', '탈퇴했어요')) + '</h2><p class="my-text">' +
      esc(t('my.left.body', '그동안 고마웠어요.')) + '</p><p class="my-fine"><a href="index.html">' + esc(t('my.left.home', '홈으로')) + '</a></p></section>';
    else if (state.view === 'error') html = '<section class="my-card"><h2 class="my-h2">' + esc(t('my.error.title', '계정 정보를 불러오지 못했어요')) + '</h2>' +
      '<p class="my-text">' + esc(t('my.error.body', '잠시 뒤 다시 시도해 주세요.')) + '</p>' +
      '<div class="my-row-actions"><button type="button" class="btn btn-primary my-small" data-my-retry>' + esc(t('my.retry', '다시 시도')) + '</button>' +
      (state.user ? '<button type="button" class="btn btn-secondary my-small" data-my-signout>' + esc(t('my.account.signout', '로그아웃')) + '</button>' : '') + '</div></section>';
    else {
      var name = (state.profile && state.profile.display_name) || '';
      html = '<p class="my-hello">' + esc(name ? t('my.hello', '{name}님, 반가워요', { name: name }) : t('my.helloNoName', '로그인했어요')) + '</p>' +
        mergeHtml() + savedHtml(now) + pushHtml() + calendarHtml() + placesHtml() + accountHtml() + dangerHtml(now);
    }
    app.setAttribute('aria-busy', state.busy ? 'true' : 'false');
    app.innerHTML = html;
  }

  // ---- flow ------------------------------------------------------------------------------------------
  function loadAccount() {
    var c = state.client, uid = state.user.id;
    return A.mergeGuest(c, uid).then(function (m) { state.merge = m; }, function () { state.merge = null; })
      .then(function () {
        var store = A.createRemoteStore(c, uid, onStoreChange);
        return Promise.all([
          store.reload().then(function (s) { state.store = s; state.events = s.list(); }),
          A.loadProfile(c, uid).then(function (p) { state.profile = p; }),
          A.placeCounts(c).then(function (p) { state.places = p; }, function () { state.places = null; }),
          A.calendarLink(c).then(function (cal) { state.cal = cal; }, function () { state.cal = null; })
        ]);
      }).then(function () {
        if (!state.profile) {
          var name = A.providerName(state.user);
          if (name) return A.saveProfile(c, uid, name).then(function (n) { state.profile = { display_name: n }; }, function () { return null; });
        }
      });
  }
  function onStoreChange(kind) {
    if (kind !== 'failed') return;
    if (state.store && state.view === 'in') { state.events = state.store.list(); render(); }
    announce(t('my.failed', '저장하지 못했어요. 다시 시도해 주세요.'));
  }
  function start() {
    if (!A.available()) { state.view = 'off'; render(); return; }
    state.view = 'loading'; render();
    A.finishGoogle().then(function (google) {
      if (google) {
        if (google.next) state.next = google.next;
        if (!google.ok) state.loginError = true;
      }
      return A.client();
    }).then(function (c) {
      state.client = c;
      return A.currentUser();
    }).then(function (user) {
      state.user = user;
      if (!user) { state.view = 'out'; render(); return; }
      if (state.next === 'panel' && location.hostname === 'babdoduk-lab.vercel.app') {
        location.replace('panel.html'); return;
      }
      if (state.next === 'monthly' && location.hostname === 'babdoduk-lab.vercel.app') {
        location.replace('monthly.html'); return;
      }
      var pushKnown = P ? P.status().then(function (s) { state.push = s; }, function () { state.push = 'hidden'; }) : null;
      return Promise.all([loadAccount(), loadFeed(), pushKnown]).then(function () {
        state.view = 'in';
        if (P && state.push === 'on') P.sync(pushIds(), lang());
        if (state.next === 'leave') state.panel = 'leave';
        if (state.next === 'linked') announce(state.loginError ? t('my.account.linkFail', '지금은 로그인 방법을 연결할 수 없어요') : t('my.account.linked', '로그인 방법을 연결했어요'));
        if (state.next) history.replaceState(null, '', location.pathname);
        render();
      });
    }).catch(function () { state.view = 'error'; render(); });
  }
  function busy(on) { state.busy = on; app.setAttribute('aria-busy', on ? 'true' : 'false'); }
  window.addEventListener('pageshow', function (e) {
    if (e.persisted && state.busy) busy(false);
  });

  app.addEventListener('click', function (e) {
    var el;
    if (state.busy) return;
    if (e.target.closest('[data-my-cal]') && state.cal) {
      rememberCalTap();
      state.calFallback = false;
      setTimeout(render, 400);
      if (!inSafari()) {
        var left = false;
        var away = function () { left = true; };
        document.addEventListener('visibilitychange', away, { once: true });
        window.addEventListener('pagehide', away, { once: true });
        setTimeout(function () {
          document.removeEventListener('visibilitychange', away);
          window.removeEventListener('pagehide', away);
          if (!left && document.visibilityState === 'visible' && state.view === 'in') { state.calFallback = true; render(); }
        }, CAL_HANDOFF_MS);
      }
      return;
    }
    if ((el = e.target.closest('[data-my-login]'))) {
      busy(true);
      A.signIn(el.getAttribute('data-my-login'), ['panel', 'monthly'].includes(state.next) ? state.next : undefined).catch(function () {
        busy(false); announce(t('my.out.failed', '로그인하지 못했어요. 다시 시도해 주세요.'));
      });
      return;
    }
    if ((el = e.target.closest('[data-my-reauth]'))) {
      busy(true);
      A.signIn(el.getAttribute('data-my-reauth'), 'leave').catch(function () {
        busy(false); announce(t('my.out.failed', '로그인하지 못했어요. 다시 시도해 주세요.'));
      });
      return;
    }
    if ((el = e.target.closest('[data-my-link]'))) {
      busy(true);
      A.linkProvider(el.getAttribute('data-my-link')).catch(function () {
        busy(false); announce(t('my.account.linkFail', '지금은 로그인 방법을 연결할 수 없어요'));
      });
      return;
    }
    if (e.target.closest('[data-my-signout]')) {
      busy(true);
      A.signOut().then(function () {
        busy(false); state.user = null; state.view = 'out'; render();
        announce(t('my.account.signedOut', '로그아웃했어요'));
      }, function () { busy(false); announce(t('my.account.signoutFail', '로그아웃하지 못했어요. 다시 시도해 주세요.')); });
      return;
    }
    if (e.target.closest('[data-my-hidden]')) {
      state.showHidden = !state.showHidden;
      render();
      var toggle = app.querySelector('[data-my-hidden]');
      if (toggle) toggle.focus();
      if (state.showHidden) announce(t('my.saved.shownHidden', '목록에 없는 꽁밥 {n}개를 보여 드려요', { n: app.querySelectorAll('#mySavedHidden .my-row').length }));
      return;
    }
    if ((el = e.target.closest('[data-my-unstar]'))) {
      var id = el.getAttribute('data-my-unstar');
      var shown = Array.prototype.map.call(app.querySelectorAll('[data-my-unstar]'), function (b) { return b.getAttribute('data-my-unstar'); });
      var at = shown.indexOf(id);
      if (!state.store || !state.store.remove(id)) { announce(t('my.failed', '저장하지 못했어요. 다시 시도해 주세요.')); return; }
      state.events = state.store.list();
      if (P && state.push === 'on') P.changed(pushIds(), lang());
      render();
      announce(t('my.saved.removed', '저장을 취소했어요'));
      var stars = app.querySelectorAll('[data-my-unstar]');
      var heading = document.getElementById('mySavedTitle');
      if (stars.length) stars[Math.min(at, stars.length - 1)].focus();
      else if (heading) { heading.setAttribute('tabindex', '-1'); heading.focus(); }
      return;
    }
    if (P && e.target.closest('[data-my-push]')) {
      var turningOn = state.push !== 'on';
      busy(true);
      (turningOn ? P.enable(pushIds(), lang()) : P.disable()).then(function (result) {
        busy(false);
        if (result === 'on') { state.push = 'on'; announce(t('push.nowOn', '30분 전 알림을 켰어요')); }
        else if (result === 'off') { state.push = 'off'; announce(t('push.nowOff', '30분 전 알림을 껐어요')); }
        else if (result === 'denied') { state.push = 'denied'; announce(t('push.blocked', '알림이 막혀 있어요. 휴대폰 설정에서 허용해 주세요.')); }
        else announce(t('push.fail', '알림을 켜지 못했어요. 다시 시도해 주세요.'));
        render();
        var btn = app.querySelector('[data-my-push]') || document.getElementById('myPushTitle');
        if (btn) { if (!btn.matches('button')) btn.setAttribute('tabindex', '-1'); btn.focus(); }
      });
      return;
    }
    if (e.target.closest('[data-my-retry]')) { start(); return; }
    if (e.target.closest('[data-my-merge-close]')) { state.merge = null; render(); return; }
    if (e.target.closest('[data-my-undo]')) {
      busy(true);
      A.undoMerge(state.client, state.merge).then(function () {
        state.merge = null;
        return state.store.reload();
      }).then(function (s) {
        busy(false); state.events = s.list(); render();
        announce(t('my.merge.undone', '합친 것을 되돌렸어요'));
      }, function () { busy(false); announce(t('my.failed', '저장하지 못했어요. 다시 시도해 주세요.')); });
      return;
    }
    if ((el = e.target.closest('[data-my-panel]'))) {
      state.panel = el.getAttribute('data-my-panel'); render();
      var focus = app.querySelector('.my-confirm input, .my-confirm button, [data-my-panel="' + (state.panel ? '' : 'clear') + '"]');
      if (focus) focus.focus();
      return;
    }
    if (e.target.closest('[data-my-name-edit]')) {
      state.editing = true; render();
      var input = document.getElementById('myName');
      if (input) { input.focus(); input.select(); }
      return;
    }
    if (e.target.closest('[data-my-name-cancel]')) { state.editing = false; render(); return; }
    if (e.target.closest('[data-my-clear-yes]')) {
      var alsoBrowser = document.getElementById('myClearBrowser');
      alsoBrowser = !!(alsoBrowser && alsoBrowser.checked);
      busy(true);
      A.clearSavedData(state.client).then(function () {
        if (alsoBrowser) A.clearBrowserCopy();
        state.events = []; state.places = { want: 0, been: 0, again: 0 }; state.panel = ''; state.merge = null;
        busy(false); render(); announce(t('my.clear.done', '저장한 데이터를 지웠어요'));
      }, function () { busy(false); announce(t('my.failed', '저장하지 못했어요. 다시 시도해 주세요.')); });
      return;
    }
    if (e.target.closest('[data-my-leave-yes]')) {
      var sure = document.getElementById('myLeaveSure');
      if (!sure || !sure.checked) { announce(t('my.leave.needSure', '확인란을 먼저 체크해 주세요')); if (sure) sure.focus(); return; }
      var wipe = document.getElementById('myLeaveBrowser');
      wipe = !!(wipe && wipe.checked);
      busy(true);
      A.deleteAccount(state.client).then(function () {
        if (wipe) A.clearBrowserCopy();
        busy(false); state.user = null; state.view = 'left'; render();
        announce(t('my.left.title', '탈퇴했어요'));
      }, function () {
        busy(false);
        announce(t('my.leave.fail', '탈퇴하지 못했어요. 다시 로그인한 뒤 시도해 주세요.'));
      });
    }
  });
  app.addEventListener('submit', function (e) {
    if (!e.target.closest('[data-my-name-form]')) return;
    e.preventDefault();
    var input = document.getElementById('myName');
    busy(true);
    A.saveProfile(state.client, state.user.id, input ? input.value : '').then(function (name) {
      state.profile = { display_name: name || null }; state.editing = false;
      busy(false); render(); announce(t('my.account.saved', '저장했어요'));
    }, function () { busy(false); announce(t('my.failed', '저장하지 못했어요. 다시 시도해 주세요.')); });
  });
  document.addEventListener('babdoduk-lang', render);
  start();
})();
