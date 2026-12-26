// 赞助名单的前端：只有逻辑，页面由站点写。界面上的几块由站点传进来
import { definePlugin } from 'eavekit-web'

export const sponsorPlugin = ({ blocks = [] } = {}) => definePlugin({ name: 'sponsor', protocol: '0.1', blocks })

const base64 = buffer => { const all = new Uint8Array(buffer); let out = ''; for (let i = 0; i < all.length; i += 32768) out += String.fromCharCode(...all.subarray(i, i + 32768)); return btoa(out) }

// host.api 见协议第 10 节
export const createSponsor = ({ api }) => ({
  // { missing, auto, blank, told, card, by, from, last, error, list_error, waiting: [{ id, day, amount, note, nick, name, doubts }], added: [{ id, name, day, amount, on }],
  //   cards: [{ id, name, day, amount, test, page, state, why, said, link, words }],
  //   plans: [{ id, name, left }], fill, halt: { why, before }, reply_error, find, gifts: [{ id, title, least, month, files, size }] }，state 是 wait 等你看名字、ready 排着、unsure 不知道收到没有、failed 没发成、hand 要自己发、sent 发了；plans 是设了谢礼页的方案，left 是还剩几条链接；halt 是上次追加没成的原因和追加前的内容；find 是用订单号打开的网址；page 是有谢礼页；test 是测试发的；said 是没发成时爱发电的说明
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
  /** 往谢礼页放一张图。title、least（每月满多少元）、month（2027-01，空的是一直有）都一样的是一组 */
  addGift: async (file, { title, least, month = '', ratio = 100 }) => api.post('/admin/sponsor/gifts', { title, least, month, ratio, name: file.name, data: base64(await file.arrayBuffer()) }),
  dropGift: id => api.post(`/admin/sponsor/gifts/${id}/delete`),
  tryCard: () => api.post('/admin/sponsor/card/try'),
  sendCard: (id, name) => api.post(`/admin/sponsor/card/${id}/send`, { name }),
  doneCard: id => api.post(`/admin/sponsor/card/${id}/done`),
  dropCard: id => api.post(`/admin/sponsor/card/${id}/drop`)
})
