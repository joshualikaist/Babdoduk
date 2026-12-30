(function () {
  var MEALS = ['breakfast', 'lunch', 'dinner'];
  var MEAL_END = { breakfast: '09:30', lunch: '13:30', dinner: '19:00' };
  var LOCAL_SHARE = 0.7;
  var CAFETERIA_SHARE = 0.2;
  var MIN_POPULARITY = 4;
  var CATEGORIES = [
    { id: 'chicken', emoji: '🍗', test: function (f) {
      return (/치킨|닭강정|후라이드|양념통닭/.test(f.nameKo) && f.dishType !== 'sandwich' && f.dishType !== 'wrap' &&
        !/버거|반미|라이스|덮밥|샐러드/.test(f.nameKo)) || (f.mainProtein === 'chicken' && f.dishType === 'fried');
    } },
    { id: 'pizza', emoji: '🍕', test: function (f) { return f.dishType === 'pizza'; } },
    { id: 'burger', emoji: '🍔', test: function (f) { return /버거/.test(f.nameKo); } },
    { id: 'jokbal', emoji: '🐷', test: function (f) { return /족발|보쌈/.test(f.nameKo); } },
    { id: 'chinese', emoji: '🥟', test: function (f) { return f.cuisineGroup === 'chinese' || /짜장|짬뽕|탕수육|마라/.test(f.nameKo); } },
    { id: 'bunsik', emoji: '🍢', test: function (f) {
      return f.cuisineGroup === 'snack' || f.dishType === 'street' || /떡볶이|김밥|라면|순대|어묵/.test(f.nameKo);
    } },
    { id: 'japanese', emoji: '🍣', test: function (f) { return f.cuisineGroup === 'japanese'; } },
    { id: 'asian', emoji: '🍜', test: function (f) { return ['southeast-asian', 'indian', 'middle-eastern'].indexOf(f.cuisineGroup) >= 0; } },
    { id: 'western', emoji: '🍝', test: function (f) {
      return ['italian', 'american', 'mexican', 'fusion', 'western', 'french'].indexOf(f.cuisineGroup) >= 0;
    } },
    { id: 'korean', emoji: '🍚', test: function (f) { return f.cuisineGroup === 'korean'; } },
  ];

  function kindOf(f) {
    if (!f || (f.diningMode || []).indexOf('delivery') < 0 || f.category === 'dessert' || f.category === 'drink') return null;
    for (var i = 0; i < CATEGORIES.length; i++) {
      if (CATEGORIES[i].test(f)) return CATEGORIES[i];
    }
    return null;
  }
  function categorize(foods) {
    var out = {};
    CATEGORIES.forEach(function (c) { out[c.id] = []; });
    (foods || []).forEach(function (f) {
      var kind = kindOf(f);
      if (kind) out[kind.id].push(f);
    });
    Object.keys(out).forEach(function (id) { if (out[id].length < 3) delete out[id]; });
    return out;
  }

  function minutes(hhmm) {
    var m = /^(\d{1,2}):(\d{2})$/.exec(String(hhmm || '').trim());
    return m ? Number(m[1]) * 60 + Number(m[2]) : null;
  }
  var MAIN_CAMPUS = /^[EWNS]\d/;
  function servingMeals(data, nowMinutes) {
    var out = [];
    ((data && data.restaurants) || []).forEach(function (resto) {
      if (window.babdodukPartner) {
        if (!Menu.cnuPlaces.some(place => place[0] === resto.building) ||
            resto.id !== window.babdodukSchool + '-' + resto.building) return;
      } else if (!MAIN_CAMPUS.test(String(resto.building || ''))) return;
      MEALS.forEach(function (meal) {
        var m = resto[meal];
        if (!m || !Array.isArray(m.items) || !m.items.length) return;
        var hours = String(m.hours || '');
        var end = minutes((hours.split(/[~\-–]/)[1] || '').trim());
        if (end == null) end = minutes(MEAL_END[meal]);
        if (end > nowMinutes) out.push({ resto: resto, meal: meal, info: m });
      });
    });
    return out;
  }

  function cleanItems(items) {
    return (items || []).map(function (item) { return String(item).replace(/\s*\([\d,*\s]+\)\s*$/, '').trim(); })
      .filter(function (item) { return item && !/^\[?\s*칼로리/.test(item) && !/kcal\]?$/i.test(item); });
  }

  function taste(likes, rerolls) {
    likes = Math.max(0, Number(likes) || 0);
    rerolls = Math.max(0, Number(rerolls) || 0);
    return 2 * (likes + 2) / (likes + rerolls + 4);
  }
  function draw(meals, dishes, rand, votes, campus, nearby) {
    rand = rand || Math.random;
    meals = meals || [];
    dishes = dishes || [];
    votes = votes || {};
    campus = campus || [];
    nearby = nearby || [];
    if ((meals.length || campus.length) && (!(nearby.length || dishes.length) || rand() < LOCAL_SHARE)) {
      if (meals.length && (!campus.length || rand() < CAFETERIA_SHARE / LOCAL_SHARE)) {
        return { meal: meals[Math.floor(rand() * meals.length)] };
      }
      var stores = Array.from(new Set(campus.map(function (item) { return item.store; })));
      var store = stores[Math.floor(rand() * stores.length)];
      var choices = campus.filter(function (item) { return item.store === store; });
      return { campus: choices[Math.floor(rand() * choices.length)] };
    }
    if (nearby.length) {
      var restaurant = nearby[Math.floor(rand() * nearby.length)];
      var menu = restaurant.menus[Math.floor(rand() * restaurant.menus.length)];
      return { nearby: { restaurant: restaurant, menu: menu } };
    }
    if (!dishes.length) return null;
    var weights = dishes.map(function (f) {
      var v = votes[f.id] || {};
      return Math.max(1, Number(f.popularity) || 3) * taste(v.likes, v.rerolls);
    });
    var total = weights.reduce(function (a, b) { return a + b; }, 0), r = rand() * total;
    for (var i = 0; i < dishes.length; i++) { r -= weights[i]; if (r < 0) return { dish: dishes[i] }; }
    return { dish: dishes[dishes.length - 1] };
  }

  window.BabdodukPick = { CATEGORIES: CATEGORIES, categorize: categorize, servingMeals: servingMeals,
    cleanItems: cleanItems, kindOf: kindOf, draw: draw, taste: taste, MIN_POPULARITY: MIN_POPULARITY };

  var app = document.getElementById('pickApp');
  if (!app) return;
  var Foods = window.BabdodukFoods, Menu = window.BabdodukKaistMenu;
  var els = {
    stage: document.getElementById('pickStage'),
    machine: document.getElementById('pickMachine'),
    go: document.getElementById('pickGo'),
    goLabel: document.getElementById('pickGoLabel'),
    result: document.getElementById('pickResult'),
    status: document.getElementById('pickStatus'),
    sound: document.getElementById('pickSound'),
  };
  var state = { cafeteria: null, dishes: null, campus: [], nearby: null, run: null, drawn: 0, last: null, votes: {} };

  function lang() { return window.babdodukGetLang ? window.babdodukGetLang() : 'ko'; }
  function t(key, fallback) {
    var pack = window.BABDODUK_STR && window.BABDODUK_STR[lang()];
    return pack && pack[key] != null ? pack[key] : fallback;
  }
  function fill(s, v) { return String(s).replace(/\{(\w+)\}/g, function (a, k) { return v[k] != null ? v[k] : a; }); }
  function won(value) { return '₩' + value.toLocaleString('en-US'); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (ch) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch];
    });
  }
  function safeHref(url) {
    if (!url) return '';
    try {
      var u = new URL(url, location.href);
      return u.protocol === 'https:' || u.protocol === 'http:' ? u.href : '';
    } catch (e) { return ''; }
  }
  var reducedQuery = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : null;
  var forcedQuery = window.matchMedia ? window.matchMedia('(forced-colors: active)') : null;
  function canAnimate() {
    return !(reducedQuery && reducedQuery.matches) && !(forcedQuery && forcedQuery.matches) && !document.hidden &&
      typeof els.stage.animate === 'function';
  }
  function kstNow() {
    var d = new Date(Date.now() + 9 * 3600 * 1000);
    return { iso: d.toISOString().slice(0, 10), minutes: d.getUTCHours() * 60 + d.getUTCMinutes() };
  }
  function getJson(url) {
    return fetch(url, { cache: 'no-store' }).then(function (r) { if (!r.ok) throw new Error(url); return r.json(); });
  }
  function dishName(f) { return lang() === 'en' ? (f.nameEn || f.nameKo) : f.nameKo; }
  function mealName(meal) { return t('pick.meal.' + meal, { breakfast: '아침', lunch: '점심', dinner: '저녁' }[meal]); }

  // ---- sound: a click per turn of the crank and a ding when the capsule opens, off until turned on ----
  var sound = (function () {
    var ctx = null, on = false;
    try { on = localStorage.getItem('babdoduk-pick-sound') === 'on'; } catch (e) {}
    function tone(freq, at, len, gain) {
      var o = ctx.createOscillator(), g = ctx.createGain();
      o.type = 'triangle';
      o.frequency.value = freq;
      g.gain.setValueAtTime(gain, at);
      g.gain.exponentialRampToValueAtTime(0.0001, at + len);
      o.connect(g).connect(ctx.destination);
      o.start(at);
      o.stop(at + len + 0.02);
    }
    return {
      on: function () { return on; },
      toggle: function () {
        on = !on;
        try { localStorage.setItem('babdoduk-pick-sound', on ? 'on' : 'off'); } catch (e) {}
        return on;
      },
      fx: function (name, delay) {
        if (!on) return;
        var AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return;
        ctx = ctx || new AC();
        var at = ctx.currentTime + (delay || 0) / 1000;
        if (name === 'tick') tone(1650, at, 0.04, 0.05);
        else { tone(880, at, 0.18, 0.09); tone(1320, at + 0.09, 0.32, 0.08); }
      },
    };
  })();
  function paintSound() {
    els.sound.setAttribute('aria-pressed', String(sound.on()));
    els.sound.querySelector('[data-pick-sound-icon]').textContent = sound.on() ? '🔊' : '🔈';
  }

  // ---- data ------------------------------------------------------------------------------------------
  var menuReady = (Menu && Menu.loadTodayMenu ? Menu.loadTodayMenu(getJson) : getJson('data/kaist-menu/latest.json'))
    .then(function (data) { state.cafeteria = data; }, function () {});
  var isCnu = window.babdodukPartner;
  var campusReady = isCnu ? Promise.resolve() : getJson('data/foods/campus-kiosk.json').then(function (data) {
    state.campus = data && Array.isArray(data.items) ? data.items.filter(function (item) {
      return item && item.drawable === true && typeof item.store === 'string' && item.store &&
        typeof item.name === 'string' && item.name;
    }) : [];
  }, function () { state.campus = []; });
  var nearbyReady = isCnu ? Promise.resolve() : getJson('data/foods/nearby-menus.json').then(function (data) {
    if (!data || data.schemaVersion !== 1 || !data.source ||
        data.source.url !== 'https://www.data.go.kr/data/3045247/fileData.do' ||
        !/^\d{4}-\d{2}-\d{2}$/.test(data.source.asOf) || !Array.isArray(data.restaurants)) return;
    var restaurants = [];
    data.restaurants.forEach(function (restaurant) {
      if (!restaurant || typeof restaurant.name !== 'string' || !restaurant.name.trim() ||
          typeof restaurant.address !== 'string' || !restaurant.address.trim() || !Array.isArray(restaurant.menus)) return;
      var menus = restaurant.menus.filter(function (menu) {
        return menu && typeof menu.name === 'string' && menu.name.trim() &&
          Number.isInteger(menu.priceWon) && menu.priceWon > 0;
      });
      if (menus.length) restaurants.push({ name: restaurant.name, address: restaurant.address, menus: menus });
    });
    state.nearby = { restaurants: restaurants, source: data.source };
  }, function () {});
  var PHOTOS = window.BABDODUK_PICK_PHOTOS || { links: [], photos: {} };
  function photoOf(id) {
    var p = PHOTOS.photos[id];
    return p ? { author: p[0], license: p[1], source: p[2], licenseUrl: PHOTOS.links[p[3]] || '',
                 thumb: 'images/worldcup/thumb/' + id } : null;
  }
  var foodsReady = (Foods && Foods.load ? Foods.load() : Promise.reject(new Error('no catalog'))).then(function (foods) {
    var all = foods.filter(function (f) { return kindOf(f) && Number(f.popularity) >= MIN_POPULARITY; });
    var shot = all.filter(function (f) { return photoOf(f.id); });
    state.dishes = shot.length >= 20 ? shot : all;
  }, function () { state.dishes = []; });

  // ---- everyone's taste: read the counts, send one signal at a time ----------------------------------
  var statsApi = isCnu ? null : (function () {
    var c = window.BABDODUK_PUBLIC_FEED_CONFIG;
    try {
      var url = new URL(c.SUPABASE_URL), key = c.SUPABASE_PUBLISHABLE_KEY;
      if (url.protocol !== 'https:' || url.pathname !== '/' || url.search || url.hash || url.username) return null;
      if (!/^sb_publishable_[A-Za-z0-9_-]+$/.test(key)) return null;
      return { base: url.origin + '/rest/v1/', key: key };
    } catch (e) { return null; }
  })();
  function api(path, body) {
    var headers = { apikey: statsApi.key, Authorization: 'Bearer ' + statsApi.key, Accept: 'application/json' };
    if (body) headers['Content-Type'] = 'application/json';
    return fetch(statsApi.base + path, { method: body ? 'POST' : 'GET', headers: headers,
                                         body: body ? JSON.stringify(body) : undefined, cache: 'no-store' })
      .then(function (r) {
        if (!r.ok) throw new Error('unavailable');
        return r.status === 204 ? null : r.json();
      });
  }
  if (statsApi) {
    api('pick_dish_stats?select=dish_id,likes,rerolls').then(function (rows) {
      (rows || []).forEach(function (row) {
        if (row && typeof row.dish_id === 'string') state.votes[row.dish_id] = { likes: Number(row.likes) || 0, rerolls: Number(row.rerolls) || 0 };
      });
    }, function () {});
  }
  function record(signal, dish) {
    if (!statsApi || !dish) return;
    api('rpc/pick_record', { p_dish: dish.id, p_signal: signal }).catch(function () {});
  }

  function servingNow() {
    var now = kstNow();
    if (!state.cafeteria || state.cafeteria.date !== now.iso) return [];
    return servingMeals(state.cafeteria, now.minutes);
  }

  // ---- the machine -----------------------------------------------------------------------------------
  var EASE = { out: 'cubic-bezier(0, 0, 0.15, 1)', io: 'cubic-bezier(0.35, 0, 0.35, 1)',
               bouncy: 'cubic-bezier(0.34, 1.56, 0.64, 1)', arc: 'cubic-bezier(0.2, 0.6, 0.35, 1)' };
  var SHELLS = ['#b19cec', '#f28c8e', '#a8c591', '#f5bc79', '#98b9dc'];
  var CRANK = 260, CRANKS = 3;
  function node(tag, cls, parent) {
    var el = document.createElement(tag);
    el.className = cls;
    if (parent) parent.appendChild(el);
    return el;
  }
  function pose(x, y, r, sx, sy) {
    sx = sx == null ? 1 : sx;
    return 'translate(' + x + 'px, ' + y + 'px) rotate(' + (r || 0) + 'deg) scale(' + sx + ', ' + (sy == null ? sx : sy) + ')';
  }
  function track(run, el, steps) {
    var from = steps[0][0], span = steps[steps.length - 1][0] - from;
    var frames = steps.map(function (step) {
      var frame = { offset: (step[0] - from) / span };
      for (var k in step[1]) frame[k] = step[1][k];
      if (step[2]) frame.easing = step[2];
      return frame;
    });
    var a = el.animate(frames, { delay: from, duration: span, fill: 'both' });
    run.anims.push(a);
    return a;
  }
  function q(sel) { return els.machine.querySelector(sel); }
  function pickEmoji(pick) { return pick.meal ? '🍱' : (pick.campus || pick.nearby) ? '🍽️' : pick.kind.emoji; }

  function capsule(pick) {
    var cap = node('div', 'pk-cap', els.stage), y = node('div', 'pk-cap-y', cap), face = node('div', 'pk-cap-face', y);
    var photo = pick.dish && photoOf(pick.dish.id);
    if (photo) {
      var img = node('img', '', face);
      img.alt = '';
      img.decoding = 'async';
      img.width = 128;
      img.height = 128;
      img.sizes = '128px';
      img.srcset = photo.thumb + '-160.webp 160w, ' + photo.thumb + '-320.webp 320w';
      img.src = photo.thumb + '-320.webp';
    } else {
      face.textContent = pickEmoji(pick);
    }
    node('i', 'pk-cap-shell pk-cap-shell--top', y).style.setProperty('--c', SHELLS[state.drawn % SHELLS.length]);
    node('i', 'pk-cap-shell pk-cap-shell--bottom', y);
    return cap;
  }

  function clearStage() {
    if (state.run) state.run.anims.forEach(function (a) { a.cancel(); });
    state.run = null;
    [].forEach.call(els.stage.querySelectorAll('.pk-cap'), function (c) { c.remove(); });
    els.stage.classList.remove('is-done');
    els.stage.dispatchEvent(new Event('pick-machine-rest'));
  }

  function play(pick) {
    clearStage();
    state.drawn++;
    var cap = capsule(pick);
    if (!canAnimate()) { finish(pick); return; }

    var run = { anims: [], pick: pick };
    state.run = run;
    els.go.setAttribute('aria-busy', 'true');
    els.goLabel.textContent = t('pick.drawing', '뽑는 중…');
    var tP = CRANKS * CRANK, from = tP + 80, tOpen = from + 610, tEnd = tOpen + 300;
    els.stage.dispatchEvent(new CustomEvent('pick-machine-cycle', { detail: { milliseconds: tEnd } }));
    for (var c = 0; c < CRANKS; c++) sound.fx('tick', c * CRANK + 100);
    track(run, els.machine, [[0, { transform: 'none', opacity: 1 }],
                             [tP, { transform: 'none', opacity: 1 }],
                             [tP + 95, { transform: pose(0, 0, -1.2, 1.025, .965), opacity: 1 }, EASE.bouncy],
                             [from + 180, { transform: 'none', opacity: 1 }],
                             [tOpen, { opacity: 1 }], [tEnd, { opacity: .32 }]]);
    var mouth = q('.pk-mouth').getBoundingClientRect(), home = cap.getBoundingClientRect();
    var dx = mouth.left + mouth.width / 2 - (home.left + home.width / 2);
    var dy = mouth.top + mouth.height / 2 - (home.top + home.height / 2);
    var small = 0.36, turn = state.drawn % 2 ? 360 : -360;
    track(run, cap, [[from, { opacity: 0 }], [from + 40, { opacity: 1 }], [tEnd, { opacity: 1 }]]);
    track(run, cap.firstChild, [[from, { transform: pose(dx, dy, 0, small) }, EASE.arc],
                                [from + 300, { transform: pose(dx * 0.4, Math.min(dy, 0) - 40, turn / 2, 0.7) }, 'cubic-bezier(0.55, 0, 0.85, 0.35)'],
                                [from + 520, { transform: pose(0, 0, turn, 1) }], [from + 560, { transform: pose(0, 0, turn, 1.1, 0.9) }],
                                [from + 600, { transform: pose(0, -8, turn, 0.97, 1.03) }], [tOpen, { transform: pose(0, 0, turn, 1) }]]);
    var shells = cap.querySelectorAll('.pk-cap-shell');
    track(run, shells[0], [[tOpen, { transform: 'none', opacity: 1 }, EASE.out],
                           [tEnd, { transform: pose(20, -48, 38, .88), opacity: 0 }]]);
    track(run, shells[1], [[tOpen, { transform: 'none', opacity: 1 }, EASE.out],
                           [tEnd, { transform: pose(-20, 42, -36, .88), opacity: 0 }]]);
    sound.fx('ding', tOpen);
    var last = run.anims[run.anims.length - 1];
    last.finished.then(function () { if (state.run === run) finish(pick); }, function () {});
  }
  function landNow() {
    var run = state.run;
    if (!run) return;
    run.anims.forEach(function (a) { try { a.finish(); } catch (e) {} });
    finish(run.pick);
  }
  function finish(pick) {
    if (state.run) state.run.anims.forEach(function (a) { a.cancel(); });
    state.run = null;
    els.stage.classList.add('is-done');
    els.stage.dispatchEvent(new Event('pick-machine-rest'));
    els.go.removeAttribute('aria-busy');
    els.goLabel.textContent = t('pick.again', '다시 뽑기');
    state.last = pick;
    showResult(pick);
  }

  // ---- the card ---------------------------------------------------------------------------------------
  function showResult(pick, relabel) {
    var html, name;
    if (pick.meal) {
      var s = pick.meal, info = s.info, rows = [];
      name = s.resto.name;
      if (info.hours) rows.push('<li><span>' + esc(t('pick.hours', '시간')) + '</span> ' + esc(info.hours) + '</li>');
      if (info.price) rows.push('<li><span>' + esc(t('pick.price', '가격')) + '</span> ' + esc(info.price) + '</li>');
      if (s.resto.building) rows.push('<li><span>' + esc(t('pick.building', '건물')) + '</span> ' + esc(s.resto.building) + '</li>');
      html = '<p class="pick-result-kicker">🍱 ' + esc(t('pick.kind.cafeteria', '학식')) + ' · ' + esc(mealName(s.meal)) + '</p>' +
        '<h2 class="pick-result-title" tabindex="-1">' + esc(name) + '</h2>' +
        '<ul class="pick-menu">' + cleanItems(info.items).slice(0, 8).map(function (item) { return '<li>' + esc(item) + '</li>'; }).join('') + '</ul>' +
        (rows.length ? '<ul class="pick-facts">' + rows.join('') + '</ul>' : '') +
        '<div class="pick-actions"><a class="pick-btn" href="ggongbab.html' + (isCnu ? '?school=' + window.babdodukSchool : '') + '#menu">' + esc(t('pick.toMenu', '학식 전체 보기')) + '</a></div>';
    } else if (pick.campus) {
      var campus = pick.campus;
      name = campus.name;
      var price = Number.isInteger(campus.priceWon) && campus.priceWon >= 0
        ? '<li><span>' + esc(t('pick.price', '가격')) + '</span> ' + won(campus.priceWon) + '</li>' : '';
      var status = campus.photoStatus === '품절' || campus.photoStatus === '일시품절'
        ? t('pick.photoSoldOut', '품절 표시가 있었어요')
        : campus.photoStatus === '화면별 상이' ? t('pick.photoMixed', '품절일 수 있어요') : '';
      var seasonal = typeof campus.category === 'string' && /여름|겨울|계절/.test(campus.category)
        ? t('pick.seasonal', '계절 메뉴') : '';
      html = '<p class="pick-result-kicker">🍽️ ' + esc(t('pick.kind.campus', '교내 식당')) + '</p>' +
        '<h2 class="pick-result-title" tabindex="-1">' + esc(name) + '</h2>' +
        '<ul class="pick-facts"><li><span>' + esc(t('pick.restaurant', '식당')) + '</span> ' + esc(campus.store) + '</li>' + price + '</ul>' +
        (status ? '<p class="pick-note">' + esc(status) + '</p>' : '') +
        (seasonal ? '<p class="pick-note">' + esc(seasonal) + '</p>' : '') +
        '<p class="pick-note">' + esc(t('pick.campusNote', '가격·판매 여부는 매장에서 확인해 주세요.')) + '</p>';
    } else if (pick.nearby) {
      var place = pick.nearby.restaurant, item = pick.nearby.menu, sourceData = state.nearby.source;
      name = item.name;
      var mapUrl = 'https://map.naver.com/p/search/' + encodeURIComponent(place.name);
      var otherMenus = place.menus.filter(function (menu) { return menu !== item; });
      var openMenus = relabel && els.result.querySelector('.pick-other-menus[open]');
      html = '<p class="pick-result-kicker">🍽️ ' + esc(t('pick.kind.nearby', '학교 근처 식당')) + '</p>' +
        '<h2 class="pick-result-title" tabindex="-1">' + esc(name) + '</h2>' +
        '<ul class="pick-facts pick-place-facts">' +
          '<li><span>' + esc(t('pick.restaurant', '식당')) + '</span> ' + esc(place.name) + '</li>' +
          '<li><span>' + esc(t('pick.listedPrice', '자료 가격')) + '</span> ' + won(item.priceWon) + '</li>' +
          '<li class="pick-address"><span>' + esc(t('pick.address', '주소')) + '</span> ' + esc(place.address) + '</li>' +
        '</ul>' +
        '<div class="pick-actions"><a class="pick-btn" href="' + esc(mapUrl) + '" target="_blank" rel="noopener noreferrer">' +
          esc(t('pick.map', '네이버 지도에서 보기')) + '</a></div>' +
        (otherMenus.length ? '<details class="pick-other-menus"' + (openMenus ? ' open' : '') + '><summary>' +
          esc(t('pick.otherMenus', '이 식당의 다른 메뉴')) + '</summary><ul>' + otherMenus.map(function (menu) {
            return '<li><span>' + esc(menu.name) + '</span> <span>' + won(menu.priceWon) + '</span></li>';
          }).join('') + '</ul></details>' : '') +
        '<p class="pick-credit"><a href="' + esc(sourceData.url) + '" target="_blank" rel="noopener noreferrer">' +
          esc(t('pick.nearbySource', '행정안전부 착한가격업소')) + '</a> · ' +
          esc(fill(t('pick.sourceDate', '{date} 기준'), { date: sourceData.asOf })) + '</p>' +
        '<p class="pick-note">' + esc(t('pick.nearbyNote', '가격과 판매 여부는 방문 전에 확인해 주세요.')) + '</p>';
    } else {
      var dish = pick.dish, photo = photoOf(dish.id), credit = '';
      name = dishName(dish);
      if (photo && photo.author && photo.license) {
        var source = safeHref(photo.source), licence = safeHref(photo.licenseUrl);
        credit = '<p class="pick-credit">' + esc(t('pick.photo', '사진')) + ' · ' +
          (source ? '<a href="' + esc(source) + '" target="_blank" rel="noopener noreferrer">' + esc(photo.author) + '</a>' : esc(photo.author)) + ' · ' +
          (licence ? '<a href="' + esc(licence) + '" target="_blank" rel="noopener noreferrer">' + esc(photo.license) + '</a>' : esc(photo.license)) + '</p>';
      }
      var votes = state.votes[dish.id] || {}, like = '';
      if (statsApi) {
        like = '<div class="pick-actions">' + (pick.liked
          ? '<button type="button" class="pick-like" data-pick-like disabled>' + esc(t('pick.liked', '👍 좋아요!')) + '</button>'
          : '<button type="button" class="pick-like" data-pick-like>' + esc(t('pick.like', '👍 이거 먹을래요')) + '</button>') + '</div>';
        if (votes.likes >= 3) like += '<p class="pick-votes">' + esc(fill(t('pick.votes', '👍 {n}명이 이걸 골랐어요'), { n: votes.likes })) + '</p>';
      }
      html = '<p class="pick-result-kicker">' + esc(t('pick.kind.idea', '메뉴 아이디어')) + ' · ' + pick.kind.emoji + ' ' +
        esc(t('pick.cat.' + pick.kind.id, pick.kind.id)) + '</p>' +
        '<h2 class="pick-result-title" tabindex="-1">' + esc(name) + '</h2>' + like +
        '<p class="pick-note">' + esc(t('pick.shopNote', '메뉴 이름으로 지도에서 식당을 찾아보세요.')) + '</p>' + credit;
    }
    els.result.innerHTML = html;
    if (isCnu) {
      const C = window.babdodukCampus;
      const actions = C.el('div', '', 'campus-actions');
      if (pick.dish) {
        const item = {name:pick.dish.nameKo, en:pick.dish.nameEn || pick.dish.nameKo};
        const save = C.el('button', '', 'campus-action');
        const paint = () => {
          const saved = C.list('dishes').some(r => r.name === item.name);
          save.textContent = C.text(saved ? 'savedDish' : 'saveDish');
          save.setAttribute('aria-pressed',String(saved));
        };
        paint();
        save.onclick = () => {
          if (C.change('dishes',item,save.getAttribute('aria-pressed') === 'true')) paint();
          else save.textContent = C.text('failed');
        };
        const map = C.link(C.text('find'), C.search(item.name));
        map.target = '_blank';
        map.rel = 'noreferrer';
        actions.append(save, map);
      } else if (pick.meal && pick.meal.resto.building) {
        actions.append(C.link(C.text('goMap'), C.url('index','&building=' + encodeURIComponent(pick.meal.resto.building))));
      }
      actions.append(C.link(C.text('goMy'),C.url('my')));
      els.result.append(actions);
    }
    els.result.hidden = false;
    if (relabel) return;
    els.status.textContent = fill(t('pick.landed', '오늘은 {name}!'), { name: name });
    var title = els.result.querySelector('.pick-result-title');
    title.focus({ preventScroll: true });
    var box = els.result.getBoundingClientRect();
    if (box.bottom > window.innerHeight) els.result.scrollIntoView({ block: 'nearest', behavior: canAnimate() ? 'smooth' : 'auto' });
  }

  function go() {
    if (state.run) { landNow(); return; }
    if (state.last && state.last.dish && !state.last.liked && !state.last.passed) {
      state.last.passed = true;
      record('reroll', state.last.dish);
    }
    els.go.setAttribute('aria-busy', 'true');
    els.goLabel.textContent = t('pick.loading', '메뉴 불러오는 중');
    Promise.all([menuReady, foodsReady, campusReady, nearbyReady]).then(function () {
      var pick = draw(servingNow(), state.dishes, null, state.votes, state.campus, state.nearby && state.nearby.restaurants);
      if (pick && pick.dish) pick.kind = kindOf(pick.dish);
      if (!pick) {
        els.go.removeAttribute('aria-busy');
        els.goLabel.textContent = t('pick.go', '메뉴 뽑기');
        els.result.innerHTML = '<p class="pick-note">' + esc(t('pick.error', '메뉴를 불러오지 못했어요.')) + '</p>';
        els.result.hidden = false;
        els.status.textContent = t('pick.error', '메뉴를 불러오지 못했어요.');
        return;
      }
      if (pick.dish) record('draw', pick.dish);
      play(pick);
    });
  }

  els.go.addEventListener('click', go);
  [reducedQuery, forcedQuery].forEach(function (query) {
    if (query && query.addEventListener) query.addEventListener('change', function () {
      if (!canAnimate()) landNow();
    });
  });
  els.result.addEventListener('click', function (e) {
    var button = e.target.closest('[data-pick-like]');
    var pick = state.last;
    if (!button || button.disabled || !pick || !pick.dish || pick.liked) return;
    pick.liked = true;
    record('like', pick.dish);
    button.disabled = true;
    button.textContent = t('pick.liked', '👍 좋아요!');
    els.status.textContent = button.textContent;
  });
  els.sound.addEventListener('click', function () { sound.toggle(); paintSound(); });
  function labelGo() {
    els.goLabel.textContent = state.run ? t('pick.drawing', '뽑는 중…') : state.last ? t('pick.again', '다시 뽑기') : t('pick.go', '메뉴 뽑기');
  }
  document.addEventListener('babdoduk-lang', function () {
    labelGo();
    if (state.last && !state.run) showResult(state.last, true);
  });
  labelGo();
  paintSound();
})();

