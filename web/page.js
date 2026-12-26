// 现成的赞助名单页，在后台安装时由插件管理加载。站点也可以不用它，照 index.js 自己写
import { h } from 'vue'
import { createSponsor, sponsorPlugin } from './index.js'
import { ago, inZone, page } from './parts.js'

export const createPage = host => {
  inZone(host)
  const sponsor = createSponsor(host)
  const load = async ({ s }) => {
    Object.assign(s, await sponsor.load())
    for (const x of s.waiting) s.names[x.id] ??= x.name // 正在改的名字，重新取时不盖掉
    for (const x of s.cards) s.names[`card ${x.id}`] ??= x.name
  }
  const then = (k, what, text) => async () => {
    try { await what() } catch (e) { await load(k).catch(() => {}); throw e } // 没成的也要列出来
    await load(k); k.say(text)
  }
  const one = (k, x) => h('li', { key: x.id }, [
    h('div', { class: 'what' }, [
      h('b', `${x.amount} 元`), h('small', x.day || '日期未知'), x.note && h('p', { class: 'note' }, x.note),
      x.nick && x.nick !== x.name && h('small', `爱发电昵称：${x.nick}`),
      !x.name && h('small', x.note ? '留言未说明是否加入名单，请确认对方同意后再填写名称' : '昵称未知'),
      ...x.doubts.map(t => h('small', { class: 'bad' }, t))
    ]),
    h('div', { class: 'acts' }, [
      h('input', { 'aria-label': '显示名称', placeholder: '显示名称', maxlength: 20, value: k.s.names[x.id], onInput: e => { k.s.names[x.id] = e.target.value } }),
      k.main('加入名单', then(k, () => sponsor.add(x.id, k.s.names[x.id]), '已加入名单，网站将在几分钟内更新'), { disabled: !k.s.names[x.id]?.trim() }),
      k.act('加入但不显示金额', then(k, () => sponsor.add(x.id, k.s.names[x.id], false), '已加入名单，网站将在几分钟内更新'), { disabled: !k.s.names[x.id]?.trim() }),
      k.sure(x.id, '忽略', '忽略后留言将一并删除', '忽略', then(k, () => sponsor.skip(x.id), '已忽略'))
    ])
  ])
  const HOW = { wait: '待确认', ready: '等待发送', unsure: '发送结果未知', failed: '发送失败', sent: '已发送' }
  const copy = (k, x) => async () => { await navigator.clipboard.writeText(x.words); k.say('已复制，请到爱发电发送给对方，然后点击“标为已发送”') }
  const drop = (k, x) => k.sure(`drop ${x.id}`, '撤销', '撤销后链接失效，且不再发送', '撤销', then(k, () => sponsor.dropCard(x.id), '感谢卡已撤销'))
  const open = x => x.link && h('a', { href: x.link, target: '_blank', rel: 'noopener' }, '查看感谢卡')
  const how = x => [h('small', { class: ['ready', 'sent'].includes(x.state) ? '' : 'bad' }, [HOW[x.state], x.why].filter(Boolean).join('：')), x.said && h('small', `爱发电的说明：${x.said}`)]
  const TODO = { failed: '请点击“复制私信”，到爱发电发送给对方，然后点击“标为已发送”', unsure: '请先到爱发电查看对方是否已收到，再决定是否重新发送' }
  const test = (k, x) => k.row(`card ${x.id}`, '测试感谢卡', [x.day, how(x), x.state === 'failed' && '这是发给你自己的测试，不影响赞助者的感谢卡', open(x)],
    [k.sure(`drop ${x.id}`, '删除', '删除后链接失效', '删除', then(k, () => sponsor.dropCard(x.id), '测试记录已删除'))])
  const card = (k, x) => {
    const id = `card ${x.id}`, send = then(k, () => sponsor.sendCard(x.id, k.s.names[id]), '已发送'), off = { disabled: !k.s.names[id]?.trim() }
    return h('li', { key: id }, [
      h('div', { class: 'what' }, [
        h('b', x.name || '昵称未知'), h('small', `${x.amount} 元，${x.day}`),
        how(x), TODO[x.state] && h('small', TODO[x.state]), open(x)
      ]),
      h('div', { class: 'acts' }, [
        x.state === 'failed' && x.words && k.main('复制私信', copy(k, x)),
        h('input', { 'aria-label': '感谢卡上的名称', placeholder: '感谢卡上的名称', maxlength: 20, value: k.s.names[id], onInput: e => { k.s.names[id] = e.target.value } }),
        x.state === 'unsure' ? k.sure(`send ${x.id}`, '重新发送', '对方可能收到两次', '重新发送', send, off) : x.state === 'failed' ? k.act('重新发送', send, off) : k.main('发送', send, off),
        !['wait', 'failed'].includes(x.state) && x.words && k.act('复制私信', copy(k, x)),
        x.state !== 'wait' && k.act('标为已发送', then(k, () => sponsor.doneCard(x.id), '已标为已发送')),
        drop(k, x)
      ])
    ])
  }
  let turn = 0, timer
  const draw = async k => {
    const mine = ++turn, p = k.s.preview
    let src = '', why = ''
    try { src = await sponsor.previewCard(p.name, p.by) } catch (e) { why = e.message }
    if (mine === turn) Object.assign(p, src ? { src, why } : { why }) // 后打的字说了算
  }
  const type = (k, key) => e => { k.s.preview[key] = e.target.value; clearTimeout(timer); timer = setTimeout(() => draw(k), 300) }
  const show = k => () => { const p = k.s.preview; p.open = !p.open; if (p.open) { p.by = k.s.by; draw(k) } }
  const preview = k => {
    const p = k.s.preview
    return p.open && h('div', { class: 'preview' }, [
      k.field('名称', { value: p.name, maxlength: 20, onInput: type(k, 'name') }),
      k.field('落款', { value: p.by, maxlength: 40, onInput: type(k, 'by') }),
      p.why && h('p', { class: 'bad', role: 'status' }, p.why),
      p.src && h('img', { src: p.src, alt: '感谢卡预览', width: 1920, height: 1200 }),
      h('small', `与实际发送的感谢卡一致，不会保存或发送。落款请在设置中更改。每月满 ${k.s.from} 元发送，卡片上不显示金额`)
    ])
  }
  const tested = k => k.s.tests && [
    h('ul', { 'aria-label': '测试结果' }, k.s.tests.items.map(x => h('li', { key: x.name }, [
      h('div', { class: 'what' }, [h('b', x.name), x.why && h('small', x.why)]), h('span', { class: x.ok ? 'good' : x.ok === false ? 'bad' : 'none' }, x.ok ? '通过' : x.ok === false ? '未通过' : '未检查')]))),
    k.s.tests.link && h('p', [h('a', { href: k.s.tests.link, target: '_blank', rel: 'noopener' }, '打开测试卡片'), '，也可以用手机流量打开，确认其他人能看到。约 10 分钟后失效'])
  ]
  const cards = k => {
    const real = k.s.cards.filter(x => !x.test), tests = k.s.cards.filter(x => x.test), left = real.filter(x => x.state !== 'sent'), sent = real.filter(x => x.state === 'sent')
    return [
      h('h3', '感谢卡'),
      h('p', k.s.card ? `${k.s.card} 起，达到金额的赞助会自动生成感谢卡并私信发送链接` : '未启用。请在设置中填写“感谢卡起始日期”'),
      k.s.card && !k.s.by && h('p', { class: 'bad' }, '感谢卡落款为空，卡片上只显示日期。请在设置中填写“感谢卡落款”'),
      h('div', { class: 'acts' }, [k.button(k.s.preview.open ? '收起预览' : '预览感谢卡', show(k), { 'aria-expanded': k.s.preview.open }), !k.s.missing && k.sure('try', '发送测试感谢卡', '将通过你的爱发电账号给自己发送一条私信', '发送', then(k, sponsor.tryCard, '测试感谢卡已发送，请查看爱发电私信'))]),
      preview(k),
      left.length > 0 && h('ul', left.map(x => card(k, x))),
      sent.length > 0 && h('ul', sent.map(x => k.row(`card ${x.id}`, x.name, [`${x.amount} 元，${x.day}`, HOW.sent, open(x)], [drop(k, x)]))),
      tests.length > 0 && [h('h3', '测试记录'), h('ul', tests.map(x => test(k, x)))]
    ]
  }
  return page('sponsor', '赞助名单', {
    state: { missing: '', auto: false, blank: '', told: '', card: '', by: '', from: 66, preview: { open: false, name: '小明', by: '', src: '', why: '' }, tests: null, last: 0, error: '', list_error: '', waiting: [], added: [], cards: [], names: {} }, load, fresh: true, leave: () => clearTimeout(timer),
    view: k => [
      k.s.missing ? h('p', { class: 'none' }, `${k.s.missing}。在设置中填写后，每 10 分钟自动查询爱发电`)
        : h('p', [k.s.last ? `上次查询：${ago(k.s.last)}` : '尚未查询', k.s.auto ? '，无异常的赞助自动加入名单' : '', k.s.blank && `。未填写名称时：${k.s.blank}`]),
      [k.s.error, k.s.list_error].filter(Boolean).map(t => h('p', { class: 'bad' }, t)),
      h('div', { class: 'acts' }, [!k.s.missing && k.act('立即查询', async () => { const n = await sponsor.fetch(); await load(k); k.say(n ? `新增 ${n} 笔赞助` : '没有新赞助') }),
        k.act('测试连接', async () => { k.s.tests = null; k.s.tests = await sponsor.check() })]),
      tested(k),
      h('h3', '待处理'),
      k.s.waiting.length ? h('ul', k.s.waiting.map(x => one(k, x))) : k.none('没有待处理的赞助'),
      k.s.added.length > 0 && [h('h3', '最近加入'), h('ul', k.s.added.map(x => k.row(x.id, x.name, [x.amount ? `${x.amount} 元，${x.day}` : `${x.day}，未显示金额`, !x.on && '已不在名单中'],
        x.on ? [k.sure(`down ${x.id}`, '移除', '将从网站名单中移除此名称', '移除', then(k, () => sponsor.down(x.id), '已移除，网站将在几分钟内更新'))] : [k.act('重新加入', then(k, () => sponsor.again(x.id), '已加入名单，网站将在几分钟内更新'))])))],
      h('h3', '爱发电说明文字'),
      h('p', '根据当前设置生成。更改“未填写名称时的处理方式”后，请同步更新爱发电上的说明'),
      h('blockquote', k.s.told),
      h('div', { class: 'acts' }, k.act('复制说明', async () => { await navigator.clipboard.writeText(k.s.told); k.say('已复制，请粘贴到爱发电') })),
      cards(k)
    ]
  })
}

