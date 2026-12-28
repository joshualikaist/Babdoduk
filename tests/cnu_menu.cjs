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
})();
