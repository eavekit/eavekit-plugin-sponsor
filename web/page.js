// 现成的赞助名单页，在后台安装时由插件管理加载。站点也可以不用它，照 index.js 自己写
import { h } from 'vue'
import { createSponsor, sponsorPlugin } from './index.js'
import { ago, hint, inZone, page, size } from './parts.js'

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
  const HOW = { wait: '待确认', ready: '等待发送', unsure: '发送结果未知', failed: '发送失败', hand: '需要手动发送', sent: '已发送' }
  const copy = (k, x) => async () => { await navigator.clipboard.writeText(x.words); k.say('已复制，请到爱发电发送给对方，然后点击“标为已发送”') }
  const drop = (k, x) => k.sure(`drop ${x.id}`, '撤销', '撤销后链接失效，且不再发送', '撤销', then(k, () => sponsor.dropCard(x.id), '已撤销感谢卡'))
  const open = x => x.link && h('a', { href: x.link, target: '_blank', rel: 'noopener' }, x.page ? '查看谢礼页' : '查看感谢卡')
  const how = x => [h('small', { class: ['ready', 'sent'].includes(x.state) ? '' : 'bad' }, [HOW[x.state], x.why].filter(Boolean).join('：')), x.said && h('small', `爱发电的说明：${x.said}`)]
  const COPY = '请点击“复制私信”，到爱发电发送给对方，然后点击“标为已发送”'
  const TODO = { failed: COPY, hand: COPY, unsure: '请先到爱发电查看对方是否已收到，再决定是否重新发送' }
  const test = (k, x) => k.row(`card ${x.id}`, '测试感谢卡', [x.day, how(x), x.state === 'failed' && '这是发给你自己的测试，不影响赞助者的感谢卡', open(x)],
    [k.sure(`drop ${x.id}`, '删除', '删除后链接失效', '删除', then(k, () => sponsor.dropCard(x.id), '已删除测试记录'))])
  const card = (k, x) => {
    const id = `card ${x.id}`, send = then(k, () => sponsor.sendCard(x.id, k.s.names[id]), k.s.plans.length ? '已保存' : '已发送'), off = { disabled: !k.s.names[id]?.trim() }
    return h('li', { key: id }, [
      h('div', { class: 'what' }, [
        h('b', x.name || '昵称未知'), h('small', `${x.amount} 元，${x.day}`),
        how(x), TODO[x.state] && h('small', TODO[x.state]), open(x)
      ]),
      h('div', { class: 'acts' }, [
        ['failed', 'hand'].includes(x.state) && x.words && k.main('复制私信', copy(k, x)),
        h('input', { 'aria-label': '感谢卡上的名称', placeholder: '感谢卡上的名称', maxlength: 20, value: k.s.names[id], onInput: e => { k.s.names[id] = e.target.value } }),
        k.s.plans.length ? k[x.state === 'wait' ? 'main' : 'act'](x.page ? '显示此名称' : '保存名称', send, off) : x.state === 'unsure' ? k.sure(`send ${x.id}`, '重新发送', '对方可能收到两次', '重新发送', send, off) : x.state === 'failed' ? k.act('重新发送', send, off) : k.main('发送', send, off),
        !['wait', 'failed', 'hand'].includes(x.state) && x.words && k.act('复制私信', copy(k, x)),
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
      h('small', `与实际发送的感谢卡一致，不会保存或发送。落款请在设置中更改，卡片上不显示金额`)
    ])
  }
  const tested = k => k.s.tests && [
    h('ul', { 'aria-label': '测试结果' }, k.s.tests.items.map(x => h('li', { key: x.name }, [
      h('div', { class: 'what' }, [h('b', x.name), x.why && h('small', x.why)]), h('span', { class: x.ok ? 'good' : x.ok === false ? 'bad' : 'none' }, x.ok ? '通过' : x.ok === false ? '未通过' : '未检查')]))),
    k.s.tests.link && h('p', [h('a', { href: k.s.tests.link, target: '_blank', rel: 'noopener' }, '打开测试卡片'), '，也可以用手机流量打开，确认其他人能看到。约 10 分钟后失效'])
  ]
  const copied = async (k, text, said) => { try { await navigator.clipboard.writeText(text); k.say(said) } catch { k.say('请手动复制下方的内容') } }
  const title = (x, i) => x.name || `方案 ${i + 1}`
  const check = async k => { const got = await sponsor.links(); await load(k); k.s.found = Object.fromEntries(got.map(x => [x.id, x])) }
  // 设置里一项都不剩时，后端改回发私信，认不出的项也算一项
  const dropPlan = (k, id, why) => host.saveSetting && k.sure(`plan ${id}`, '移除', `${why}${k.s.card && k.s.plans.length + k.s.plan_wrong.length === 1 ? '。没有其他方案，将恢复通过私信发送感谢卡' : ''}`, '移除', then(k, () => sponsor.dropPlan(id), '已移除方案'))
  const plan = (k, x, i) => {
    const found = k.s.found[x.id], bad = t => h('small', { class: 'bad' }, t)
    return k.row(x.id, title(x, i), [
      `方案 ID：${x.id}`, `剩余 ${x.left} 条链接`, x.left < 5 && bad('链接不足，请补充'), found?.others > 0 && `方案中另有 ${found.others} 条其他随机回复，赞助者可能收到那些内容`,
      found?.used > 0 && bad(`${found.used} 条已使用的链接仍在方案中，可能重复发给其他人，建议到爱发电删除`), found?.twice > 0 && bad(`有 ${found.twice} 条重复的随机回复，请到爱发电删除`)
    ], [
      k.sure(`fill ${x.id}`, '补充 20 条', '将在爱发电方案的随机回复末尾追加 20 条，原有内容不变', '补充', async () => {
        const got = await sponsor.fillLinks(x.id)
        await load(k)
        if (!got.done) throw new Error('补充失败，请查看下方说明')
        k.say(`已补充，“${title(x, i)}”剩余 ${got.left} 条`)
      }),
      k.act('复制 20 条', async () => {
        k.s.made = (await sponsor.makeLinks(x.id)).join('\n')
        await load(k)
        await copied(k, k.s.made, '已复制，请粘贴到此方案的随机回复末尾，每行一条，然后点击“检查自动回复”')
      }),
      dropPlan(k, x.id, `移除后，此方案的新赞助不再提供谢礼页，已有的页面仍可打开。请同时到爱发电删除随机回复中的链接`)
    ])
  }
  const plans = k => (host.saveSetting || k.s.plans.length + k.s.plan_wrong.length > 0) && [
    h('h3', '谢礼页方案'),
    h('p', !k.s.plans.length ? '添加方案后，赞助者付款时由爱发电自动回复谢礼页链接，不再发送感谢卡私信' : `付款后，爱发电自动回复一条谢礼页链接。自动补充：${k.s.fill ? '已启用' : '未启用，可在设置中启用'}`),
    k.s.halt.why && [h('p', { class: 'bad', role: 'alert' }, k.s.halt.why), k.s.halt.before && k.field('追加前的随机回复', { value: k.s.halt.before, readonly: true, rows: 5 }, 'textarea')],
    k.s.reply_error && h('p', { class: 'bad' }, `查询自动回复失败：${k.s.reply_error}`),
    h('ul', [...k.s.plans.map((x, i) => plan(k, x, i)), ...k.s.plan_wrong.map(x => k.row(`wrong ${x}`, x, h('small', { class: 'bad' }, '格式错误，应为 32 位方案 ID'), [dropPlan(k, x, '将从设置中移除此项')]))]),
    k.s.made && k.field('新链接，只粘贴一次', { value: k.s.made, readonly: true, rows: 5 }, 'textarea'),
    host.saveSetting ? [k.field('方案 ID', { value: k.s.plan, autocomplete: 'off', spellcheck: false, onInput: e => { k.s.plan = e.target.value } }), hint('方案赞助链接中 plan_id= 后的 32 位字符')]
      : k.none('如需添加或移除方案，请更改设置“谢礼页方案”'),
    h('div', { class: 'acts' }, [
      host.saveSetting && k.act('添加方案', async () => {
        await sponsor.addPlan(k.s.plan)
        k.s.plan = ''
        await load(k); k.say('已添加方案，请点击“补充 20 条”添加链接')
      }, { disabled: !k.s.plan.trim() }),
      k.s.plans.length > 0 && k.act('检查自动回复', async () => { k.s.made = ''; await check(k); k.say('检查完成') }),
      k.s.find && k.act('复制订单号入口', () => copied(k, k.s.find, '已复制。未收到链接的赞助者可通过此地址，用订单号打开自己的谢礼页'))
    ])
  ]
  const ratio = file => new Promise((yes, no) => {
    const img = new Image(), at = URL.createObjectURL(file), end = go => () => { URL.revokeObjectURL(at); go() }
    img.onload = end(() => yes(Math.min(1e4, Math.max(1, Math.round(img.naturalWidth / img.naturalHeight * 100)))))
    img.onerror = end(() => no(new Error(`无法打开 ${file.name}，请使用 PNG、JPG、GIF 或 WebP 图片`)))
    img.src = at
  })
  let picked = []
  const put = k => async () => {
    const { title, least, month } = k.s.gift, all = picked
    for (const [i, f] of all.entries()) {
      k.s.sent = `正在上传第 ${i + 1} 张，共 ${all.length} 张`
      try { await sponsor.addGift(f, { title, least: Number(least), month, ratio: await ratio(f) }) } catch (e) { k.s.sent = ''; await load(k); throw new Error(`${f.name}：${e.message}`) }
    }
    picked = []
    Object.assign(k.s, { sent: '', picked: 0, turn: k.s.turn + 1, gift: { title: '', least, month: '' } })
    await load(k); k.say(`已上传 ${all.length} 张`)
  }
  const gifts = k => {
    const g = k.s.gift, set = key => e => { g[key] = e.target.value }
    return k.s.plans.length > 0 && [
      h('h3', '谢礼页图片'),
      k.s.gifts.length ? h('ul', k.s.gifts.map(x => k.row(`gift ${x.id}`, x.title, [`每月满 ${x.least} 元，${x.month ? `仅限 ${x.month}` : '长期提供'}`, `${x.files} 张，${size(x.size)}`],
        [k.sure(`gift ${x.id}`, '删除', '赞助者将无法再查看和下载', '删除', then(k, () => sponsor.dropGift(x.id), '已删除'))]))) : k.none('暂无图片，谢礼页仅显示留言和感谢卡'),
      h('details', [h('summary', '上传图片'),
        k.field('标题', { placeholder: '例如：四时壁纸', value: g.title, maxlength: 40, onInput: set('title') }),
        k.field('可见金额（每月满多少元）', { type: 'number', min: 0, value: g.least, onInput: set('least') }),
        k.field('月份', { type: 'month', placeholder: '2027-01', value: g.month, onInput: set('month') }), hint('仅提供给当月的赞助者，留空则长期提供'),
        k.field('图片', { type: 'file', key: k.s.turn, multiple: true, accept: 'image/png,image/jpeg,image/gif,image/webp', onChange: e => { picked = [...e.target.files]; k.s.picked = picked.length } }), hint('可多选，每张不超过 3 MB'),
        k.main(k.s.sent || '上传', put(k), { disabled: !k.s.picked || !g.title.trim() || g.least === '' })])
    ]
  }
  const cards = k => {
    const real = k.s.cards.filter(x => !x.test), tests = k.s.cards.filter(x => x.test), left = real.filter(x => x.state !== 'sent'), sent = real.filter(x => x.state === 'sent')
    return [
      h('h3', k.s.plans.length ? '谢礼页记录' : '感谢卡'),
      h('p', k.s.plans.length ? `每月满：${k.s.tiers.join('，')}。可在设置“谢礼档位”中更改` : k.s.card ? `${k.s.card} 起，达到感谢卡金额的赞助会自动生成感谢卡并私信发送链接` : '未启用。请在设置中填写“感谢卡起始日期”'),
      (k.s.card || k.s.plans.length) && !k.s.by && h('p', { class: 'bad' }, '感谢卡落款为空，卡片上只显示日期。请在设置中填写“感谢卡落款”'),
      h('div', { class: 'acts' }, [k.button(k.s.preview.open ? '收起预览' : '预览感谢卡', show(k), { 'aria-expanded': k.s.preview.open }), !k.s.missing && !k.s.plans.length && k.sure('try', '发送测试感谢卡', '将通过你的爱发电账号给自己发送一条私信', '发送', then(k, sponsor.tryCard, '测试感谢卡已发送，请查看爱发电私信'))]),
      preview(k),
      left.length > 0 && h('ul', left.map(x => card(k, x))),
      sent.length > 0 && h('ul', sent.map(x => k.row(`card ${x.id}`, x.name, [`${x.amount} 元，${x.day}`, HOW.sent, open(x)], [drop(k, x)]))),
      tests.length > 0 && [h('h3', '测试记录'), h('ul', tests.map(x => test(k, x)))]
    ]
  }
  return page('sponsor', '赞助名单', {
    state: { missing: '', auto: false, blank: '', told: '', card: '', by: '', tiers: [], plans: [], plan_wrong: [], plan: '', fill: false, halt: { why: '', before: '' }, reply_error: '', find: '', gifts: [], gift: { title: '', least: 5, month: '' }, found: {}, made: '', picked: 0, sent: '', turn: 0, preview: { open: false, name: '小明', by: '', src: '', why: '' }, tests: null, last: 0, error: '', list_error: '', waiting: [], added: [], cards: [], names: {} }, load, fresh: true, leave: () => clearTimeout(timer),
    view: k => [
      k.s.missing ? h('p', { class: 'none' }, `${k.s.missing}。在设置中填写后，每 10 分钟自动查询爱发电`)
        : h('p', [k.s.last ? `上次查询：${ago(k.s.last)}` : '尚未查询', k.s.auto ? '，无异常的赞助自动加入名单' : '', k.s.blank && `。未填写名称时：${k.s.blank}`]),
      [k.s.error, k.s.list_error].filter(Boolean).map(t => h('p', { class: 'bad' }, t)),
      h('div', { class: 'acts' }, [!k.s.missing && k.act('立即查询', async () => { const n = await sponsor.fetch(); await load(k); k.say(n ? `新增 ${n} 笔赞助` : '暂无新赞助') }),
        k.act('测试连接', async () => { k.s.tests = null; k.s.tests = await sponsor.check() })]),
      tested(k),
      h('h3', '待处理'),
      k.s.waiting.length ? h('ul', k.s.waiting.map(x => one(k, x))) : k.none('暂无待处理的赞助'),
      k.s.added.length > 0 && [h('h3', '最近加入'), h('ul', k.s.added.map(x => k.row(x.id, x.name, [x.amount ? `${x.amount} 元，${x.day}` : `${x.day}，未显示金额`, !x.on && '已不在名单中'],
        x.on ? [k.sure(`down ${x.id}`, '移除', '将从网站名单中移除此名称', '移除', then(k, () => sponsor.down(x.id), '已移除，网站将在几分钟内更新'))] : [k.act('重新加入', then(k, () => sponsor.again(x.id), '已加入名单，网站将在几分钟内更新'))])))],
      h('h3', '爱发电说明文字'),
      h('p', '根据当前设置生成。更改“未填写名称时的处理方式”后，请同步更新爱发电上的说明'),
      h('blockquote', k.s.told),
      h('div', { class: 'acts' }, k.act('复制说明', async () => { await navigator.clipboard.writeText(k.s.told); k.say('已复制，请粘贴到爱发电') })),
      plans(k),
      gifts(k),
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
      k.s.stuck > 0 && h('p', `有 ${k.s.stuck} 张感谢卡待处理`),
      host.go && h('div', { class: 'acts' }, k.button('查看全部', () => { k.shut(); host.go('/sponsor') }))
    ]
  })
}

export default host => sponsorPlugin({
  blocks: [
    { id: 'all', path: '/sponsor', title: '赞助名单', component: createPage(host), fits: ['page', 'settings'], perm: 'sponsor:manage' },
    { id: 'new', title: '新赞助', component: createNew(host), fits: ['home', 'side', 'notice', 'dialog'], at: ['home'], perm: 'sponsor:manage', order: 40 }
  ]
})
