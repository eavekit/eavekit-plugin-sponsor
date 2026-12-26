// 赞助名单的前端：只有逻辑，页面由站点写。界面上的几块由站点传进来
import { definePlugin } from 'eavekit-web'

export const sponsorPlugin = ({ blocks = [] } = {}) => definePlugin({ name: 'sponsor', protocol: '0.1', blocks })

// host.api 见协议第 10 节
export const createSponsor = ({ api }) => ({
  // { missing, auto, blank, told, card, by, from, last, error, list_error, waiting: [{ id, day, amount, note, nick, name, doubts }], added: [{ id, name, day, amount, on }],
  //   cards: [{ id, name, day, amount, test, state, why, said, link, words }] }，state 是 wait 等你看名字、ready 排着、unsure 不知道收到没有、failed 没发成、sent 发了；test 是测试发的；said 是没发成时爱发电的说明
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
  tryCard: () => api.post('/admin/sponsor/card/try'),
  sendCard: (id, name) => api.post(`/admin/sponsor/card/${id}/send`, { name }),
  doneCard: id => api.post(`/admin/sponsor/card/${id}/done`),
  dropCard: id => api.post(`/admin/sponsor/card/${id}/drop`)
})
