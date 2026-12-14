(function () {
  'use strict';
  var root = document.getElementById('pnControl');
  if (!root) return;
  var button = document.getElementById('pnStart');
  var message = document.getElementById('pnControlStatus');
  var login = document.getElementById('pnControlLogin');
  var steps = document.getElementById('pnSteps');
  var POLL_MS = 5000, ACK_MS = 45000, WATCH_MS = 30 * 60000;
  var storageKey = 'babdoduk-panel-watch';
  var pollTimer, limitTimer, polling = false;
  var lab = location.hostname === 'babdoduk-lab.vercel.app';
  var state = null, failed = false, sending = false, watch = null, notice = '', announced = null;

  function t(key, vars) {
    var lang = document.documentElement.lang === 'en' ? 'en' : 'ko';
    var text = ((window.BABDODUK_STR || {})[lang] || {})['panel.control.' + key] || key;
    Object.keys(vars || {}).forEach(function (k) { text = text.split('{' + k + '}').join(String(vars[k])); });
    return text;
  }
  function isBusy() {
    return !!state && ['starting', 'running', 'publishing'].indexOf(state.state) !== -1;
  }

  function setWatch(value) {
    watch = value;
    try {
      if (watch) sessionStorage.setItem(storageKey, JSON.stringify(watch));
      else sessionStorage.removeItem(storageKey);
    } catch (error) { /* The current tab can still follow the review. */ }
  }

  function paint() {
    var code = state && state.state;
    var busy = isBusy();
    var retryDelay = code === 'rate_limit' ? Date.parse(state.retryAt) - Date.now() : 0;
    var limited = retryDelay > 0;
    var pending = watch && watch.pending;
    clearTimeout(limitTimer);
    if (limited) limitTimer = setTimeout(paint, Math.min(retryDelay, 2147483647));
    button.disabled = !lab || sending || !!watch || limited;
    button.textContent = t(sending || pending ? 'requesting' : watch ? 'busy' : 'start');
    var key = !lab ? 'labOnly' : failed ? 'offline' : notice || (pending || sending ? 'requested' :
      limited ? 'limited' : ['starting', 'running', 'publishing', 'complete', 'failed', 'auth_failed'].indexOf(code) !== -1 ? code :
      watch ? 'loading' : 'ready');
    var time = limited ? new Date(state.retryAt).toLocaleTimeString(document.documentElement.lang === 'en' ? 'en-GB' : 'ko-KR', {
      timeZone: 'Asia/Seoul', hour: '2-digit', minute: '2-digit'
    }) : '';
    var text = t(key, { time: time });
    if (message.textContent !== text) message.textContent = text;
    var account = window.BabdodukAccount;
    login.hidden = !lab || (notice !== 'signin' && account && account.hasSession());
    root.setAttribute('data-state', failed ? 'offline' : pending ? 'requested' : code || 'idle');
    // The live view needs to know a review is on its way, so it does not show the last stopped run as current.
    var working = !!watch;
    // The step is what the runner reports: capturing screens (starting), the reviewers (running), saving (publishing).
    // Before the runner has answered, a requested review is still at the first step.
    var stage = busy ? code : '';
    var step = !working ? 0 : stage === 'publishing' ? 3 : stage === 'running' ? 2 : 1;
    if (steps) {
      steps.hidden = !working;
      Array.prototype.forEach.call(steps.children, function (item, index) {
        var state = index + 1 < step ? 'done' : index + 1 === step ? 'current' : 'todo';
        item.setAttribute('data-state', state);
        if (state === 'current') item.setAttribute('aria-current', 'step'); else item.removeAttribute('aria-current');
      });
    }
    var signal = working + ':' + stage;
    if (signal !== announced) {
      announced = signal;
      document.dispatchEvent(new CustomEvent('babdoduk-panel-busy', { detail: { busy: working, state: stage } }));
    }
  }
  function poll() {
    clearTimeout(pollTimer);
    if (!watch || polling || document.hidden) return;
    if (Date.now() - watch.startedAt > WATCH_MS) {
      notice = watch.pending ? 'unconfirmed' : 'offline';
      setWatch(null);
      state = null;
      failed = false;
      paint();
      return;
    }
    polling = true;
    fetch('/api/panel-control', { cache: 'no-store', signal: AbortSignal.timeout(8000) }).then(function (res) {
      if (!res.ok) throw new Error('offline');
      return res.json();
    }).then(function (body) {
      if (!body || typeof body.state !== 'string' || !Number.isFinite(Date.parse(body.updatedAt))) throw new Error('invalid');
      failed = false;
      if (watch.pending && watch.pending !== body.requestId) {
        if (Date.now() - watch.startedAt >= ACK_MS) {
          notice = 'unconfirmed';
          setWatch(null);
        }
        return;
      }
      state = body;
      notice = '';
      if (isBusy()) {
        if (watch.pending) setWatch({ startedAt: watch.startedAt });
      } else {
        setWatch(null);
        if (body.state === 'complete') document.dispatchEvent(new CustomEvent('babdoduk-panel-complete'));
      }
    }).catch(function () {
      failed = true;
      if (watch.pending && Date.now() - watch.startedAt >= ACK_MS) setWatch(null);
    }).finally(function () {
      polling = false;
      paint();
      if (watch && !document.hidden) pollTimer = setTimeout(poll, POLL_MS);
    });
  }
  button.addEventListener('click', function () {
    if (button.disabled) return;
    notice = ''; failed = false; sending = true; paint();
    var account = window.BabdodukAccount;
    if (!account || !account.hasSession()) { notice = 'signin'; sending = false; paint(); return; }
    var requestId = crypto.randomUUID();
    account.client().then(function (client) { return client.auth.getSession(); }).then(function (res) {
      var session = res && res.data && res.data.session;
      if (!session || !session.access_token) { notice = 'signin'; return null; }
      return fetch('/api/panel-control', {
        method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + session.access_token },
        body: JSON.stringify({ action: 'start', requestId: requestId }), cache: 'no-store', signal: AbortSignal.timeout(8000)
      });
    }).then(function (res) {
      if (!res) return;
      return res.json().then(function (body) {
        if (res.status === 202) {
          state = null;
          setWatch({ pending: requestId, startedAt: Date.now() });
        }
        else if (res.status === 401) notice = 'signin';
        else if (res.status === 403) notice = 'operatorOnly';
        else if (res.status === 409 || (res.status === 429 && body.state === 'rate_limit')) {
          state = body;
          if (isBusy()) setWatch({ startedAt: Date.now() });
        }
        else notice = 'offline';
      });
    }).catch(function () { notice = 'offline'; }).finally(function () {
      sending = false;
      paint();
      if (watch && !document.hidden) pollTimer = setTimeout(poll, POLL_MS);
    });
  });
  document.addEventListener('babdoduk-lang', paint);
  if (lab) {
    try {
      var saved = JSON.parse(sessionStorage.getItem(storageKey));
      if (saved && Number.isFinite(saved.startedAt) && Date.now() - saved.startedAt <= WATCH_MS) watch = saved;
    } catch (error) { /* No previous review to follow. */ }
  }
  paint();
  document.addEventListener('visibilitychange', function () { paint(); poll(); });
  if (watch) setTimeout(poll, 0);
})();