/** 有新赞助等着看，放在首页、侧边栏这些地方。没有就不出现 */
export const createNew = host => {
  const sponsor = createSponsor(host)
  return page('sponsor', '新赞助', {
    small: true, state: { waiting: [], stuck: 0 }, fresh: true, every: 300e3, again: () => host.changed?.('/admin/sponsor'),
    load: async ({ s }) => {
      const got = await sponsor.load()
      Object.assign(s, { waiting: got.waiting, stuck: got.cards.filter(x => !x.test && !['sent', 'ready'].includes(x.state)).length })
    },
    view: k => k.s.waiting.length + k.s.stuck > 0 && [
      k.s.waiting.length > 0 && h('p', `有 ${k.s.waiting.length} 笔新赞助待处理`),
      k.s.stuck > 0 && h('p', `有 ${k.s.stuck} 张感谢卡发送失败`),
      host.go && h('div', { class: 'acts' }, k.button('查看', () => { k.shut(); host.go('/sponsor') }))
    ]
  })
}

export default host => sponsorPlugin({
  blocks: [
    { id: 'all', path: '/sponsor', title: '赞助名单', component: createPage(host), fits: ['page', 'settings'], perm: 'sponsor:manage' },
    { id: 'new', title: '新赞助', component: createNew(host), fits: ['home', 'side', 'notice', 'dialog'], at: ['home'], perm: 'sponsor:manage', order: 40 }
  ]
})