(function () {
  const draw = document.getElementById('dishDraw');
  if (!draw || !window.babdodukPartner) return;
  document.getElementById('cnuTools').hidden = false;
  const dish = document.getElementById('dishResult');
  let selected;
  function renderDish() {
    const lang = document.documentElement.lang;
    dish.textContent = selected ? (lang === 'en' ? selected.nameEn : selected.nameKo)
      : window.BABDODUK_STR[lang]['cnu.error'];
  }
  draw.addEventListener('click', async function () {
    draw.disabled = true;
    try {
      const foods = await window.BabdodukFoods.load();
      selected = foods[Math.floor(Math.random() * foods.length)];
    } catch {
      selected = null;
    } finally {
      draw.disabled = false;
      renderDish();
    }
  });
  document.addEventListener('babdoduk-lang', function () {
    if (dish.textContent) renderDish();
  });

  const form = document.getElementById('schoolSplit');
  const result = form.querySelector('output');
  form.addEventListener('input', function () { result.textContent = ''; });
  form.addEventListener('submit', function (event) {
    event.preventDefault();
    const bill = window.BabdodukSettle.settle({
      total: form.elements.total.valueAsNumber,
      people: Array.from({length: form.elements.people.valueAsNumber}, () => ({}))
    });
    result.textContent = bill.shares.map(share => '₩' + share.amount.toLocaleString('en-US')).join(' + ');
  });
})();
