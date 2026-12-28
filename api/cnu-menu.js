'use strict';

// One requested day of the current Korean week. Never forward request headers or arbitrary URLs.
const HOST = 'babdoduk-lab.vercel.app';
const HALLS = ['제1학생회관', '제2학생회관', '제3학생회관', '제4학생회관', '생활과학대학'];
const DAY = 86400000;
const LIMIT = 256 * 1024;
const pending = new Map();

function check(value) {
  if (!value) throw new Error('Unrecognized CNU menu');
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

async function readDay(date) {
  const url = 'https://mobileadmin.cnu.ac.kr/food/index.jsp?searchYmd=' + date.replaceAll('-', '.');
  const response = await fetch(url, { redirect: 'error', signal: AbortSignal.timeout(6000) });
  check(response.ok && response.headers.get('content-type')?.startsWith('text/html'));
  const chunks = [];
  let size = 0;
  for await (const chunk of response.body) {
    size += chunk.length;
    check(size <= LIMIT);
    chunks.push(chunk);
  }
  const day = parse(Buffer.concat(chunks).toString('utf8'), date);
  return { ...day, checked: new Date(Date.now() + 9 * 3600000).toISOString().slice(0,16).replace('T',' ') + ' KST' };
}

module.exports = async function handler(req, res) {
  res.setHeader('Cache-Control', 'no-store');
  res.setHeader('Access-Control-Allow-Origin', 'https://' + HOST);
  if (req.headers.host !== HOST) return res.status(404).end();
  if (req.method !== 'GET') return res.status(405).end();
  const date = req.query.date;
  const now = new Date(Date.now() + 9 * 3600000);
  const monday = Math.floor(now.getTime() / DAY) - (now.getUTCDay() + 6) % 7;
  if (typeof date !== 'string' || !Array.from({length: 7}, (_, i) =>
    new Date((monday + i) * DAY).toISOString().slice(0, 10)).includes(date) ||
    Object.keys(req.query).length !== 1) return res.status(400).end();
  try {
    if (!pending.has(date)) pending.set(date, readDay(date).finally(() => pending.delete(date)));
    const data = await pending.get(date);
    res.setHeader('Vercel-CDN-Cache-Control', 'public, s-maxage=3600, stale-while-revalidate=600');
    return res.status(200).json(data);
  } catch {
    return res.status(503).end();
  }
};
