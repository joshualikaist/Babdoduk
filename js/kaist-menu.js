(function (global) {
  var MEALS = ['breakfast', 'lunch', 'dinner'];
  var hannam = global.babdodukSchool === 'hannam';
  var hanbat = global.babdodukSchool === 'hanbat';
  var cnu = global.babdodukPartner;
  const hbWeek = [
    {
      "date": "2026-12-28",
      "rows": [
        {
          "name": "학생회관",
          "meal": "중식",
          "audience": "학생",
          "label": "백반(5500)",
          "items": [
            "백미밥",
            "팽이두부장국",
            "김치갈비찜",
            "꼬미돈까스",
            "콩자반",
            "깍두기"
          ]
        }
      ]
    },
    {
      "date": "2026-12-29",
      "rows": [
        {
          "name": "학생회관",
          "meal": "중식",
          "audience": "학생",
          "label": "백반(5500)",
          "items": [
            "백미밥",
            "소고기미역국",
            "육즙가득볼카츠",
            "김가루비빔국수",
            "양배추샐러드",
            "포기김치"
          ]
        }
      ]
    },
    {
      "date": "2026-12-30",
      "rows": [
        {
          "name": "학생회관",
          "meal": "중식",
          "audience": "학생",
          "label": "백반(5500)",
          "items": [
            "백미밥",
            "시래기된장국",
            "매운모둠돈육조림",
            "숙주나물무침",
            "츄러스고구마맛탕",
            "포기김치"
          ]
        }
      ]
    },
    {
      "date": "2026-12-31",
      "rows": [
        {
          "name": "학생회관",
          "meal": "중식",
          "audience": "학생",
          "label": "백반(5500)",
          "items": [
            "참치김치밥버거",
            "맑은콩나물국",
            "떡볶이",
            "오복지무침",
            "치커리망고청샐러드",
            "요구르트",
            "깍두기"
          ]
        }
      ]
    }
  ];
  var local = cnu && !hannam && !hanbat && location.hostname === '127.0.0.1' && document.getElementById('cnuLocal');
  // Refreshed by scripts/stage_cnu_meals.py. Only dated menu rows are eligible.
  var labWeek = {
    "checked": "2026-12-29 03:24 KST",
    "days": [
      {
        "date": "2026-12-28",
        "rows": [
          {
            "name": "제2학생회관",
            "meal": "중식",
            "audience": "직원",
            "label": "정식(6000)",
            "items": [
              "소고기국밥(beef included)",
              "메추리알장조림",
              "풋고추된장무침",
              "쑥앙금절편",
              "깍두기"
            ]
          },
          {
            "name": "제3학생회관",
            "meal": "중식",
            "audience": "직원",
            "label": "정식(6000)",
            "items": [
              "차조밥",
              "감자다시마국",
              "짬뽕불고기(pork included)",
              "만두탕수(pork included)",
              "목이버섯겨자채",
              "천사채샐러드",
              "백김치"
            ]
          },
          {
            "name": "제2학생회관",
            "meal": "중식",
            "audience": "학생",
            "label": "정식(4500)",
            "items": [
              "제육야채덮밥(pork included)",
              "맑은우동국물",
              "만두튀김/초간장(pork included)",
              "요쿠르트",
              "깍두기"
            ]
          },
          {
            "name": "제3학생회관",
            "meal": "중식",
            "audience": "학생",
            "label": "정식(4000)",
            "items": [
              "치즈닭갈비덮밥(chicken included)",
              "왕새우튀김"
            ]
          },
          {
            "name": "제4학생회관",
            "meal": "중식",
            "audience": "학생",
            "label": "정식(6000)",
            "items": [
              "부대찌개(pork included)",
              "돈불고기(pork included)",
              "연두부&양념장",
              "새송이들깨무침",
              "깍두기"
            ]
          },
          {
            "name": "생활과학대학",
            "meal": "중식",
            "audience": "학생",
            "label": "정식(6000)",
            "items": [
              "삼겹살김치볶음밥(pork included)",
              "유부된장국",
              "떡갈비(pork included)",
              "햄겨자채(pork included)",
              "단무지"
            ]
          },
          {
            "name": "제3학생회관",
            "meal": "석식",
            "audience": "직원",
            "label": "정식(6000)",
            "items": [
              "꼬치어묵우동",
              "고추마요치킨너겟(chicken included)",
              "망고샐러드",
              "단무지"
            ]
          }
        ]
      },
      {
        "date": "2026-12-29",
        "rows": [
          {
            "name": "제2학생회관",
            "meal": "중식",
            "audience": "직원",
            "label": "정식(6000)",
            "items": [
              "닭볶음탕백반(chicken included)",
              "맑은미역국",
              "타코야끼",
              "콩나물무침",
              "배추김치"
            ]
          },
          {
            "name": "제3학생회관",
            "meal": "중식",
            "audience": "직원",
            "label": "정식(6000)",
            "items": [
              "흑미밥",
              "어묵무국",
              "돼지고기김치볶음(pork included)",
              "온두부&양념장",
              "비엔나브로콜리볶음(pork included)",
              "미역줄기볶음",
              "깍두기"
            ]
          },
          {
            "name": "제2학생회관",
            "meal": "중식",
            "audience": "학생",
            "label": "정식(5500)",
            "items": [
              "고구마치즈돈까스(pork included)"
            ]
          },
          {
            "name": "제3학생회관",
            "meal": "중식",
            "audience": "학생",
            "label": "정식(4000)",
            "items": [
              "고기국수(pork included)",
              "명란마요주먹밥"
            ]
          },
          {
            "name": "제4학생회관",
            "meal": "중식",
            "audience": "학생",
            "label": "정식(6000)",
            "items": [
              "목살필라프&계란후라이(pork included)",
              "맑은우동국물",
              "치킨까스유린기(chicken included)",
              "들기름막국수",
              "배추김치"
            ]
          },
          {
            "name": "생활과학대학",
            "meal": "중식",
            "audience": "학생",
            "label": "정식(6000)",
            "items": [
              "우삼겹갈비탕(beef included)",
              "실곤약야채무침",
              "온두부&양념장",
              "비엔나어묵조림(pork included)",
              "배추김치"
            ]
          },
          {
            "name": "제3학생회관",
            "meal": "석식",
            "audience": "직원",
            "label": "정식(6000)",
            "items": [
              "안동찜닭덮밥(chicken included)",
              "두부된장국",
              "미니돈까스강정(pork included)",
              "숙주나물",
              "배추김치"
            ]
          }
        ]
      },
      {
        "date": "2026-12-30",
        "rows": [
          {
            "name": "제2학생회관",
            "meal": "중식",
            "audience": "직원",
            "label": "정식(6000)",
            "items": [
              "미니샤브전골(beef included)",
              "춘권튀김",
              "단호박샐러드",
              "깻잎지",
              "배추김치"
            ]
          },
          {
            "name": "제3학생회관",
            "meal": "중식",
            "audience": "직원",
            "label": "정식(6000)",
            "items": [
              "매주 수요일은 현미 먹는 날",
              "시금치된장국",
              "닭볶음탕(chicken included)",
              "뿌리채소맛탕",
              "백김치도토리묵무침",
              "오이실곤약냉채",
              "배추김치"
            ]
          },
          {
            "name": "제2학생회관",
            "meal": "중식",
            "audience": "학생",
            "label": "정식(4500)",
            "items": [
              "손만두국(pork included)",
              "비엔나케찹조림(pork included)",
              "도시락김",
              "깍두기"
            ]
          },
          {
            "name": "제3학생회관",
            "meal": "중식",
            "audience": "학생",
            "label": "정식(4000)",
            "items": [
              "일식커리&돈까스(pork included)",
              "닭다리오븐구이(볼케이노소스)(chicken included)"
            ]
          },
          {
            "name": "제4학생회관",
            "meal": "중식",
            "audience": "학생",
            "label": "정식(6000)",
            "items": [
              "야채볶음밥",
              "나가사키짬뽕국",
              "짜장소스(pork included)",
              "비빔만두(pork included)",
              "요구르트",
              "단무지"
            ]
          },
          {
            "name": "생활과학대학",
            "meal": "중식",
            "audience": "학생",
            "label": "정식(6000)",
            "items": [
              "고구마치즈돈까스(pork included)",
              "맑은우동국물",
              "토마토푸실리볶음",
              "망고샐러드",
              "배추김치"
            ]
          },
          {
            "name": "제3학생회관",
            "meal": "석식",
            "audience": "직원",
            "label": "정식(6000)",
            "items": [
              "쌀밥",
              "참치김치찌개",
              "함박스테이크(pork included)",
              "어묵잡채말이튀김",
              "매콤콩나물무침",
              "깍두기"
            ]
          }
        ]
      },
      {
        "date": "2026-12-31",
        "rows": [
          {
            "name": "제2학생회관",
            "meal": "중식",
            "audience": "직원",
            "label": "정식(6000)",
            "items": [
              "순두부육개장(beef included)",
              "찹쌀탕수육(pork included)",
              "청포묵김가루무침",
              "백목이겨자무침",
              "깍두기"
            ]
          },
          {
            "name": "제3학생회관",
            "meal": "중식",
            "audience": "직원",
            "label": "정식(6000)",
            "items": [
              "쌀밥",
              "닭다리백숙(chicken included)",
              "백순대볶음",
              "치커리무침",
              "깍두기"
            ]
          },
          {
            "name": "제2학생회관",
            "meal": "중식",
            "audience": "학생",
            "label": "정식(4500)",
            "items": [
              "목살필라프&계란후라이(pork included)",
              "맑은우동국물",
              "쥬스",
              "깍두기"
            ]
          },
          {
            "name": "제3학생회관",
            "meal": "중식",
            "audience": "학생",
            "label": "정식(4000)",
            "items": [
              "만두전골(pork included)",
              "어니언치킨(chicken included)"
            ]
          },
          {
            "name": "제4학생회관",
            "meal": "중식",
            "audience": "학생",
            "label": "정식(6000)",
            "items": [
              "치즈닭갈비덮밥(chicken included)",
              "유부된장국",
              "우동볶이",
              "타코야끼",
              "단무지"
            ]
          },
          {
            "name": "생활과학대학",
            "meal": "중식",
            "audience": "학생",
            "label": "정식(6000)",
            "items": [
              "목살필라프&계란후라이(pork included)",
              "유부된장국",
              "피쉬앤칩스",
              "곤약우동샐러드",
              "배추김치"
            ]
          }
        ]
      },
      {
        "date": "2027-01-01",
        "rows": []
      },
      {
        "date": "2027-01-02",
        "rows": []
      }
    ]
  };
  var cnuData = local ? JSON.parse(local.textContent) : null;
  var KST_OFFSET = 9 * 60;
  const liveCnu = !hannam && !local && cnu && location.hostname === 'babdoduk-lab.vercel.app';
  const refreshed = new Map();
  if (liveCnu || hanbat) {
    const week = weekDates(ymd(toKst()));
    cnuData = hanbat
      ? { checked: '2026-12-29 13:18 KST', days: hbWeek.filter(day => week.includes(day.date)) }
      : { days: labWeek.days.filter(day => week.includes(day.date)) };
  }

  function refreshCnu(date) {
    if (!liveCnu) return Promise.resolve();
    const prior = refreshed.get(date);
    if (prior && Date.now() < prior.expires) return prior.request;
    const entry = { expires: Date.now() + 3600000 };
    entry.request = fetch('/api/' + global.babdodukSchool + '-menu?date=' + date, {
      credentials: 'omit', redirect: 'error', signal: AbortSignal.timeout(7800)
    }).then(res => {
      if (!res.ok) throw new Error('unavailable');
      return res.json();
    }).then(day => {
      if (day.date !== date || !Array.isArray(day.rows) || typeof day.checked !== 'string' ||
          !day.rows.every(row => places.some(place => place[2] === row.name) &&
            ['직원','학생'].includes(row.audience) && ['조식','중식','석식'].includes(row.meal) &&
            typeof row.label === 'string' && Array.isArray(row.items) &&
            row.items.every(item => typeof item === 'string'))) throw new Error('invalid menu');
      cnuData.days = cnuData.days.filter(old => old.date !== date).concat(day);
    }).catch(() => { entry.expires = Date.now() + 60000; });
    refreshed.set(date, entry);
    return entry.request;
  }
  const places = hannam ? [['B1', 'hnHall', '멘사크리스티']] : hanbat ? [['S2', 'hbHall', '학생회관']] : [
    ['W8-2', 'hall1', '제1학생회관'],
    ['E5', 'hall2', '제2학생회관'],
    ['N7', 'hall3', '제3학생회관'],
    ['E9', 'hall4', '제4학생회관'],
    ['N14', 'life', '생활과학대학'],
    ['N1', 'library', '도서관'],
    ['W7', 'humanities', '인문대학'],
    ['W1', 'industry', '산학연교육연구관']
  ];

  // Translate the local CNU dining rows to the same restaurant/meal shape as KAIST.
  function cnuMenu(date, audience) {
    var day = cnuData && cnuData.days.find(d => d.date === date);
    var restaurants = [];
    for (const row of day ? day.rows : []) {
      if (row.audience !== audience) continue;
      const place = places.find(p => p[2] === row.name);
      const meal = { '조식': 'breakfast', '중식': 'lunch', '석식': 'dinner' }[row.meal];
      const id = global.babdodukSchool + '-' + (place ? place[0] : row.name);
      let restaurant = restaurants.find(r => r.id === id);
      if (!restaurant) {
        restaurant = { id, building: place ? place[0] : '', name: row.name };
        if (place) Object.defineProperty(restaurant, 'name', { enumerable: true, get: () => t('cnu.' + place[1], row.name) });
        restaurants.push(restaurant);
      }
      const block = restaurant[meal] || (restaurant[meal] = { items: [] });
      if (row.label) {
        const price = row.label.match(/^(.+)\(([0-9,]+)\)$/);
        if (price && !block.price) block.price = price[1] + ' · ₩' + Number(price[2].replaceAll(',', '')).toLocaleString('en-US');
        else block.items.push(row.label);
      }
      block.items.push(...row.items);
    }
    return { date, restaurants };
  }
  var FAVORITES_KEY = 'babdoduk-menu-favorites';
  var MEAL_KEY = 'babdoduk-menu-meal';
  if (cnu) {
    FAVORITES_KEY += '-' + global.babdodukSchool;
    MEAL_KEY += '-' + global.babdodukSchool;
  }

  function t(key, fallback) {
    var lang = global.babdodukGetLang ? global.babdodukGetLang() : 'ko';
    var pack = global.BABDODUK_STR && global.BABDODUK_STR[lang];
    if (pack && pack[key] != null) return pack[key];
    return fallback == null ? key : fallback;
  }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (ch) {
      return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[ch];
    });
  }
  function toKst(iso) {
    var d = iso ? new Date(iso) : new Date();
    if (isNaN(d.getTime())) d = new Date();
    return new Date(d.getTime() + (d.getTimezoneOffset() + KST_OFFSET) * 60000);
  }
  function ymd(d) {
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  }
  function defaultMeal(now) {
    var clock = now || toKst();
    var minutes = clock.getHours() * 60 + clock.getMinutes();
    if (minutes < 10 * 60 + 30) return 'breakfast';
    if (minutes < 15 * 60) return 'lunch';
    return 'dinner';
  }
  function mealLabel(key) {
    return t('km.' + key, { breakfast: '아침', lunch: '점심', dinner: '저녁' }[key] || key);
  }
  function dateHeading(isoDate) {
    if (!isoDate) return '';
    var parts = String(isoDate).split('-');
    if (parts.length < 3) return isoDate;
    var d = new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]));
    var lang = global.babdodukGetLang ? global.babdodukGetLang() : 'ko';
    var dows = lang === 'en' ? ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
      : ['일요일', '월요일', '화요일', '수요일', '목요일', '금요일', '토요일'];
    if (lang === 'en') {
      var months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
      return months[d.getMonth()] + ' ' + d.getDate() + ' · ' + dows[d.getDay()];
    }
    return (d.getMonth() + 1) + '월 ' + d.getDate() + '일 · ' + dows[d.getDay()];
  }
  function mealItems(resto, meal) {
    var block = resto && resto[meal];
    return (block && Array.isArray(block.items)) ? block.items : [];
  }
  function hasAnyMeal(resto) {
    return MEALS.some(function (meal) { return mealItems(resto, meal).length > 0; });
  }
  function restaurantsWithMenus(data) {
    return ((data && data.restaurants) || []).filter(hasAnyMeal);
  }
  function isDataForSelectedDate(data, selectedDate) {
    return !!(data && data.date && selectedDate && data.date === selectedDate);
  }
  function isToday(selectedDate, today) {
    return !!selectedDate && selectedDate === (today || ymd(toKst()));
  }
  function isStale(data, today) {
    return !isDataForSelectedDate(data, ymd(today));
  }
  function weekDay(week, iso) {
    var days = week && week.days;
    if (!Array.isArray(days)) return null;
    for (var i = 0; i < days.length; i++) {
      if (days[i] && days[i].date === iso) return days[i];
    }
    return null;
  }
  function payloadFor(data, iso) {
    return data && data.date === iso && Array.isArray(data.restaurants) ? data : null;
  }
  function resolveTodayChoice(latest, week, dated, todayIso) {
    if (payloadFor(latest, todayIso)) return { use: 'latest', data: latest };
    var entry = weekDay(week, todayIso);
    if (entry && entry.available === false) return { use: 'stale', data: latest || null };
    if (payloadFor(dated, todayIso)) return { use: 'dated', data: dated };
    return { use: 'stale', data: latest || null };
  }
  function loadTodayMenu(getJson, now, urls) {
    urls = urls || {};
    var todayIso = ymd(now || toKst());
    if (cnu) return refreshCnu(todayIso).then(() => cnuMenu(todayIso, '학생'));
    var latestUrl = urls.latest || 'data/kaist-menu/latest.json';
    var weekUrl = urls.week || 'data/kaist-menu/week.json';
    var dayBase = urls.dayBase || 'data/kaist-menu/';
    return getJson(latestUrl).then(function (latest) {
      if (!latest || !Array.isArray(latest.restaurants)) throw new Error('bad');
      if (latest.date === todayIso) return latest;
      return getJson(weekUrl).then(function (week) {
        return finish(latest, week);
      }, function () {
        return finish(latest, null);
      });
      function finish(saved, week) {
        var entry = weekDay(week, todayIso);
        if (week && !entry) return saved;
        if (entry && entry.available === false) return saved;
        return getJson(dayBase + todayIso + '.json').then(function (dated) {
          return resolveTodayChoice(saved, week, dated, todayIso).data || saved;
        }, function () {
          return saved;
        });
      }
    });
  }
  function pad2(n) { return String(n).padStart(2, '0'); }
  function utcDay(isoDate) {
    var p = String(isoDate || '').split('-');
    if (p.length < 3) return null;
    var time = Date.UTC(Number(p[0]), Number(p[1]) - 1, Number(p[2]));
    return isNaN(time) ? null : time;
  }
  function isWeekend(isoDate) {
    var time = utcDay(isoDate);
    if (time == null) return false;
    var dow = new Date(time).getUTCDay();
    return dow === 0 || dow === 6;
  }
  function utcYmd(time) {
    var d = new Date(time);
    return d.getUTCFullYear() + '-' + pad2(d.getUTCMonth() + 1) + '-' + pad2(d.getUTCDate());
  }
  function weekDates(todayIso) {
    var time = utcDay(todayIso);
    if (time == null) return [];
    var monday = time - ((new Date(time).getUTCDay() + 6) % 7) * 86400000;
    var out = [];
    for (var i = 0; i < 7; i++) out.push(utcYmd(monday + i * 86400000));
    return out;
  }
  function dayLabel(isoDate) {
    var time = utcDay(isoDate);
    var d = new Date(time);
    var lang = global.babdodukGetLang ? global.babdodukGetLang() : 'ko';
    var dows = lang === 'en' ? ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'] : ['일', '월', '화', '수', '목', '금', '토'];
    var day = d.getUTCDate();
    return { dow: dows[d.getUTCDay()], num: day === 1 ? (d.getUTCMonth() + 1) + '/1' : String(day) };
  }
  function readFavorites() {
    try {
      var raw = JSON.parse(localStorage.getItem(FAVORITES_KEY) || '[]');
      return Array.isArray(raw) ? raw.map(String) : [];
    } catch (err) { return []; }
  }
  function writeFavorites(ids) {
    try { localStorage.setItem(FAVORITES_KEY, JSON.stringify(ids)); } catch (err) {}
  }
  function readSavedMeal() {
    try {
      var saved = localStorage.getItem(MEAL_KEY);
      if (MEALS.indexOf(saved) >= 0) return saved;
    } catch (err) {}
    return '';
  }
  function writeMeal(meal) {
    try { localStorage.setItem(MEAL_KEY, meal); } catch (err) {}
  }
  function focusSelector(host) {
    var el = document.activeElement;
    if (!el || el === host || !host.contains(el)) return '';
    if (el.id) return '#' + el.id;
    var parts = [];
    Array.prototype.forEach.call(el.attributes, function (attr) {
      if (attr.name.indexOf('data-') === 0) parts.push('[' + attr.name + '="' + String(attr.value).replace(/["\\]/g, '') + '"]');
    });
    return parts.length ? el.tagName.toLowerCase() + parts.join('') : '';
  }
  function restoreFocus(host, selector) {
    if (!selector) return;
    var el = host.querySelector(selector);
    if (el && el.focus) el.focus({ preventScroll: true });
  }
  function sortRestaurants(list, favorites) {
    var fav = [];
    var rest = [];
    list.forEach(function (row) {
      if (favorites.indexOf(row.id) >= 0) fav.push(row);
      else rest.push(row);
    });
    fav.sort(function (a, b) { return favorites.indexOf(a.id) - favorites.indexOf(b.id); });
    return fav.concat(rest);
  }
  function attach(host, options) {
    options = options || {};
    var today = ymd(toKst());
    var audience = '학생';
    var hall = '';
    if (cnu) {
      var selectedBuilding = new URLSearchParams(location.search).get('building');
      if (places.slice(1, 5).some(p => p[0] === selectedBuilding)) hall = selectedBuilding;
      options.getData = () => cnuMenu(today, audience);
      options.getDay = date => cnuMenu(date, audience);
    }
    var state = {
      status: 'loading',
      data: null,
      error: '',
      meal: readSavedMeal() || (cnu ? 'lunch' : defaultMeal(toKst())),
      favorites: readFavorites(),
      expanded: {},
      showStale: false,
      host: host,
      today: today,
      week: weekDates(today),
      selected: today,
      weekIndex: null,
      otherWeek: false,
      days: {}
    };
    function emit() {
      if (typeof options.onChange === 'function') options.onChange(snapshot());
    }
    function snapshot() {
      var todayIso = ymd(toKst());
      var stale = !isDataForSelectedDate(state.data, todayIso);
      return {
        status: state.status,
        stale: stale,
        weekend: isWeekend(todayIso),
        meal: state.meal,
        restaurantCount: (!stale && state.data) ? restaurantsWithMenus(state.data).length : 0,
        data: state.data,
        error: state.error,
        selectedDate: state.selected
      };
    }
    function selectedToday() { return isToday(state.selected, state.today); }
    function weekEntry(date) {
      var index = state.weekIndex;
      if (!index || !Array.isArray(index.days)) return null;
      return index.days.filter(function (row) { return row && row.date === date; })[0] || null;
    }
    function visibleRestaurants(data) {
      var list = (data && data.restaurants) || [];
      var withMeal = list.filter(function (row) { return (!hall || row.building === hall) && mealItems(row, state.meal).length > 0; });
      return sortRestaurants(withMeal, state.favorites);
    }
    function cardHtml(resto) {
      var meal = resto[state.meal] || {};
      var items = mealItems(resto, state.meal);
      var expanded = !!state.expanded[resto.id];
      var shown = expanded ? items : items.slice(0, 5);
      var fav = state.favorites.indexOf(resto.id) >= 0;
      var html = '<article class="km-card" data-km-id="' + esc(resto.id) + '">';
      html += '<div class="km-card-head"><div><p class="km-resto">' + esc(resto.name || resto.id) + '</p>';
      if (resto.building) html += '<span class="km-building">' + esc(resto.building) + '</span>';
      html += '</div><button type="button" class="km-fav" data-km-fav="' + esc(resto.id) + '" aria-pressed="' + fav + '" aria-label="' + esc(fav ? t('km.unfav', '즐겨찾기 해제') : t('km.fav', '즐겨찾기')) + '">' + (fav ? '★' : '☆') + '</button></div>';
      html += '<ul class="km-items">';
      shown.forEach(function (item) { html += '<li>' + esc(item) + '</li>'; });
      html += '</ul>';
      if (items.length > 5) {
        html += '<button type="button" class="km-expand" data-km-expand="' + esc(resto.id) + '" aria-expanded="' + expanded + '">' +
          esc(expanded ? t('km.collapse', '메뉴 접기 ↑') : t('km.expand', '전체 메뉴 {n}개 보기 ↓').replace('{n}', String(items.length))) + '</button>';
      }
      if (meal.price || meal.kcal) {
        html += '<div class="km-meta">';
        if (meal.price) html += '<span class="km-price">' + esc(meal.price) + '</span>';
        if (meal.kcal) html += '<span class="km-kcal">' + esc(meal.kcal) + '</span>';
        html += '</div>';
      }
      if (cnu && resto.building) html += '<a class="km-expand cnu-map-link" href="/?school=' + global.babdodukSchool + '&amp;building=' +
        esc(resto.building) + '">' + esc(t('cnu.map')) + '</a>';
      return html + '</article>';
    }
    function emptyHtml(data, todayStale) {
      var title = todayStale ? t('km.staleEmpty', '오늘 메뉴가 아직 없어요.')
        : (selectedToday() ? t('km.emptyTitle', '오늘 이 시간대 메뉴가 없어요.') : t('km.emptyMeal', '이 시간대 메뉴가 없어요.'));
      var html = '<div class="gg-state"><strong>' + esc(title) + '</strong>';
      MEALS.forEach(function (meal) {
        if (meal === state.meal) return;
        var n = ((data && data.restaurants) || []).filter(function (row) { return mealItems(row, meal).length; }).length;
        if (n) html += '<button type="button" class="km-cta is-ghost" data-km-meal="' + meal + '">' + esc(t('km.mealLink', '{meal} 메뉴 보기').replace('{meal}', mealLabel(meal))) + '</button>';
      });
      html += '<button type="button" class="km-cta is-ghost" data-hub-tab="free">' + esc(t('km.toFree', '꽁밥 보러가기')) + '</button>';
      return html + '</div>';
    }
    function daysHtml() {
      var html = '<div class="km-days" role="group" aria-label="' + esc(t('km.daysAria', '날짜')) + '">';
      state.week.forEach(function (date, idx) {
        var on = date === state.selected;
        var isTodayDate = isToday(date, state.today);
        var label = dayLabel(date);
        var aria = dateHeading(date) + (isTodayDate ? ' · ' + t('km.today', '오늘') : '');
        html += '<button type="button" class="km-day' + (isTodayDate ? ' is-today' : '') + '" data-km-date="' + esc(date) +
          '" aria-pressed="' + on + '"' + (isTodayDate ? ' aria-current="date"' : '') + ' aria-label="' + esc(aria) + '">' +
          '<span class="km-day-dow" aria-hidden="true">' + esc(label.dow) + '</span>' +
          '<span class="km-day-num" aria-hidden="true">' + esc(label.num) + '</span>' +
          (isTodayDate ? '<span class="km-day-today" aria-hidden="true">' + esc(t('km.today', '오늘')) + '</span>' : '') +
          '</button>';
      });
      return html + '</div>';
    }
    function mealsHtml() {
      var html = '<div class="km-meals" role="group" aria-label="' + esc(t('km.mealsAria', '식사 시간')) + '">';
      MEALS.forEach(function (meal) {
        html += '<button type="button" class="km-meal" data-km-meal="' + meal + '" aria-pressed="' + (state.meal === meal) + '">' + esc(mealLabel(meal)) + '</button>';
      });
      return html + '</div>';
    }
    function subHtml(dateText, count) {
      var html = '<div class="km-sub"><p class="km-date">' + esc(dateText) + '</p>';
      if (count != null) html += '<p class="km-count">' + esc(t('km.count', '{meal} 메뉴 {n}곳').replace('{meal}', mealLabel(state.meal)).replace('{n}', String(count))) + '</p>';
      return html + '</div>';
    }
    function menuHtml(data, todayStale) {
      var rows = visibleRestaurants(data);
      var html = mealsHtml();
      if (!rows.length) return html + emptyHtml(data, todayStale);
      html += '<div class="km-grid">';
      rows.forEach(function (row) { html += cardHtml(row); });
      return html + '</div>';
    }
    function todayHtml() {
      if (state.status === 'loading') {
        return subHtml(dateHeading(state.selected)) + '<div class="gg-skeleton"></div><div class="gg-skeleton"></div>';
      }
      if (state.status === 'error') {
        return subHtml(dateHeading(state.selected)) +
          '<div class="gg-state"><strong>' + esc(t('km.errorTitle', '오늘 메뉴를 불러오지 못했어요.')) + '</strong>' +
          esc(options.freeCountText || '') +
          '<br><button type="button" class="km-cta" data-km-retry>' + esc(t('gg.retry', '다시 시도')) + '</button>' +
          '<button type="button" class="km-cta is-ghost" data-hub-tab="free">' + esc(t('km.toFree', '꽁밥 보러가기')) + '</button></div>';
      }
      if (isDataForSelectedDate(state.data, state.selected)) {
        return subHtml(dateHeading(state.selected), visibleRestaurants(state.data).length) + menuHtml(state.data, false);
      }
      var staleTitle = isWeekend(state.selected) ? t('km.weekendTitle', '주말엔 학식이 없어요.') : t('km.staleTitle', '오늘 메뉴가 아직 안 올라왔어요.');
      var html = '<div class="km-warn" data-km-stale="1"><strong>' + esc(staleTitle) + '</strong><br>' +
        esc(t('km.staleSaved', '최근 메뉴:')) + ' ' + esc(dateHeading(state.data && state.data.date)) +
        '<br><button type="button" class="km-stale-toggle" data-km-stale-toggle>' +
        esc(state.showStale ? t('km.hideStale', '최근 메뉴 숨기기') : t('km.showStale', '최근 메뉴 보기')) + '</button></div>';
      if (!state.showStale) return subHtml(dateHeading(state.selected)) + html + mealsHtml() + emptyHtml(state.data, true);
      return subHtml(t('km.recentTitle', '최근 학식 메뉴') + ' · ' + dateHeading(state.data && state.data.date),
        visibleRestaurants(state.data).length) + html + menuHtml(state.data, false);
    }
    function otherDayHtml() {
      var entry = state.days[state.selected];
      var heading = dateHeading(state.selected);
      if (!entry || entry.status === 'loading') {
        return subHtml(heading) + mealsHtml() + '<div class="gg-skeleton"></div><div class="gg-skeleton"></div>';
      }
      if (entry.status === 'available') {
        return subHtml(heading, visibleRestaurants(entry.data).length) + menuHtml(entry.data, false);
      }
      if (entry.status === 'failed') {
        return subHtml(heading) + mealsHtml() + '<div class="gg-state" data-km-day-state="failed"><strong>' +
          esc(t('km.dayError', '메뉴를 불러오지 못했어요.')) + '</strong><br><button type="button" class="km-cta" data-km-retry-day>' +
          esc(t('gg.retry', '다시 시도')) + '</button></div>';
      }
      return subHtml(heading) + mealsHtml() + '<div class="gg-state" data-km-day-state="none"><strong>' +
        esc(t('km.noMenuYet', '아직 올라온 메뉴가 없어요.')) + '</strong></div>';
    }
    function render() {
      if (!state.host) return;
      if (hannam) {
        state.host.innerHTML = '<div class="km-head"><h2>' + esc(t('cnu.hnHall')) + '</h2></div>' +
          '<p>' + esc(t('cnu.hnPortal')) + '</p>';
        return;
      }
      var focus = focusSelector(state.host);
      var html = '<div class="km-head"><h2>' + esc(t('km.title', '이번 주 학식')) + '</h2></div>' + daysHtml();
      html += selectedToday() ? todayHtml() : otherDayHtml();
      if (cnu) {
        var checked = document.getElementById('cnuChecked');
        var selected = cnuData && cnuData.days.find(day => day.date === state.selected);
        if (checked && cnuData) checked.textContent = selected
          ? t('cnu.checked') + ' · ' + (selected.checked || cnuData.checked || labWeek.checked)
          : t(hanbat ? 'cnu.hbMissing' : 'cnu.unavailable');
        var source = document.getElementById('cnuSource');
        if (source && hanbat) {
          source.dataset.i18n = 'cnu.hbMenu';
          source.textContent = t('cnu.hbMenu');
          source.href = 'https://www.hanbat.ac.kr/prog/carteGuidance/kor/sub06_030301/C1/calendar.do';
        } else if (source) source.href = 'https://mobileadmin.cnu.ac.kr/food/index.jsp?searchYmd=' + state.selected.replaceAll('-', '.');
        if (!cnuData) html = '<div class="gg-state">' + esc(t(hanbat ? 'cnu.hbMissing' : 'cnu.unavailable')) + '</div>';
        else if (!hanbat) html += '<div class="cnu-options"><select id="cnuAudience" aria-label="' + esc(t('cnu.audience')) +
          '"></select><select id="cnuHall" aria-label="' + esc(t('cnu.hall')) +
          '"></select><button class="km-cta" id="cnuPick">' + esc(t('cnu.pick')) + '</button><output id="cnuPicked"></output></div>';
      }
      state.host.innerHTML = html;
      if (cnuData && !hanbat) {
        var audienceSelect = state.host.querySelector('#cnuAudience');
        var hallSelect = state.host.querySelector('#cnuHall');
        audienceSelect.add(new Option(t('cnu.student'), '학생'));
        audienceSelect.add(new Option(t('cnu.staff'), '직원'));
        audienceSelect.value = audience;
        hallSelect.add(new Option(t('cnu.allHalls'), ''));
        places.slice(1, 5).forEach(p => hallSelect.add(new Option(t('cnu.' + p[1]), p[0])));
        hallSelect.value = hall;
        audienceSelect.onchange = function () {
          audience = this.value;
          state.days = {};
          state.data = options.getData();
          selectDate(state.selected);
          emit();
        };
        hallSelect.onchange = function () { hall = this.value; render(); };
        var pick = state.host.querySelector('#cnuPick');
        var choices = visibleRestaurants(options.getDay(state.selected));
        pick.disabled = choices.length === 0;
        pick.onclick = function () {
          var r = choices[Math.floor(Math.random() * choices.length)];
          state.host.querySelector('#cnuPicked').textContent = r.name + ' · ' + r[state.meal].items.slice(0, 2).join(' · ');
        };
      }
      restoreFocus(state.host, focus);
    }
    function load() {
      state.status = 'loading';
      render();
      emit();
      if (typeof options.getData === 'function') {
        try {
          state.data = options.getData();
          if (!state.data || !Array.isArray(state.data.restaurants)) throw new Error('bad');
          state.status = 'ready';
          state.error = '';
        } catch (err) {
          state.status = 'error';
          state.data = null;
          state.error = 'bad payload';
        }
        render();
        emit();
        return;
      }
      loadTodayMenu(function (url) {
        return fetch(url, { cache: 'no-store' }).then(function (res) {
          if (!res.ok) throw new Error('missing');
          return res.json();
        });
      }, toKst(), {
        latest: options.url || 'data/kaist-menu/latest.json',
        week: options.weekUrl || 'data/kaist-menu/week.json',
        dayBase: options.dayBase || 'data/kaist-menu/'
      }).then(function (data) {
        if (!data || !Array.isArray(data.restaurants)) throw new Error('bad');
        state.data = data;
        state.status = 'ready';
        state.error = '';
        if (data.date) state.days[data.date] = { status: 'available', data: data };
        render();
        emit();
      }).catch(function () {
        state.status = 'error';
        state.data = null;
        state.error = 'unavailable';
        render();
        emit();
      });
    }
    var weekRequest = null;
    function ensureWeek() {
      if (!weekRequest) {
        weekRequest = fetch(options.weekUrl || 'data/kaist-menu/week.json', { cache: 'no-store' }).then(function (res) {
          if (!res.ok) throw new Error('missing');
          return res.json();
        }).then(function (index) {
          if (!index || !Array.isArray(index.days)) return;
          if (index.weekStart === state.week[0]) state.weekIndex = index;
          else state.otherWeek = true;
        }).catch(function () {});
      }
      return weekRequest;
    }
    function loadDay(date) {
      if (typeof options.getDay === 'function') {
        var fixture = null;
        try { fixture = options.getDay(date); } catch (err) { fixture = null; }
        state.days[date] = isDataForSelectedDate(fixture, date) && restaurantsWithMenus(fixture).length
          ? { status: 'available', data: fixture } : { status: 'none' };
        render();
        return;
      }
      state.days[date] = { status: 'loading' };
      render();
      var base = options.dayBase || 'data/kaist-menu/';
      ensureWeek().then(function () {
        var known = weekEntry(date);
        if (!known && state.otherWeek) return 'none';
        if (known && known.available === false) return known.status === 'FETCH_FAILED' ? 'failed' : 'none';
        return fetch(base + date + '.json', { cache: 'no-store' }).then(function (res) {
          if (res.status === 404) return null;
          if (!res.ok) throw new Error('unavailable');
          return res.json();
        }).then(function (data) {
          if (data === null) return known && known.status === 'FETCH_FAILED' ? 'failed' : 'none';
          return data;
        });
      }).then(function (result) {
        if (result === 'none' || result === 'failed') state.days[date] = { status: result };
        else if (isDataForSelectedDate(result, date) && Array.isArray(result.restaurants)) {
          state.days[date] = { status: 'available', data: result };
        } else state.days[date] = { status: 'failed' };
        render();
      }).catch(function () {
        state.days[date] = { status: 'failed' };
        render();
      });
    }
    function updateCnuDay(date) {
      if (!liveCnu) return;
      const prior = refreshed.get(date);
      if (prior && Date.now() < prior.expires) return;
      refreshCnu(date).then(() => {
        delete state.days[date];
        if (date === state.today) {
          state.data = options.getData();
          emit();
        }
        if (state.selected !== date) return;
        if (date === state.today) render();
        else loadDay(date);
      });
    }
    function selectDate(date) {
      if (state.week.indexOf(date) < 0) return;
      state.selected = date;
      updateCnuDay(date);
      var entry = state.days[date];
      if (!isToday(date, state.today) && (!entry || entry.status === 'failed' || entry.status === 'none')) {
        loadDay(date);
        return;
      }
      render();
    }
    function onClick(e) {
      var dayBtn = e.target.closest && e.target.closest('[data-km-date]');
      if (dayBtn) {
        selectDate(dayBtn.getAttribute('data-km-date'));
        return;
      }
      var mealBtn = e.target.closest && e.target.closest('[data-km-meal]');
      if (mealBtn) {
        var meal = mealBtn.getAttribute('data-km-meal');
        if (MEALS.indexOf(meal) >= 0) {
          state.meal = meal;
          writeMeal(meal);
          render();
          emit();
        }
        return;
      }
      var favBtn = e.target.closest && e.target.closest('[data-km-fav]');
      if (favBtn) {
        var id = favBtn.getAttribute('data-km-fav');
        var idx = state.favorites.indexOf(id);
        if (idx >= 0) state.favorites.splice(idx, 1);
        else state.favorites.push(id);
        writeFavorites(state.favorites);
        render();
        return;
      }
      var exp = e.target.closest && e.target.closest('[data-km-expand]');
      if (exp) {
        var rid = exp.getAttribute('data-km-expand');
        state.expanded[rid] = !state.expanded[rid];
        render();
        return;
      }
      if (e.target.closest && e.target.closest('[data-km-stale-toggle]')) {
        state.showStale = !state.showStale;
        render();
        return;
      }
      if (e.target.closest && e.target.closest('[data-km-retry-day]')) {
        weekRequest = null;
        loadDay(state.selected);
        return;
      }
      if (e.target.closest && e.target.closest('[data-km-retry]')) {
        load();
      }
    }
    function onKeydown(e) {
      var day = e.target.closest && e.target.closest('[data-km-date]');
      if (!day) return;
      var idx = state.week.indexOf(day.getAttribute('data-km-date'));
      var next = { ArrowLeft: idx - 1, ArrowRight: idx + 1, Home: 0, End: state.week.length - 1 }[e.key];
      if (next == null || next < 0 || next >= state.week.length) return;
      e.preventDefault();
      var target = state.host.querySelector('[data-km-date="' + state.week[next] + '"]');
      if (target) target.focus();
    }
    host.addEventListener('click', onClick);
    host.addEventListener('keydown', onKeydown);
    function mount(nextHost) {
      if (nextHost && nextHost !== state.host) {
        state.host.removeEventListener('click', onClick);
        state.host.removeEventListener('keydown', onKeydown);
        state.host = nextHost;
        state.host.addEventListener('click', onClick);
        state.host.addEventListener('keydown', onKeydown);
      } else if (nextHost) state.host = nextHost;
      render();
    }
    load();
    updateCnuDay(today);
    if (cnu && !hannam) {
      const date = new URLSearchParams(location.search).get('date');
      if (date && date !== today) selectDate(date);
    }
    return {
      mount: mount,
      snapshot: snapshot,
      setFreeCountText: function (text) { options.freeCountText = text; }
    };
  }

  global.BabdodukKaistMenu = {
    cnuData: cnuData, cnuPlaces: places,
    attach: attach,
    defaultMeal: defaultMeal,
    isStale: isStale,
    resolveTodayChoice: resolveTodayChoice,
    loadTodayMenu: loadTodayMenu,
    isDataForSelectedDate: isDataForSelectedDate,
    isToday: isToday,
    isWeekend: isWeekend,
    weekDates: weekDates,
    restaurantsWithMenus: restaurantsWithMenus
  };
})(window);
