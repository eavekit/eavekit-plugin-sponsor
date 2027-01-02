// 赞助名单的前端：只有逻辑，页面由站点写。界面上的几块由站点传进来
import { definePlugin } from 'eavekit-web'
import { words } from './text.js'

export const sponsorPlugin = ({ blocks = [] } = {}) => definePlugin({ name: 'sponsor', protocol: '0.1', blocks })

const base64 = buffer => { const all = new Uint8Array(buffer); let out = ''; for (let i = 0; i < all.length; i += 32768) out += String.fromCharCode(...all.subarray(i, i + 32768)); return btoa(out) }

/** 方案 ID。整条赞助链接也认，认不出是空的。和 links.py 的 plan_of 一样 */
export const planOf = text => /^(?:.*[?&]plan_id=)?([0-9a-f]{32})(?:[&#].*)?$/.exec(text.trim())?.[1] ?? ''

// 存之前重新取一次，免得盖掉别处刚改的。认不出的项原样留着，由站长移除
const savePlans = async ({ api, saveSetting }, change) => {
  const now = await api.get('/admin/sponsor')
  await saveSetting('sponsor_card_plan', change([...now.plans.map(x => x.id), ...now.plan_wrong]).join(','))
}

// host.api 和 host.saveSetting 见协议第 10 节。没有 saveSetting 的，不能用 addPlan 和 dropPlan
export const createSponsor = host => {
  const { api, saveSetting } = host, t = words(host)
  return {
  // { missing, auto, blank, told, card, by, from, last, error, list_error, waiting: [{ id, day, amount, note, nick, name, doubts }], added: [{ id, name, day, amount, on }],
  //   cards: [{ id, name, day, amount, test, page, state, why, said, link, words }],
  //   plans: [{ id, name, left }], plan_wrong, fill, halt: { why, before }, reply_error, find, gifts: [{ id, title, least, month, files, size }] }，state 是 wait 等你看名字、ready 排着、unsure 不知道收到没有、failed 没发成、hand 要自己发、sent 发了；plans 是设了谢礼页的方案，left 是还剩几条链接；plan_wrong 是设置里认不出的方案；halt 是上次追加没成的原因和追加前的内容；find 是用订单号打开的网址；page 是有谢礼页；test 是测试发的；said 是没发成时爱发电的说明
  load: () => api.get('/admin/sponsor'),
  fetch: async () => (await api.post('/admin/sponsor/fetch')).fresh,
  add: (id, name, amount = true) => api.post(`/admin/sponsor/${id}/add`, { name, amount }), // amount 是 false 时不写金额
  skip: id => api.post(`/admin/sponsor/${id}/skip`),
  down: id => api.post(`/admin/sponsor/${id}/down`),
  again: id => api.post(`/admin/sponsor/${id}/again`),
  // { items: [{ name, ok, why }], link }，ok 是 null 就是没有查，link 是一张测试用的卡
  check: () => api.post('/admin/sponsor/check'),
  /** 给出能放进 img 的地址。不存，也不发 */
  previewCard: async (name, by) => `data:image/png;base64,${(await api.post('/admin/sponsor/card/preview', { name, by })).png}`,
  // 每个方案一条：{ id, name, left, others, used, twice }，others 是别的随机回复有几条，used 是已经给了人、还留在方案里的
  links: () => api.post('/admin/sponsor/links/check'),
  makeLinks: async plan => (await api.post('/admin/sponsor/links', { plan })).links,
  fillLinks: plan => api.post('/admin/sponsor/links/fill', { plan }), // { done, left }，没成的原因在 load() 的 halt 里
  /** 添加一个方案，存进设置 */
  addPlan: async text => {
    const id = planOf(text)
    if (!id) throw new Error(t('plan.form'))
    await savePlans({ api, saveSetting }, all => {
      if (all.includes(id)) throw new Error(t('plan.twice'))
      return [...all, id]
    })
  },
  dropPlan: id => savePlans({ api, saveSetting }, all => all.filter(x => x !== id)),
  /** 往谢礼页放一张图。title、least（每月满多少元）、month（2027-01，空的是一直有）都一样的是一组 */
  addGift: async (file, { title, least, month = '', ratio = 100 }) => api.post('/admin/sponsor/gifts', { title, least, month, ratio, name: file.name, data: base64(await file.arrayBuffer()) }),
  dropGift: id => api.post(`/admin/sponsor/gifts/${id}/delete`),
  tryCard: () => api.post('/admin/sponsor/card/try'),
  sendCard: (id, name) => api.post(`/admin/sponsor/card/${id}/send`, { name }),
  doneCard: id => api.post(`/admin/sponsor/card/${id}/done`),
  dropCard: id => api.post(`/admin/sponsor/card/${id}/drop`)
  }
}
