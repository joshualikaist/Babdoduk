const assert = require('node:assert/strict');
const handler = require('../api/hanbat-menu');
Date.now = () => Date.parse('2026-12-28T15:15:00Z');
const host = 'babdoduk-lab.vercel.app';
const date = '2026-12-29';
const item = ['A','B','C'].map(type => ({
  type, code:'C1', bgnde:'2026-12-28', menu2:'쌀밥\r\n배추김치', menu5:'신정', writer:'omit'
}));
let calls = 0;
global.fetch = async (url, opts) => {
  calls++;
  assert.equal(url,'https://www.hanbat.ac.kr/prog/carteGuidance/kor/sub06_030301/C1/getCalendar.do');
  assert.equal(opts.body.toString(),'bgnde=2026-12-28');
  assert.equal(opts.redirect,'error');
  return new Response(JSON.stringify({item}));
};
async function run(changes) {
  const result = {setHeader(){},status(code){this.code=code;return this},end(){},json(data){this.data=data}};
  await handler({headers:{host},method:'GET',query:{date},...changes}, result);
  return result;
}
(async()=>{
  assert.equal((await run({headers:{host:'www.babdodukms.com'}})).code,404);
  assert.equal((await run({query:{date:'2027-01-04'}})).code,400);
  assert.equal((await run({query:{date:'2027-01-02'}})).data.rows.length,0);
  assert.equal(calls,0);
  const ok = await run();
  assert.equal(ok.code,200);
  assert.deepEqual(ok.data.rows,[{name:'학생회관',audience:'학생',meal:'중식',label:'백반(5500)',items:['쌀밥','배추김치']}]);
  assert.ok(!JSON.stringify(ok.data).includes('omit'));
  assert.equal((await run({query:{date:'2027-01-01'}})).data.rows.length,0);
  item[1].menu2='<img>\n쌀밥';
  assert.equal((await run()).code,503);
  item[1].bgnde='2026-12-21';
  item[1].menu2='된장국\n쌀밥';
  assert.equal((await run()).code,503);
})();
