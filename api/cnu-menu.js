'use strict';

// One requested day of the current Korean week. Never forward request headers or arbitrary URLs.
const HOST = 'babdoduk-lab.vercel.app';
const HALLS = ['제1학생회관', '제2학생회관', '제3학생회관', '제4학생회관', '생활과학대학'];
const DAY = 86400000;
const LIMIT = 256 * 1024;
const pending = new Map();

function check(value) {
  if (!value) throw new Error('Unrecognized menu');
}

function clean(s) {
  const text = s.replace(/&amp;/g, '&').replace(/&nbsp;/g, ' ').trim();
  check(/^[가-힣ㄱ-ㅎㅏ-ㅣA-Za-z0-9 &(),./+%·~*₩-]{1,100}$/u.test(text));
  check(!/(?:\d[ -]?){8}|https?|www\./i.test(text));
  return text;
}

function parse(html, date) {
  check(html.includes('<span class="term">' + date.replaceAll('-', '.') + '</span>'));
  const table = html.split('<table class="menu-tbl type-cap">')[1]?.split('</table>')[0];
  check(table && !/colspan/i.test(table.split('<tbody>')[1]));
  const heads = Array.from(table.matchAll(/<th\b[^>]*>([^<]*)<\/th>/g), m => m[1].trim());
  check(heads.join('|') === ['구분', ...HALLS].join('|'));
  const lines = Array.from(table.split('<tbody>')[1].matchAll(/<tr>([\s\S]*?)<\/tr>/g));
  check(lines.length === 6);
  const rows = [];
  lines.forEach((line, i) => {
    const meal = ['조식', '중식', '석식'][Math.floor(i / 2)];
    const audience = i % 2 ? '학생' : '직원';
    const cells = Array.from(line[1].matchAll(/<td([^>]*)>([\s\S]*?)<\/td>/g));
    if (!(i % 2)) {
      const first = cells.shift();
      check(first[2].trim() === meal && /rowspan=["']?2\b/.test(first[1]));
    }
    check(cells.shift()[2].trim() === audience);
    // Hall 1 links to an undated image spanning all rows. It is not a daily menu.
    if (i === 0) check(/rowspan=["']?100\b/.test(cells.shift()[1]));
    check(cells.length === 4);
    cells.forEach(([, attrs, body], j) => {
      check(!attrs.trim());
      if (!body.trim() || body.trim() === '운영안함') return;
      const menus = Array.from(body.matchAll(/<li>([\s\S]*?)<\/li>/g));
      check(menus.length && menus.length <= 6);
      for (const [, entry] of menus) {
        const label = clean(entry.match(/<h3[^>]*>([^<]*)<\/h3>/)[1]);
        const items = entry.match(/<p>([\s\S]*?)<\/p>/)[1].split(/<br\s*\/?>/i)
          .filter(item => item.trim()).map(clean);
        check(items.length && items.length <= 30);
        rows.push({ name: HALLS[j + 1], meal, audience, label, items });
      }
    });
  });
  return { date, rows };
}

// All campuses use the same day projection. Only meal text from known slots leaves the server.
function dishLines(value) {
  return value.split(/<br\s*\/?>|[\r\n]+/i).map(s => s.replace(/&amp;/g,'&')
    .replace(/&nbsp;|\s+/g,' ').trim()).filter(s => /[가-힣]/.test(s) &&
      /^[가-힣A-Za-z0-9 &(),./+%·~*₩:#-]{1,90}$/u.test(s) &&
      !/(?:\d[ ().-]?){7}|https?|www|문의|공지|계좌|담당|연락|예약|운영|원산지|국내산|수입산|품절|휴무|휴점|휴관|미운영|등록된 식단|미등록|없습니다/i.test(s))
    .slice(0,12);
}

function row(name, meal, items, label = '') {
  return {name, meal, items, label, audience: '학생'};
}

function snu(html, date) {
  check(html.includes('name="date" class="datetime" value="' + date + '"'));
  const halls = ['학생회관식당','자하연식당 2층','3식당','301동식당','302동식당','220동식당'];
  const rows = [];
  for (const block of html.split('<td class="title">').slice(1)) {
    const table = block.split('</tr>')[0];
    const title = table.split('</td>')[0].trim().replace(/^\*\s*/, '');
    const name = halls.find(h => title.startsWith(h + ' ('));
    if (!name) continue;
    for (const [type, meal] of [['breakfast','조식'],['lunch','중식'],['dinner','석식']]) {
      const text = table.split('<td class="' + type + '">')[1]?.split('</td>')[0] || '';
      const items = dishLines(text.split('※')[0]).filter(s => /[0-9]원/.test(s));
      if (items.length) rows.push(row(name, meal, items));
    }
  }
  return rows;
}

function korea(html, date, name) {
  const rows = [];
  let remaining = 0;
  for (const tr of html.split('<tr>').slice(1)) {
    const cells = tr.split('</tr>')[0];
    const day = cells.match(/<th rowspan="([1-9])">(\d{4}\.\d{2}\.\d{2})\./);
    if (cells.includes('<th')) {
      remaining = day && day[2] === date.replaceAll('-', '.') ? Number(day[1]) : 0;
    }
    if (!remaining) continue;
    remaining--;
    const slot = cells.match(/<td class="bdrLeft"[^>]*>(천원의아침|조식|중식|석식)/);
    if (!slot) continue;
    let text = cells.split('<td class="left">')[1]?.split('</td>')[0] || '';
    if (name === '애기능생활관식당') {
      if (!text.includes('[학생식당]')) continue;
      text = text.split('[학생식당]')[1].split('[교직원식당]')[0];
    }
    const items = dishLines(text).filter(s => !s.startsWith('('));
    if (items.length) rows.push(row(name, slot[1] === '천원의아침' ? '조식' : slot[1], items));
  }
  return rows;
}

function skku(html, date, name) {
  const range = html.match(/class="oneday_date">\s*([\d.]{10})\s*~\s*([\d.]{10})/);
  const key = date.replaceAll('-', '.');
  check(range && range[1] <= key && key <= range[2] &&
    html.includes('id="srCategory" name="srCategory" value="L"') && html.includes('<h5>' + name + '</h5>'));
  const block = html.split('<div class="weeListWrap">').find(s =>
    s.split('</div>')[0].includes('(' + key.slice(5) + ')'));
  const items = [...(block || '').matchAll(/<pre>([^<]+)<\/pre>/g)]
    .flatMap(m => dishLines(m[1])).slice(0,24);
  return items.length ? [row(name, '중식', items)] : [];
}

function hanyang(text, date) {
  const data = JSON.parse(text);
  check(data.date === date && Array.isArray(data.shops) && Array.isArray(data.menus));
  const names = ['학생식당','생활과학관 식당','제2학생생활관 식당','신소재공학관 식당'];
  const rows = [];
  for (const menu of data.menus) {
    if (menu.date !== date || typeof menu.payload !== 'string') continue;
    const shop = data.shops.find(s => s.id === menu.shopId);
    if (!shop || !names.includes(shop.name)) continue;
    const meal = /^(조식|중식|석식)/.exec(menu.name)?.[1] ||
      (['즉석','한식','양식'].includes(menu.name) && menu.timeStartAt === '11:00' ? '중식' : '');
    const items = dishLines(menu.payload.replace(/[\[\]]/g,''));
    if (meal && items.length) {
      if (Number.isInteger(menu.price) && menu.price > 0 && menu.price < 100000) items[0] += ' · ' + menu.price + '원';
      rows.push(row(shop.name, meal, items));
    }
  }
  return rows;
}

function sogang(text, date) {
  const data = JSON.parse(text);
  check(data.statusCode === 200);
  const day = data.data.menuList.find(day => day.menuDate === date.replaceAll('-', '.'));
  const rows = [];
  for (const course of day?.menuInfo || []) {
    if (typeof course.menu !== 'string' || /운영없음|휴무/.test(course.category)) continue;
    const items = dishLines(course.menu);
    if (items.length) rows.push(row('베르크만스우정원 학생식당', '중식', items));
  }
  return rows;
}

const campuses = {
  snu: date => [['https://snuco.snu.ac.kr/foodmenu/?date=' + date, snu]],
  korea: () => [[508,'학생회관 학생식당'],[504,'애기능생활관식당']].map(([id,name]) =>
    ['https://www.korea.ac.kr/ko/' + id + '/subview.do', korea, name]),
  skku: () => [[31,2,'은행골식당'],[33,6,'금잔디식당'],[34,4,'법고을식당']].map(([code,id,name]) =>
    ['https://www.skku.edu/skku/campus/support/welfare_11.do?mode=info&conspaceCd=102010' +
      code + '&srResId=' + id + '&srShowTime=W&srCategory=L', skku, name]),
  hanyang: date => [['https://fnb.hanyang.ac.kr/api/v1/fnbm/menus?date=' + date, hanyang]],
  sogang: (date, monday) => {
    const day = offset => new Date((monday + offset) * DAY).toISOString().slice(0,10).replaceAll('-', '.');
    return [['https://www.sogang.ac.kr/api/api/v1/mainKo/menuList', sogang, '', {
      configId: 1, stDate: day(0), enDate: day(4)
    }]];
  }
};

async function readCampus(school, date, monday) {
  const results = await Promise.allSettled(campuses[school](date,monday).map(async ([url,project,name,body]) => {
    const options = body ? { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body) } : {};
    // The public Hanyang API resolves its Korean menu only with the language header.
    if (project === hanyang) options.headers = { 'x-lang': 'ko' };
    const json = project === hanyang || project === sogang;
    const text = await readText(url, json ? 'application/json' : 'text/html', options);
    return project(text, date, name);
  }));
  const rows = results.flatMap(r => r.status === 'fulfilled' ? r.value : []);
  check(rows.length && rows.length <= 60);
  return { date, rows, checked: checkedAt() };
}

function checkedAt() {
  return new Date(Date.now() + 9 * 3600000).toISOString().slice(0,16).replace('T',' ') + ' KST';
}

async function readText(url, mime, options = {}) {
  const response = await fetch(url, { ...options, redirect: 'error', signal: AbortSignal.timeout(6000) });
  check(response.ok && response.headers.get('content-type')?.startsWith(mime));
  const chunks = [];
  let size = 0;
  for await (const chunk of response.body) {
    size += chunk.length;
    check(size <= LIMIT);
    chunks.push(chunk);
  }
  return Buffer.concat(chunks).toString('utf8');
}

async function readDay(date) {
  const url = 'https://mobileadmin.cnu.ac.kr/food/index.jsp?searchYmd=' + date.replaceAll('-', '.');
  const day = parse(await readText(url, 'text/html'), date);
  return { ...day, checked: checkedAt() };
}

module.exports = async function handler(req, res) {
  res.setHeader('Cache-Control', 'no-store');
  res.setHeader('Access-Control-Allow-Origin', 'https://' + HOST);
  if (req.headers.host !== HOST) return res.status(404).end();
  if (req.method !== 'GET') return res.status(405).end();
  const {school, date} = req.query;
  if (school !== undefined && (typeof school !== 'string' || !Object.hasOwn(campuses, school))) {
    return res.status(400).end();
  }
  const now = new Date(Date.now() + 9 * 3600000);
  const monday = Math.floor(now.getTime() / DAY) - (now.getUTCDay() + 6) % 7;
  if (typeof date !== 'string' || !Array.from({length: 7}, (_, i) =>
    new Date((monday + i) * DAY).toISOString().slice(0, 10)).includes(date) ||
    Object.keys(req.query).length !== (school ? 2 : 1)) return res.status(400).end();
  try {
    const key = (school || 'cnu') + ':' + date;
    if (!pending.has(key)) {
      const task = school ? readCampus(school, date, monday) : readDay(date);
      pending.set(key, task.finally(() => pending.delete(key)));
    }
    const data = await pending.get(key);
    res.setHeader('Vercel-CDN-Cache-Control', 'public, s-maxage=3600, stale-while-revalidate=600');
    return res.status(200).json(data);
  } catch {
    return res.status(503).end();
  }
};

// Reuse the same public-field projection when reviewing a saved weekly source offline.
module.exports.weeklySources = { skku: campuses.skku(), sogang: [['', sogang]] };
