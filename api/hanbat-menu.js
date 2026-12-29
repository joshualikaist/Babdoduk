'use strict';

// The student dining hall uses the same weekday set menu as the staff hall.
// Never forward the university's administration fields, raw HTML, or request headers.
const DAY = 86400000;
const week = 'https://www.hanbat.ac.kr/prog/carteGuidance/kor/sub06_030301/C1/getCalendar.do';
const pending = new Map();

async function readWeek(monday) {
  const response = await fetch(week, {
    method: 'POST', body: new URLSearchParams({ bgnde: monday }),
    redirect: 'error', signal: AbortSignal.timeout(6000)
  });
  if (!response.ok) throw new Error('unavailable');
  const chunks = [];
  let size = 0;
  for await (const chunk of response.body) {
    size += chunk.length;
    if (size > 131072) throw new Error('oversized response');
    chunks.push(chunk);
  }
  const { item } = JSON.parse(Buffer.concat(chunks).toString('utf8'));
  if (!Array.isArray(item) || item.length !== 3 ||
      !item.every((row,i) => row.bgnde === monday && row.type === 'ABC'[i] && row.code === 'C1'))
    throw new Error('unexpected week');
  return item[1];
}

module.exports = async function handler(req, res) {
  res.setHeader('Cache-Control','no-store');
  res.setHeader('Access-Control-Allow-Origin','https://babdoduk-lab.vercel.app');
  if (req.headers.host !== 'babdoduk-lab.vercel.app') return res.status(404).end();
  if (req.method !== 'GET') return res.status(405).end();
  const now = new Date(Date.now() + 9 * 3600000);
  const start = Math.floor(now.getTime() / DAY) - (now.getUTCDay()+6)%7;
  const days = Array.from({length:7}, (_,i) => new Date((start+i)*DAY).toISOString().slice(0,10));
  const date = req.query.date;
  const index = days.indexOf(date);
  if (index < 0 || Object.keys(req.query).length !== 1) return res.status(400).end();
  try {
    const rows = [];
    if (index < 5) {
      const monday = days[0];
      if (!pending.has(monday)) pending.set(monday,readWeek(monday).finally(() => pending.delete(monday)));
      const lunch = await pending.get(monday);
      const items = lunch['menu'+(index+1)].split(/\r?\n/).map(s => s.trim()).filter(Boolean);
      if (items.length > 25 || items.some(s => !/^[가-힣A-Za-z0-9 &(),./+%·~*-]{1,90}$/u.test(s) ||
          /(?:\d[ -]?){8}|https?|www\./i.test(s))) throw new Error('invalid menu');
      if (items.length >= 2 && !items.some(s => /휴무|휴일|미운영|휴관|운영안함/.test(s))) {
        rows.push({name:'학생회관', audience:'학생', meal:'중식', label:'백반(5500)', items});
      }
    }
    res.setHeader('Vercel-CDN-Cache-Control','public, s-maxage=3600, stale-while-revalidate=600');
    return res.status(200).json({date,rows,checked:now.toISOString().slice(0,16).replace('T',' ')+' KST'});
  } catch {
    return res.status(503).end();
  }
};
