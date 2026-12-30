const assert = require('node:assert/strict');
const handler = require('../api/cnu-menu');
Date.now = () => Date.parse('2026-12-28T15:15:00Z');
const host = 'babdoduk-lab.vercel.app';
const date = '2026-12-29';
const halls = ['제1학생회관','제2학생회관','제3학생회관','제4학생회관','생활과학대학'];
const cell = '<td><li><h3>정식</h3><p>두부<br />무침</p></li></td>';
const rows = ['조식','중식','석식'].map((name,i) =>
  '<tr><td rowspan=2>'+name+'</td><td>직원</td>'+(i ? '' : '<td rowspan="100">link</td>')+
  '<td>운영안함</td>'.repeat(4)+'</tr><tr><td>학생</td>'+cell.repeat(4)+'</tr>').join('');
const page = '<span class="term">2026.12.29</span><table class="menu-tbl type-cap"><th>구분</th>'+
  halls.map(name=>'<th>'+name+'</th>').join('')+'<tbody>'+rows+'</tbody></table>';
let calls = 0, html = page;
global.fetch = async (url, opts) => {
  calls++;
  assert.equal(url,'https://mobileadmin.cnu.ac.kr/food/index.jsp?searchYmd=2026.12.29');
  assert.equal(opts.redirect, 'error');
  return new Response(html,{headers:{'Content-Type':'text/html'}});
};
async function run(changes) {
  const result = {setHeader(){},status(code){this.code=code;return this},end(){},json(data){this.data=data}};
  await handler({headers:{host},method:'GET',query:{date},...changes},result);
  return result;
}
(async()=>{
  assert.equal((await run({headers:{host:'www.babdodukms.com'}})).code,404);
  assert.equal((await run({method:'POST'})).code,405);
  assert.equal((await run({query:{date:'2027-01-04'}})).code,400);
  assert.equal((await run({query:{date,extra:'x'}})).code,400);
  assert.equal(calls,0);
  const ok = await run();
  assert.equal(ok.code,200);
  assert.equal(ok.data.rows.length,12);
  assert.deepEqual(ok.data.rows[0].items,['두부','무침']);
  for(const bad of ['두부','2026.12.29','제3학생회관','rowspan=2']) {
    html = page.replace(bad,'<div>');
    assert.equal((await run()).code,503);
  }

  const before = calls;
  for (const school of ['__proto__', 'yonsei', '', ['snu'], 'not-a-campus']) {
    assert.equal((await run({query:{date, school}})).code, 400);
  }
  assert.equal(calls, before);

  const fixtures = {
    snu: ['snuco.snu.ac.kr', '<input name="date" class="datetime" value="2026-12-29">' +
      '<td class="title">학생회관식당 (1)</td><td class="lunch">두부 : 5,000원<br />문의 12345678</td>'],
    korea: ['www.korea.ac.kr', '<tr><th rowspan="4">2026.12.29. (화)</th>' +
      '<td class="bdrLeft">중식</td><td class="left">두부</td></tr>' +
      '<tr><th>2026.12.30.</th><td class="bdrLeft">중식</td><td class="left">다른날</td></tr>'],
    skku: ['www.skku.edu', '<span class="oneday_date">2026.12.28 ~ 2027.01.03</span>' +
      '<input id="srCategory" name="srCategory" value="L"><h5>은행골식당</h5>' +
      '<div class="weeListWrap"><div>화(12.29)</div><pre>두부</pre></div>' +
      '<div class="weeListWrap"><div>수(12.30)</div><pre>다른날</pre></div>'],
    hanyang: ['fnb.hanyang.ac.kr', {date, shops: [{id:1, name:'학생식당'}],
      menus: [{date, shopId:1, payload:'두부\n문의 12345678', name:'중식', internal:'private'}]}],
    sogang: ['www.sogang.ac.kr', {statusCode:200, data:{menuList:[
      {menuDate:'2026.12.29', menuInfo:[{menu:'두부', internal:'private'}, {category:'휴무', menu:'휴무일'}]}
    ]}}]
  };
  const stage = require('../scripts/stage_seoul_meals.cjs');
  const snapshot = '  const seoulWeek = {\n    sogang: [\n    ],\n  };';
  const files = [JSON.stringify(fixtures.sogang[1])];
  const staged = stage('sogang', files, '2026-12-29 12:00 KST', snapshot);
  assert.ok(staged.includes('두부') && !staged.includes('private'));
  assert.throws(() => stage('sogang', files, '2027-01-05 12:00 KST', snapshot));
  assert.throws(() => stage('skku', files, '2026-12-29 12:00 KST', snapshot));
  const skkuPages = ['은행골식당','금잔디식당','법고을식당'].map(name =>
    fixtures.skku[1].replace('은행골식당', name).replace('2027.01.03', '2027.01.02'));
  const guide = stage('skku', skkuPages, '2026-12-29 12:00 KST', snapshot.replace('sogang', 'skku'));
  assert.equal(guide.match(/두부/g).length, 3);

  for (const [school, [hostName, payload]] of Object.entries(fixtures)) {
    global.fetch = async (url, opts) => {
      assert.equal(new URL(url).hostname, hostName);
      assert.equal(opts.redirect, 'error');
      assert.equal(opts.method || 'GET', school === 'sogang' ? 'POST' : 'GET');
      if (school === 'hanyang') assert.deepEqual(opts.headers, {'x-lang':'ko'});
      if (school === 'sogang') assert.deepEqual(JSON.parse(opts.body), {
        configId:1, stDate:'2026.12.28', enDate:'2027.01.01'
      });
      const json = typeof payload !== 'string';
      return new Response(json ? JSON.stringify(payload) : payload,
        {headers:{'Content-Type':json ? 'application/json' : 'text/html'}});
    };
    const result = await run({query:{date, school}});
    assert.equal(result.code, 200, school);
    assert.equal(result.data.date, date);
    assert.equal(result.data.rows.length, 1);
    assert.deepEqual(result.data.rows[0].items, [school === 'snu' ? '두부 : 5,000원' : '두부']);
    assert.ok(!JSON.stringify(result.data).includes('private'));
    assert.equal((await run({query:{date:'2026-12-31', school}})).code, 503, school);
  }
})();
