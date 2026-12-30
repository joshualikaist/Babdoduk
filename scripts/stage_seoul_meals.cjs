// Offline review of public weekly meal boards. Does not fetch or publish anything.
const fs = require('node:fs');
const path = require('node:path');
const { weeklySources } = require('../api/cnu-menu.js');

function stage(school, files, checked, source) {
  if (!Object.hasOwn(weeklySources, school) || files.length !== weeklySources[school].length)
    throw Error('Expected skku with three public dining pages, or sogang with one public week.');
  if (!/^\d{4}-\d\d-\d\d \d\d:\d\d KST$/.test(checked)) throw Error('Expected YYYY-MM-DD HH:mm KST');
  const date = new Date(checked.slice(0,16).replace(' ', 'T') + 'Z');
  if (!date.toISOString().startsWith(checked.slice(0,16).replace(' ', 'T'))) throw Error('Invalid date');
  date.setUTCDate(date.getUTCDate() - (date.getUTCDay() + 6) % 7);
  const days = [];
  const length = school === "skku" ? 6 : 5;
  for (let i = 0; i < length; i++, date.setUTCDate(date.getUTCDate() + 1)) {
    const day = date.toISOString().slice(0,10);
    const rows = weeklySources[school].flatMap(([,project,name], j) => project(files[j], day, name));
    if (rows.length > 60) throw Error('Unexpected row count');
    if (!rows.length) continue;
    const items = rows.map(row => '        ' + JSON.stringify(row).replaceAll('<','\\u003c') + ',');
    days.push("      { date: '" + day + "', savedAt: '" + checked + "', rows: [", ...items, '      ] },');
  }
  if (!days.length) throw Error('No public meals in this week');
  const start = '    ' + school + ': [\n';
  const offset = source.indexOf(start, source.indexOf('  const seoulWeek = {'));
  const end = source.indexOf('\n    ],', offset);
  if (offset < 0 || end < 0 || !source.includes('  const seoulWeek = {')) throw Error('Missing snapshot');
  return source.slice(0, offset + start.length) + days.join('\n') + source.slice(end);
}

if (require.main === module) {
  const [school, checked, ...paths] = process.argv.slice(2);
  const file = path.join(__dirname, '../js/kaist-menu.js');
  const input = paths.map(name => {
    if (fs.statSync(name).size > 256 * 1024) throw Error('Oversized source');
    return fs.readFileSync(name, 'utf8');
  });
  const result = stage(school, input, checked, fs.readFileSync(file, 'utf8'));
  fs.writeFileSync(file, result);
  console.log('Review the public menu rows in js/kaist-menu.js before syncing.');
}
module.exports = stage;
