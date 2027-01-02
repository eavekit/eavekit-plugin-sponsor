import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { readdirSync } from 'node:fs'
import { register } from 'node:module'
import { test } from 'node:test'

// 检查时不装 eavekit-web，给最小的替身。认不认得由框架那边拿真的再查一遍
const stub = 'data:text/javascript,' + encodeURIComponent('export const definePlugin = x => x')
// 取文字的那份用 vendor 里真的
const vendor = new URL('../vendor/', import.meta.url), file = readdirSync(vendor).filter(x => x.startsWith('eavekit-web-')).sort().at(-1)
const i18n = 'data:text/javascript,' + encodeURIComponent(execFileSync('tar', ['-xzOf', file, 'package/i18n.js'], { cwd: vendor, encoding: 'utf8' }))
const fake = JSON.stringify({ 'eavekit-web': stub, 'eavekit-web/i18n.js': i18n })
register('data:text/javascript,' + encodeURIComponent(`const fake = ${fake}; export const resolve = (name, at, next) => fake[name] ? { url: fake[name], shortCircuit: true } : next(name, at)`))
const { createSponsor, planOf, sponsorPlugin } = await import('./index.js')

test('报名字和版本', () => {
  assert.deepEqual(sponsorPlugin(), { name: 'sponsor', protocol: '0.1', blocks: [] })
})
test('几个动作', async () => {
  const sent = [], sponsor = createSponsor({ api: { get: async path => path, post: async (...what) => { sent.push(what); return { fresh: 2, png: 'AA', links: ['一'] } } } })
  assert.equal(await sponsor.load(), '/admin/sponsor')
  assert.equal(await sponsor.fetch(), 2)
  await sponsor.add(3, '小明')
  await sponsor.skip(3)
  await sponsor.down(3)
  await sponsor.again(3)
  await sponsor.check()
  assert.equal(await sponsor.previewCard('小明', '屋檐'), 'data:image/png;base64,AA')
  await sponsor.links()
  assert.deepEqual(await sponsor.makeLinks('方案'), ['一'])
  await sponsor.fillLinks('方案')
  await sponsor.addGift(new File(['hi'], '图.png'), { title: '表情', least: 30 })
  await sponsor.dropGift(5)
  await sponsor.tryCard()
  await sponsor.sendCard(4, '小明')
  await sponsor.doneCard(4)
  await sponsor.dropCard(4)
  assert.deepEqual(sent, [['/admin/sponsor/fetch'], ['/admin/sponsor/3/add', { name: '小明', amount: true }], ['/admin/sponsor/3/skip'], ['/admin/sponsor/3/down'], ['/admin/sponsor/3/again'],
    ['/admin/sponsor/check'], ['/admin/sponsor/card/preview', { name: '小明', by: '屋檐' }], ['/admin/sponsor/links/check'], ['/admin/sponsor/links', { plan: '方案' }], ['/admin/sponsor/links/fill', { plan: '方案' }],
    ['/admin/sponsor/gifts', { title: '表情', least: 30, month: '', ratio: 100, name: '图.png', data: 'aGk=' }], ['/admin/sponsor/gifts/5/delete'], ['/admin/sponsor/card/try'], ['/admin/sponsor/card/4/send', { name: '小明' }], ['/admin/sponsor/card/4/done'], ['/admin/sponsor/card/4/drop']])
})
test('谢礼页方案逐条添加和移除', async () => {
  const A = 'a1'.repeat(16), B = 'b2'.repeat(16), saved = []
  const now = { plans: [{ id: A }], plan_wrong: ['写错的'] }
  const sponsor = createSponsor({ api: { get: async () => now }, saveSetting: async (...what) => { saved.push(what) } })
  await sponsor.addPlan(` ${B} `)
  await sponsor.dropPlan('写错的')
  await sponsor.dropPlan(A)
  assert.deepEqual(saved, [['sponsor_card_plan', `${A},写错的,${B}`], ['sponsor_card_plan', A], ['sponsor_card_plan', '写错的']])
  await assert.rejects(sponsor.addPlan(A), /此方案已添加/)
  await assert.rejects(sponsor.addPlan('修一段屋檐'), /格式错误/)
  assert.equal(saved.length, 3)
  assert.equal(planOf(`https://afdian.com/order/create?plan_id=${A}&product_type=0`), A)
  assert.equal(planOf('https://afdian.com/a/x'), '')
})
