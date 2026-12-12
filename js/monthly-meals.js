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

  function tr(key, values = {}) {
    const text = window.BABDODUK_STR[locale()]['lab.monthly.' + key];
    return text.replace(/\{(\w+)\}/g, (_, field) => values[field] ?? '');
  }

  function option(value, text) {
    return new Option(text, value);
  }

  function setStatus(key) {
    status = key;
    byId('status').textContent = key ? tr(key) : '';
  }

  function render() {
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
    byId('summary').textContent = tr('count', { n: recap.records.length }) + ' · ' +
      (priced.length ? tr('saved', { n: priced.length, won: formatter.format(amount) }) : tr('noPrice'));

    const selected = byId('event').value;
    const recorded = new Set(recap.records.map((row) => row.event));
    const choices = [...events.values()].filter((event) => event.day.startsWith(month.slice(0, 7)) && !recorded.has(event.id));
    byId('event').replaceChildren(option('', tr(choices.length ? 'choose' : 'empty')),
      ...choices.map((event) => option(event.id, event.day + ' · ' + event.title)));
    if (choices.some((event) => event.id === selected)) byId('event').value = selected;
    byId('event').disabled = !choices.length;
    byId('record').querySelector('button').disabled = !choices.length;

    byId('log').replaceChildren(...recap.records.map((row) => {
      const line = document.createElement('li');
      line.textContent = events.get(row.event)?.title || tr('logLabel', { day: row.day });
      const undo = document.createElement('button');
      undo.type = 'button';
      undo.textContent = tr('undo');
      undo.addEventListener('click', () => update('undo', { p_event: row.event }));
      line.append(undo);
      return line;
    }));

    byId('group').hidden = !!recap.group;
    byId('join').hidden = !invite;
    byId('sharing').hidden = !recap.group;
    byId('invite').value = recap.group ? location.origin + location.pathname + '#monthly-meals=' + recap.group : '';
    byId('leaders').replaceChildren(...recap.leaders.map((row) => {
      const line = document.createElement('li');
      line.textContent = tr('leader', { rank: row.rank, name: row.nickname, n: row.meals }) +
        (row.own ? ' (' + tr('you') + ')' : '');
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
      if (action === 'join') {
        invite = null;
        try { sessionStorage.removeItem(inviteKey); } catch { /* Optional storage. */ }
        history.replaceState(null, '', '#monthly-meals');
      }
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
        byId('login').hidden = false;
        setStatus('signIn');
        return;
      }
      byId('login').hidden = true;
      client = await account.client();
      await Promise.all([loadEvents(), update('read')]);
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
  if (invite && location.hash.includes('=')) byId('meals').scrollIntoView();
  setStatus('loading');
  start();
}());
