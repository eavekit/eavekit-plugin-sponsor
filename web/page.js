// 现成的赞助名单页，在后台安装时由插件管理加载。站点也可以不用它，照 index.js 自己写
import { h } from 'vue'
import { createSponsor, sponsorPlugin } from './index.js'
import { ago, hint, inZone, page, size, t } from './parts.js'
import { words } from './text.js'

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
      h('b', t('money', { amount: x.amount })), h('small', x.day || t('day.none')), x.note && h('p', { class: 'note' }, x.note),
      x.nick && x.nick !== x.name && h('small', t('nick', { name: x.nick })),
      !x.name && h('small', x.note ? t('name.ask') : t('nick.none')),
      ...x.doubts.map(text => h('small', { class: 'bad' }, text))
    ]),
    h('div', { class: 'acts' }, [
      h('input', { 'aria-label': t('name.show'), placeholder: t('name.show'), maxlength: 20, value: k.s.names[x.id], onInput: e => { k.s.names[x.id] = e.target.value } }),
      k.main(t('add'), then(k, () => sponsor.add(x.id, k.s.names[x.id]), t('added')), { disabled: !k.s.names[x.id]?.trim() }),
      k.act(t('add.quiet'), then(k, () => sponsor.add(x.id, k.s.names[x.id], false), t('added')), { disabled: !k.s.names[x.id]?.trim() }),
      k.sure(x.id, t('skip'), t('skip.why'), t('skip'), then(k, () => sponsor.skip(x.id), t('skipped')))
    ])
  ])
  const state = x => t(`state.${x.state}`)
  const copy = (k, x) => async () => { await navigator.clipboard.writeText(x.words); k.say(t('words.copied')) }
  const drop = (k, x) => k.sure(`drop ${x.id}`, t('undo'), t('undo.why'), t('undo'), then(k, () => sponsor.dropCard(x.id), t('undone')))
  const open = x => x.link && h('a', { href: x.link, target: '_blank', rel: 'noopener' }, x.page ? t('open.page') : t('open.card'))
  const how = x => [h('small', { class: ['ready', 'sent'].includes(x.state) ? '' : 'bad' }, x.why ? t('state.why', { state: state(x), why: x.why }) : state(x)), x.said && h('small', t('says', { said: x.said }))]
  const todo = x => ['failed', 'hand'].includes(x.state) ? t('todo.copy') : x.state === 'unsure' && t('todo.unsure')
  const test = (k, x) => k.row(`card ${x.id}`, t('test.card'), [x.day, how(x), x.state === 'failed' && t('test.own'), open(x)],
    [k.sure(`drop ${x.id}`, t('delete'), t('test.why'), t('delete'), then(k, () => sponsor.dropCard(x.id), t('test.gone')))])
  const card = (k, x) => {
    const id = `card ${x.id}`, send = then(k, () => sponsor.sendCard(x.id, k.s.names[id]), k.s.plans.length ? t('saved') : t('state.sent')), off = { disabled: !k.s.names[id]?.trim() }
    return h('li', { key: id }, [
      h('div', { class: 'what' }, [
        h('b', x.name || t('nick.none')), h('small', t('money.day', { amount: x.amount, day: x.day })),
        how(x), todo(x) && h('small', todo(x)), open(x)
      ]),
      h('div', { class: 'acts' }, [
        ['failed', 'hand'].includes(x.state) && x.words && k.main(t('words.copy'), copy(k, x)),
        h('input', { 'aria-label': t('card.name'), placeholder: t('card.name'), maxlength: 20, value: k.s.names[id], onInput: e => { k.s.names[id] = e.target.value } }),
        k.s.plans.length ? k[x.state === 'wait' ? 'main' : 'act'](x.page ? t('name.use') : t('name.save'), send, off) : x.state === 'unsure' ? k.sure(`send ${x.id}`, t('resend'), t('resend.why'), t('resend'), send, off) : x.state === 'failed' ? k.act(t('resend'), send, off) : k.main(t('send'), send, off),
        !['wait', 'failed', 'hand'].includes(x.state) && x.words && k.act(t('words.copy'), copy(k, x)),
        x.state !== 'wait' && k.act(t('mark'), then(k, () => sponsor.doneCard(x.id), t('marked'))),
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
  const show = k => () => { const p = k.s.preview; p.open = !p.open; if (p.open) { p.name ||= t('someone'); p.by = k.s.by; draw(k) } }
  const preview = k => {
    const p = k.s.preview
    return p.open && h('div', { class: 'preview' }, [
      k.field(t('name'), { value: p.name, maxlength: 20, onInput: type(k, 'name') }),
      k.field(t('by'), { value: p.by, maxlength: 40, onInput: type(k, 'by') }),
      p.why && h('p', { class: 'bad', role: 'status' }, p.why),
      p.src && h('img', { src: p.src, alt: t('preview.alt'), width: 1920, height: 1200 }),
      h('small', t('preview.help'))
    ])
  }
  const tested = k => k.s.tests && [
    h('ul', { 'aria-label': t('tests') }, k.s.tests.items.map(x => h('li', { key: x.name }, [
      h('div', { class: 'what' }, [h('b', x.name), x.why && h('small', x.why)]), h('span', { class: x.ok ? 'good' : x.ok === false ? 'bad' : 'none' }, x.ok ? t('pass') : x.ok === false ? t('fail') : t('unchecked'))]))),
    k.s.tests.link && h('p', [h('a', { href: k.s.tests.link, target: '_blank', rel: 'noopener' }, t('sample')), t('sample.help')])
  ]
  const copied = async (k, text, said) => { try { await navigator.clipboard.writeText(text); k.say(said) } catch { k.say(t('copy.self')) } }
  const title = (x, i) => x.name || t('plan', { n: i + 1 })
  const check = async k => { const got = await sponsor.links(); await load(k); k.s.found = Object.fromEntries(got.map(x => [x.id, x])) }
  // 设置里一项都不剩时，后端改回发私信，认不出的项也算一项
  const dropPlan = (k, id, why) => host.saveSetting && k.sure(`plan ${id}`, t('remove'), k.s.card && k.s.plans.length + k.s.plan_wrong.length === 1 ? t('plan.last', { why }) : why, t('remove'), then(k, () => sponsor.dropPlan(id), t('plan.removed')))
  const plan = (k, x, i) => {
    const found = k.s.found[x.id], bad = text => h('small', { class: 'bad' }, text)
    return k.row(x.id, title(x, i), [
      t('plan.id.is', { id: x.id }), t('plan.left', { n: x.left }), x.left < 5 && bad(t('plan.low')), found?.others > 0 && t('plan.others', { n: found.others }),
      found?.used > 0 && bad(t('plan.used', { n: found.used })), found?.twice > 0 && bad(t('plan.same', { n: found.twice }))
    ], [
      k.sure(`fill ${x.id}`, t('fill'), t('fill.why'), t('fill.go'), async () => {
        const got = await sponsor.fillLinks(x.id)
        await load(k)
        if (!got.done) throw new Error(t('fill.failed'))
        k.say(t('filled', { name: title(x, i), n: got.left }))
      }),
      k.act(t('copy.links'), async () => {
        k.s.made = (await sponsor.makeLinks(x.id)).join('\n')
        await load(k)
        await copied(k, k.s.made, t('links.copied'))
      }),
      dropPlan(k, x.id, t('plan.gone'))
    ])
  }
  const plans = k => (host.saveSetting || k.s.plans.length + k.s.plan_wrong.length > 0) && [
    h('h3', t('plans')),
    h('p', !k.s.plans.length ? t('plans.none') : t('plans.on', { fill: k.s.fill ? 'yes' : 'no' })),
    k.s.halt.why && [h('p', { class: 'bad', role: 'alert' }, k.s.halt.why), k.s.halt.before && k.field(t('before'), { value: k.s.halt.before, readonly: true, rows: 5 }, 'textarea')],
    k.s.reply_error && h('p', { class: 'bad' }, t('reply.failed', { why: k.s.reply_error })),
    h('ul', [...k.s.plans.map((x, i) => plan(k, x, i)), ...k.s.plan_wrong.map(x => k.row(`wrong ${x}`, x, h('small', { class: 'bad' }, t('plan.bad')), [dropPlan(k, x, t('plan.bad.why'))]))]),
    k.s.made && k.field(t('links.new'), { value: k.s.made, readonly: true, rows: 5 }, 'textarea'),
    host.saveSetting ? [k.field(t('plan.id'), { value: k.s.plan, autocomplete: 'off', spellcheck: false, onInput: e => { k.s.plan = e.target.value } }), hint(t('plan.id.help'))]
      : k.none(t('plans.set')),
    h('div', { class: 'acts' }, [
      host.saveSetting && k.act(t('plan.add'), async () => {
        await sponsor.addPlan(k.s.plan)
        k.s.plan = ''
        await load(k); k.say(t('plan.added'))
      }, { disabled: !k.s.plan.trim() }),
      k.s.plans.length > 0 && k.act(t('replies.check'), async () => { k.s.made = ''; await check(k); k.say(t('checked')) }),
      k.s.find && k.act(t('find.copy'), () => copied(k, k.s.find, t('find.copied')))
    ])
  ]
  const ratio = file => new Promise((yes, no) => {
    const img = new Image(), at = URL.createObjectURL(file), end = go => () => { URL.revokeObjectURL(at); go() }
    img.onload = end(() => yes(Math.min(1e4, Math.max(1, Math.round(img.naturalWidth / img.naturalHeight * 100)))))
    img.onerror = end(() => no(new Error(t('file.bad', { name: file.name }))))
    img.src = at
  })
  let picked = []
  const put = k => async () => {
    const { title, least, month } = k.s.gift, all = picked
    for (const [i, f] of all.entries()) {
      k.s.sent = t('uploading', { i: i + 1, n: all.length })
      try { await sponsor.addGift(f, { title, least: Number(least), month, ratio: await ratio(f) }) } catch (e) { k.s.sent = ''; await load(k); throw new Error(t('file.wrong', { name: f.name, why: e.message })) }
    }
    picked = []
    Object.assign(k.s, { sent: '', picked: 0, turn: k.s.turn + 1, gift: { title: '', least, month: '' } })
    await load(k); k.say(t('uploaded', { n: all.length }))
  }
  const gifts = k => {
    const g = k.s.gift, set = key => e => { g[key] = e.target.value }
    return k.s.plans.length > 0 && [
      h('h3', t('gifts')),
      k.s.gifts.length ? h('ul', k.s.gifts.map(x => k.row(`gift ${x.id}`, x.title, [t('gift.least', { n: x.least, month: x.month ? 'one' : 'none', name: x.month }), t('gift.files', { n: x.files, size: size(x.size) })],
        [k.sure(`gift ${x.id}`, t('delete'), t('gift.why'), t('delete'), then(k, () => sponsor.dropGift(x.id), t('deleted')))]))) : k.none(t('gift.none')),
      h('details', [h('summary', t('gift.add')),
        k.field(t('gift.title'), { placeholder: t('gift.title.like'), value: g.title, maxlength: 40, onInput: set('title') }),
        k.field(t('gift.min'), { type: 'number', min: 0, value: g.least, onInput: set('least') }),
        k.field(t('gift.month'), { type: 'month', placeholder: '2027-01', value: g.month, onInput: set('month') }), hint(t('gift.month.help')),
        k.field(t('gift.images'), { type: 'file', key: k.s.turn, multiple: true, accept: 'image/png,image/jpeg,image/gif,image/webp', onChange: e => { picked = [...e.target.files]; k.s.picked = picked.length } }), hint(t('gift.images.help')),
        k.main(k.s.sent || t('upload'), put(k), { disabled: !k.s.picked || !g.title.trim() || g.least === '' })])
    ]
  }
  const cards = k => {
    const real = k.s.cards.filter(x => !x.test), tests = k.s.cards.filter(x => x.test), left = real.filter(x => x.state !== 'sent'), sent = real.filter(x => x.state === 'sent')
    return [
      h('h3', k.s.plans.length ? t('pages') : t('cards')),
      h('p', k.s.plans.length ? t('tiers', { tiers: k.s.tiers.join(t('comma')) }) : k.s.card ? t('cards.on', { day: k.s.card }) : t('cards.off')),
      (k.s.card || k.s.plans.length) && !k.s.by && h('p', { class: 'bad' }, t('by.none')),
      h('div', { class: 'acts' }, [k.button(k.s.preview.open ? t('preview.close') : t('preview'), show(k), { 'aria-expanded': k.s.preview.open }), !k.s.missing && !k.s.plans.length && k.sure('try', t('try'), t('try.why'), t('send'), then(k, sponsor.tryCard, t('tried')))]),
      preview(k),
      left.length > 0 && h('ul', left.map(x => card(k, x))),
      sent.length > 0 && h('ul', sent.map(x => k.row(`card ${x.id}`, x.name, [t('money.day', { amount: x.amount, day: x.day }), state(x), open(x)], [drop(k, x)]))),
      tests.length > 0 && [h('h3', t('tests.past')), h('ul', tests.map(x => test(k, x)))]
    ]
  }
  return page('sponsor', () => t('page.title'), {
    state: { missing: '', auto: false, blank: '', told: '', card: '', by: '', tiers: [], plans: [], plan_wrong: [], plan: '', fill: false, halt: { why: '', before: '' }, reply_error: '', find: '', gifts: [], gift: { title: '', least: 5, month: '' }, found: {}, made: '', picked: 0, sent: '', turn: 0, preview: { open: false, name: '', by: '', src: '', why: '' }, tests: null, last: 0, error: '', list_error: '', waiting: [], added: [], cards: [], names: {} }, load, fresh: true, leave: () => clearTimeout(timer),
    view: k => [
      k.s.missing ? h('p', { class: 'none' }, t('missing', { why: k.s.missing }))
        : h('p', [k.s.last ? t('last', { when: ago(k.s.last) }) : t('last.none'), k.s.auto ? t('auto') : '', k.s.blank && t('blank', { how: k.s.blank })]),
      [k.s.error, k.s.list_error].filter(Boolean).map(text => h('p', { class: 'bad' }, text)),
      h('div', { class: 'acts' }, [!k.s.missing && k.act(t('fetch'), async () => { const n = await sponsor.fetch(); await load(k); k.say(n ? t('fetched', { n }) : t('fetched.none')) }),
        k.act(t('check'), async () => { k.s.tests = null; k.s.tests = await sponsor.check() })]),
      tested(k),
      h('h3', t('todo')),
      k.s.waiting.length ? h('ul', k.s.waiting.map(x => one(k, x))) : k.none(t('todo.none')),
      k.s.added.length > 0 && [h('h3', t('recent')), h('ul', k.s.added.map(x => k.row(x.id, x.name, [x.amount ? t('money.day', { amount: x.amount, day: x.day }) : t('day.quiet', { day: x.day }), !x.on && t('off')],
        x.on ? [k.sure(`down ${x.id}`, t('remove'), t('down.why'), t('remove'), then(k, () => sponsor.down(x.id), t('downed')))] : [k.act(t('again'), then(k, () => sponsor.again(x.id), t('added')))])))],
      h('h3', t('told')),
      h('p', t('told.help')),
      h('blockquote', k.s.told),
      h('div', { class: 'acts' }, k.act(t('told.copy'), async () => { await navigator.clipboard.writeText(k.s.told); k.say(t('told.copied')) })),
      plans(k),
      gifts(k),
      cards(k)
    ]
  })
}

/** 有新赞助等着看，放在首页、侧边栏这些地方。没有就不出现 */
export const createNew = host => {
  inZone(host)
  const sponsor = createSponsor(host)
  return page('sponsor', () => t('new.title'), {
    small: true, state: { waiting: [], stuck: 0 }, fresh: true, every: 300e3, again: () => host.changed?.('/admin/sponsor'),
    load: async ({ s }) => {
      const got = await sponsor.load()
      Object.assign(s, { waiting: got.waiting, stuck: got.cards.filter(x => !x.test && !['sent', 'ready'].includes(x.state)).length })
    },
    view: k => k.s.waiting.length + k.s.stuck > 0 && [
      k.s.waiting.length > 0 && h('p', t('new.waiting', { n: k.s.waiting.length })),
      k.s.stuck > 0 && h('p', t('new.cards', { n: k.s.stuck })),
      host.go && h('div', { class: 'acts' }, k.button(t('all'), () => { k.shut(); host.go('/sponsor') }))
    ]
  })
}

export default host => sponsorPlugin({
  blocks: [
    { id: 'all', path: '/sponsor', title: '赞助名单', label: () => words(host)('page.title'), component: createPage(host), fits: ['page', 'settings'], perm: 'sponsor:manage' }, // i18n: 旧版框架只认 title
    { id: 'new', title: '新赞助', label: () => words(host)('new.title'), component: createNew(host), fits: ['home', 'side', 'notice', 'dialog'], at: ['home'], perm: 'sponsor:manage', order: 40 } // i18n: 同上
  ]
})
