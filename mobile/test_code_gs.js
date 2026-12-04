// Self-test for apps-script/Code.gs with fake Google services (no network, no account):
//   node mobile/test_code_gs.js
const assert = require('assert')
const fs = require('fs')
const path = require('path')
const vm = require('vm')

const props = {}
const inserted = []
const patched = []
const sandbox = {
  console: { error: () => {}, log: console.log },
  Utilities: {
    getUuid: () => 'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee',
    formatDate: () => '2026-12-04',
  },
  Session: { getScriptTimeZone: () => 'Etc/UTC' },
  Logger: { log: () => {} },
  PropertiesService: { getScriptProperties: () => ({ getProperty: key => props[key], setProperty: (key, value) => { props[key] = value } }) },
  ContentService: { MimeType: { JSON: 'json' }, createTextOutput: text => ({ setMimeType: () => JSON.parse(text) }) },
  Tasks: {
    Tasklists: { list: () => ({ items: [{ id: 'L1' }] }) },
    Tasks: {
      list: () => ({ items: [
        { id: 'a', title: ' send report ', due: '2026-12-05T00:00:00.000Z', status: 'needsAction' },
        { id: 'b', title: 'old done task', status: 'completed', completed: '2020-01-01T00:00:00.000Z' },
        { id: 'c', title: '', status: 'needsAction' },
      ] }),
      insert: (body, list) => { inserted.push([body, list]) },
      patch: (body, list, id) => { patched.push([body, list, id]) },
    },
  },
}
vm.createContext(sandbox)
vm.runInContext(fs.readFileSync(path.join(__dirname, 'apps-script', 'Code.gs'), 'utf8') + '\nthis.ACTIONS = ACTIONS', sandbox)
const g = sandbox
const eq = (actual, expected) => assert.deepStrictEqual(JSON.parse(JSON.stringify(actual)), expected)
const post = body => g.doPost({ postData: { contents: JSON.stringify(body) } })

// @date shorthand: a month-day that has passed means next year
eq(g.parseTyped('buy milk @12-20', '2026-12-04'), { title: 'buy milk', due: '2026-12-20' })
eq(g.parseTyped('交表 @1-3', '2026-12-04'), { title: '交表', due: '2027-01-03' })
eq(g.parseTyped('renew visa @2027-2-1', '2026-12-04'), { title: 'renew visa', due: '2027-02-01' })
eq(g.parseTyped('just text', '2026-12-04'), { title: 'just text' })
eq(g.parseTyped('@12-20', '2026-12-04'), { title: '@12-20' })
assert.strictEqual(g.parseTyped('   ', '2026-12-04'), null)

// Similar titles on the same day: the event is hidden behind the task
assert.ok(g.isSimilar('聚餐 订位', '聚餐订位 4人'))
assert.ok(g.isSimilar('Dentist', 'dentist appointment'))
assert.ok(!g.isSimilar('交报告', '看牙'))
const events = [{ due: '2026-12-05', title: '交报告' }, { due: '2026-12-05', title: '看牙' }]
eq(g.hideDuplicates(events, [{ due: '2026-12-05', title: '交报告' }]).map(e => e.title), ['看牙'])

// Calendar items: a multi-day event that already started moves to today without a time
const started = g.toItem({ id: 'x', title: 't', day: '2026-12-01', time: '09:00', location: '', description: '' }, '2026-12-04')
assert.strictEqual(started.due, '2026-12-04')
assert.strictEqual(started.time, '')
const later = g.toItem({ id: 'y', title: 't', day: '2026-12-06', time: '18:30', location: 'Hall', description: 'x'.repeat(500) }, '2026-12-04')
assert.strictEqual(later.time, '18:30')
assert.ok(later.notes.startsWith('Hall\n') && later.notes.endsWith('…'))

// Token: before setup, wrong token, wrong type, right token
assert.strictEqual(post({ token: 'x', action: 'list_tasks' }).error, 'TOKEN')
g.setup()
assert.strictEqual(props.TOKEN.length, 64)
assert.strictEqual(post({ token: 'wrong', action: 'list_tasks' }).error, 'TOKEN')
assert.strictEqual(post({ token: 123, action: 'list_tasks' }).error, 'TOKEN')
assert.strictEqual(g.doPost({ postData: { contents: 'not json' } }).error, 'BAD_REQUEST')
assert.strictEqual(g.doGet().error, 'USE_APP')
const listed = post({ token: props.TOKEN, action: 'list_tasks' })
assert.ok(listed.ok)
eq(listed.tasks.map(t => [t.id, t.title, t.due]), [['L1::a', 'send report', '2026-12-05']])
assert.strictEqual(post({ token: props.TOKEN, action: 'nope' }).error, 'UNKNOWN_ACTION')

// Adding and completing
const vague = post({ token: props.TOKEN, action: 'add', args: { text: 'tickets by next Fri' } })
eq([vague.added, vague.hint], ['tickets by next Fri', 'DATE_IN_TEXT'])
const dated = post({ token: props.TOKEN, action: 'add', args: { text: 'buy milk @12-20' } })
eq([dated.added, dated.hint], ['buy milk · 12-20', ''])
eq(inserted[1], [{ title: 'buy milk', due: '2026-12-20T00:00:00.000Z' }, '@default'])
assert.strictEqual(post({ token: props.TOKEN, action: 'add', args: { text: 'push everything due today to tomorrow' } }).error, 'RESCHEDULE')
assert.strictEqual(post({ token: props.TOKEN, action: 'add', args: { text: '今天的全部推到明天' } }).error, 'RESCHEDULE')
assert.strictEqual(inserted.length, 2)
assert.ok(post({ token: props.TOKEN, action: 'set_status', args: { id: 'L1::a', status: 'completed' } }).ok)
eq(patched[0], [{ status: 'completed' }, 'L1', 'a'])
assert.strictEqual(post({ token: props.TOKEN, action: 'set_status', args: { id: 'bad', status: 'completed' } }).error, 'BAD_ID')
assert.strictEqual(post({ token: props.TOKEN, action: 'set_status', args: { id: 'L1::a', status: 'deleted' } }).error, 'BAD_STATUS')

console.log('Code.gs self-test passed')
