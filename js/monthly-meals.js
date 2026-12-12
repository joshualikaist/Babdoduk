(function () {
  'use strict';

  const byId = (id) => document.getElementById('monthly-' + id);
  const account = window.BabdodukAccount;
  const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
  const inviteKey = 'babdoduk-monthly-invite';
  const locale = () => document.documentElement.lang === 'en' ? 'en' : 'ko';
  const dateInSeoul = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Seoul', dateStyle: 'short' });
  const archive = 'data/ggongbab/archive/index.json';
  const current = 'data/ggongbab/latest.json';
  const events = new Map();
  const months = [];
  let invite = location.hash.match(/^#monthly-meals=([0-9a-f-]+)$/i)?.[1];
  let client, recap, busy = false, unavailable = false, feedFailed = false, status = 'loading';
  let month = dateInSeoul.format(new Date()).slice(0, 7) + '-01';
  const monthCursor = new Date(month + 'T00:00:00Z');
  for (let i = 0; i < 12; i++) {
    months.push(monthCursor.toISOString().slice(0, 10));
    monthCursor.setUTCMonth(monthCursor.getUTCMonth() - 1);
  }
  try {
    if (uuid.test(invite || '')) sessionStorage.setItem(inviteKey, invite);
    else invite = sessionStorage.getItem(inviteKey);
  } catch { /* The invite still works from the URL. */ }
  if (!uuid.test(invite || '')) invite = null;

  const plates = ['🍚', '🍜', '🍗', '🍙', '🍕', '🥟', '🍢', '🍣'];
  const tierOf = (n) => n >= 6 ? 3 : n >= 3 ? 2 : n >= 1 ? 1 : 0;

  function stamps(count) {
    return Array.from({ length: 10 }, (_, i) => {
      const slot = document.createElement('span');
      slot.className = 'mm-stamp' + (i < count ? ' is-on' : '') + (i === 9 ? ' mm-stamp--goal' : '');
      slot.style.setProperty('--r', ((i * 37) % 13 - 6) + 'deg');
      slot.textContent = i < count ? '✓' : String(i + 1);
      return slot;
    });
  }

  function tr(key, values = {}) {
    const text = window.BABDODUK_STR[locale()]['monthly.' + key];
    return text.replace(/\{(\w+)\}/g, (_, field) => values[field] ?? '');
  }

  function option(value, text) {
    return new Option(text, value);
  }

  let clearFeedback;
  function setStatus(key) {
    clearTimeout(clearFeedback);
    if (['copied', 'updated'].includes(key)) clearFeedback = setTimeout(() => setStatus(''), 3000);
    status = key;
    byId('status').textContent = !recap && key ? tr(key) : '';
    byId('feedback').textContent = recap && key ? tr(key) : '';
  }

  function dismissInvite() {
    invite = null;
    try { sessionStorage.removeItem(inviteKey); } catch { /* Optional storage. */ }
    if (location.hash.startsWith('#monthly-meals=')) history.replaceState(null, '', location.pathname);
  }

  function render() {
    if (invite && invite === recap?.group) dismissInvite();
    byId('login').textContent = tr(invite ? 'invited' : 'login');
    byId('guest').querySelector('li').textContent = tr(invite ? 'inviteStep' : 'stepOne');
    byId('jump').hidden = !recap;
    byId('jump').textContent = tr(recap?.group ? 'go' : invite ? 'join' : 'create');
    setStatus(status);
    byId('retry').hidden = !unavailable && !feedFailed;
    byId('controls').hidden = !recap;
    byId('controls').disabled = busy;
    if (!recap) return;

    const names = new Intl.DateTimeFormat(locale(), { year: 'numeric', month: 'long', timeZone: 'UTC' });
    byId('month').replaceChildren(...months.map((value) => option(value, names.format(new Date(value)))));
    byId('month').value = month;

    const formatter = new Intl.NumberFormat(locale());
    const priced = recap.records.filter((row) => row.won !== null);
    const amount = priced.reduce((total, row) => total + row.won, 0);
    const big = document.createElement('strong');
    big.className = 'mm-big';
    big.textContent = tr('count', { n: recap.records.length });
    const saved = document.createElement('span');
    saved.className = 'mm-saved';
    saved.textContent = priced.length ? tr('saved', { n: priced.length, won: formatter.format(amount) }) : tr('noPrice');
    byId('summary').replaceChildren(big, saved);
    byId('tier').textContent = tr('tier' + tierOf(recap.records.length));
    byId('stamps').replaceChildren(...stamps(recap.records.length));

    const selected = byId('event').value;
    const recorded = new Set(recap.records.map((row) => row.event));
    const choices = [...events.values()].filter((event) => event.day.startsWith(month.slice(0, 7)) && !recorded.has(event.id));
    byId('event').replaceChildren(option('', tr(choices.length ? 'choose' : 'empty')),
      ...choices.map((event) => option(event.id, event.day + ' · ' + event.title)));
    if (choices.some((event) => event.id === selected)) byId('event').value = selected;
    byId('event').disabled = !choices.length;
    byId('record').querySelector('button').disabled = !choices.length;

    byId('log').replaceChildren(...recap.records.map((row, index) => {
      const line = document.createElement('li');
      const plate = document.createElement('span');
      plate.className = 'mm-plate';
      plate.setAttribute('aria-hidden', 'true');
      plate.textContent = plates[index % plates.length];
      const name = document.createElement('span');
      name.className = 'mm-log-title';
      name.textContent = events.get(row.event)?.title || tr('logLabel', { day: row.day });
      line.append(plate, name);
      const undo = document.createElement('button');
      undo.type = 'button';
      undo.textContent = tr('undo');
      undo.addEventListener('click', () => update('undo', { p_event: row.event }));
      line.append(undo);
      return line;
    }));

    byId('group').hidden = !!recap.group;
    byId('join').hidden = !invite;
    byId('create').hidden = !!invite;
    byId('dismiss').hidden = !invite;
    const room = recap.group ? tr('room', { id: recap.group.slice(0, 6), n: recap.leaders.length }) : '';
    const pending = invite ? tr(recap.group ? 'switch' : 'pending', { id: invite.slice(0, 6) }) : '';
    byId('room').textContent = [room, pending].filter(Boolean).join(' · ');
    const me = recap.leaders.find(row => row.own);
    const rivals = recap.leaders.filter(row => !row.own);
    const gap = (me?.meals || 0) - Math.max(0, ...rivals.map(row => row.meals));
    byId('result').hidden = !me;
    byId('result').dataset.rank = me?.rank || '';
    byId('result').dataset.meals = me?.meals || 0;
    byId('chase').textContent = !rivals.length || !me ? tr('solo') :
      gap > 0 ? tr('ahead', { n: gap }) : gap === 0 ? tr('tie') : tr('behind', { r: me.rank, n: 1 - gap });
    byId('sharing').hidden = !recap.group;
    byId('invite').value = recap.group ? location.origin + location.pathname + '#monthly-meals=' + recap.group : '';
    const most = Math.max(1, ...recap.leaders.map((row) => row.meals));
    byId('leaders').replaceChildren(...recap.leaders.map((row) => {
      const line = document.createElement('li');
      const medal = document.createElement('span');
      medal.className = 'mm-medal';
      medal.setAttribute('aria-hidden', 'true');
      medal.textContent = String(row.rank).padStart(2, '0');
      const text = document.createElement('span');
      text.className = 'mm-leader-text';
      text.textContent = tr('leader', { rank: row.rank, name: row.nickname, n: row.meals }) +
        (row.own ? ' (' + tr('you') + ')' : '');
      const bar = document.createElement('span');
      bar.className = 'mm-bar';
      bar.setAttribute('aria-hidden', 'true');
      const fill = document.createElement('i');
      fill.style.setProperty('--w', Math.round(row.meals / most * 100) + '%');
      bar.append(fill);
      line.className = (row.rank === 1 ? 'is-first ' : '') + (row.own ? 'is-own' : '');
      line.append(medal, text, bar);
      return line;
    }));
  }

  async function loadEvents() {
    const results = await Promise.allSettled([archive, current].map(async (url) => {
      const response = await fetch(url, { signal: AbortSignal.timeout(8000) });
      if (!response.ok) throw new Error('event feed unavailable');
      const feed = await response.json();
      if (!Array.isArray(feed.events)) throw new Error('bad event feed');
      return feed.events;
    }));
    feedFailed = results.some((result) => result.status === 'rejected');
    const now = Date.now();
    const rows = results.flatMap((result) => result.status === 'fulfilled' ? result.value : []);
    rows.sort((a, b) => Date.parse(b.startAt) - Date.parse(a.startAt));
    for (const row of rows) {
      const start = Date.parse(row.startAt);
      if (uuid.test(row.id) && row.food?.provided === 'true' && typeof row.title === 'string' &&
          start <= now && now - start < 31 * 86400000) {
        events.set(row.id, { id: row.id, day: dateInSeoul.format(start), title: row.title });
      }
    }
  }

  async function update(action, params = {}, nextMonth = month) {
    if (!client || busy) return;
    busy = true;
    byId('controls').disabled = true;
    byId('retry').disabled = true;
    setStatus('loading');
    try {
      const request = client.rpc('monthly_meals', { p_month: nextMonth, p_action: action, ...params })
        .abortSignal(AbortSignal.timeout(8000));
      const { data, error } = await request;
      if (error || !data) throw error || new Error('missing recap');
      recap = data;
      month = nextMonth;
      unavailable = false;
      if (action === 'join') dismissInvite();
      setStatus(feedFailed ? 'feedError' : action === 'read' ? '' : 'updated');
    } catch (error) {
      unavailable = action === 'read';
      setStatus(error?.code === '23505' ? 'duplicate' :
        action === 'join' ? 'wrongInvite' : action === 'read' ? 'unavailable' : 'failed');
    } finally {
      busy = false;
      render();
      byId('retry').disabled = false;
    }
  }

  async function start() {
    byId('retry').hidden = true;
    try {
      if (!account?.hasSession() || !await account.currentUser()) {
        byId('guest').hidden = false;
        setStatus('');
        render();
        return;
      }
      byId('guest').hidden = true;
      client = await account.client();
      const firstVisit = !recap;
      await Promise.all([loadEvents(), update('read')]);
      if (firstVisit && recap && invite) byId('controls').scrollIntoView();
      if (feedFailed && recap && !unavailable) setStatus('feedError');
      render();
    } catch {
      unavailable = true;
      setStatus('unavailable');
      render();
    }
  }

  byId('month').addEventListener('change', (event) => update('read', {}, event.target.value));
  byId('record').addEventListener('submit', (event) => {
    event.preventDefault();
    update('record', { p_event: byId('event').value });
  });
  function submitGroup(action) {
    byId('nickname').value = byId('nickname').value.trim();
    if (!byId('group').reportValidity()) return;
    const params = { p_nickname: byId('nickname').value };
    if (action === 'join') params.p_group = invite;
    update(action, params);
  }
  byId('create').addEventListener('click', () => submitGroup('create'));
  byId('group').addEventListener('submit', (event) => {
    event.preventDefault();
    submitGroup(invite ? 'join' : 'create');
  });
  byId('leave').addEventListener('click', () => {
    if (window.confirm(tr('leaveConfirm'))) update('leave');
  });
  byId('refresh').addEventListener('click', () => update('read'));
  byId('dismiss').addEventListener('click', () => { dismissInvite(); render(); });
  byId('share').hidden = !navigator.share;
  byId('share').addEventListener('click', async () => {
    try {
      await navigator.share({ title: tr('title'), text: tr('intro'), url: byId('invite').value });
    } catch (error) {
      if (error.name !== 'AbortError') byId('copy').click();
    }
  });
  byId('copy').addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(byId('invite').value);
      setStatus('copied');
    } catch {
      byId('invite').focus();
      byId('invite').select();
      setStatus('copyManual');
    }
  });
  byId('invite').addEventListener('focus', (event) => event.target.select());
  byId('retry').addEventListener('click', start);
  document.addEventListener('babdoduk-lang', render);
  window.addEventListener('hashchange', () => {
    const token = location.hash.slice('#monthly-meals='.length);
    if (!location.hash.startsWith('#monthly-meals=') || !uuid.test(token)) return;
    invite = token;
    try { sessionStorage.setItem(inviteKey, invite); } catch { /* Optional storage. */ }
    render();
  });
  setStatus('loading');
  start();
}());
