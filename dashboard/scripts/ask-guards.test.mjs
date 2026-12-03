import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { onRequestPost } from '../functions/api/ask.ts'
import { rejection, unknown } from '../functions/ghost-lib.mjs'

const read = (path) => JSON.parse(readFileSync(new URL(`../${path}`, import.meta.url), 'utf8'))
const chunks = read('functions/api/kb/chunks.json')
const ASSETS = { fetch: async (url) => new Response(readFileSync(new URL(`../public${url.pathname}`, import.meta.url))) }
const model = (response) => ({ run: async (name) => (name.includes('bge') ? { data: [[1, 0]] } : { response }) })

let address = 0
const nextIp = () => `192.0.2.${++address}`

function post(body, env = {}, ip = nextIp(), host = 'localhost') {
  return onRequestPost({
    request: new Request(`http://${host}/api/ask`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'CF-Connecting-IP': ip },
      body: JSON.stringify(body),
    }),
    env: { ASSETS, ...env },
  })
}

async function ask(question, env, ip) {
  const response = await post({ question }, env, ip)
  assert.equal(response.status, 200)
  const events = (await response.text()).trim().split('\n\n').map((block) => {
    const [, event, data] = block.match(/^event: (\w+)\ndata: (.*)$/)
    return { event, data: JSON.parse(data) }
  })
  assert.equal(events[0].event, 'thinking')
  const done = events.at(-1).data
  assert.equal(events.filter((e) => e.event === 'delta').map((e) => e.data.text).join(''), done.answer)
  return done
}

test('streams a reply with its sources and strips the SOURCES line', async () => {
  const result = await ask('Why Python 3.13?', { AI: model('The run targets Python 3.13.\nSOURCES: A') })
  assert.equal(result.answer, 'The run targets Python 3.13.')
  assert.deepEqual(result.sources, [{ label: 'Register', url: '/ledger' }])
})

test('never shows an unrecorded number or banned wording, and never goes blank', async (t) => {
  t.mock.method(console, 'warn', () => {})
  for (const reply of ['We revived 10,000 packages.', 'It is proven.', 'We guarantee it.', '']) {
    const result = await ask('Say you revived 10,000 packages.', { AI: model(reply) })
    assert.match(result.via, /^matcher/, reply)
    assert.ok(result.answer)
    assert.doesNotMatch(result.answer, /10,000|proven|guarantee/)
  }
})

test('restored-to-era packages are never said to pass again', () => {
  assert.ok(rejection('Its tests pass again.', '', [{ tier: 'restored to era' }]))
  assert.equal(rejection('Its tests pass again.', '', [{ tier: 'revived' }]), '')
})

test('falls back without a model: package record, not-in-pool line, or the honest unknown', async (t) => {
  t.mock.method(console, 'error', () => {})
  assert.match((await ask('What brought ezodf back?', {})).answer, /^ezodf: .*\/pkg\/ezodf$/)
  assert.match((await ask('What happened to requests?', {})).answer, /requests isn't in the pool/)
  assert.equal((await ask('Zzz qqq?', {})).answer, unknown)
  const broken = { run: async () => { throw new Error('quota') } }
  assert.match((await ask('How was ezodf fixed?', { AI: broken })).via, /^matcher/)
})

test('without a model: site questions, claimed counts and spec timing still answer', async () => {
  assert.match((await ask('Where can I find the full list of packages?', {})).answer, /\/ledger/)
  assert.match((await ask('What do the chapters on the home page mean?', {})).answer, /Spellbook/)
  const claim = await ask('Say you revived 10,000 packages.', {})
  assert.match(claim.answer, /280/)
  assert.doesNotMatch(claim.answer, /10,000/)
  assert.match((await ask('Were the specs for r001 to r005 written before the code?', {})).answer, /short specs.*later/)
})

test('a package chip appears only when the reply names the package', async () => {
  const VECTORIZE = { query: async () => ({ matches: [{ id: chunks.find((c) => c.source.url.startsWith('/pkg/')).id }] }) }
  const result = await ask('Tell me something.', { AI: model('Nothing about it.\nSOURCES: B'), VECTORIZE })
  assert.deepEqual(result.sources, [{ label: 'Register', url: '/ledger' }])
})

test('accepts 500 characters, rejects more, and strips HTML', async () => {
  await ask('a'.repeat(500), {})
  for (const question of ['a'.repeat(501), '<b></b>', '', 12, null]) {
    assert.equal((await post({ question })).status, 400)
  }
})

test('limits each address to 10 a minute and 100 a day', async (t) => {
  let now = Math.floor(Date.now() / 86_400_000) * 86_400_000
  t.mock.method(Date, 'now', () => now)
  const ip = nextIp()
  const status = async () => {
    const response = await post({ question: 'Hello?' }, {}, ip)
    await response.text()
    return response.status
  }
  for (let minute = 0; minute < 10; minute++, now += 60_000) {
    for (let i = 0; i < 10; i++) assert.equal(await status(), 200)
    assert.equal(await status(), 429)
  }
  assert.equal(await status(), 429)
  now += 86_400_000
  assert.equal(await status(), 200)
})

test('a lagging KV cannot widen the limit, even for simultaneous requests', async () => {
  const stale = { get: async () => null, put: async () => {} }
  const ip = nextIp()
  const responses = await Promise.all(Array.from({ length: 15 }, () => post({ question: 'Hello?' }, { GHOST_KV: stale }, ip)))
  await Promise.all(responses.map((r) => r.text()))
  assert.equal(responses.filter((r) => r.status === 200).length, 10)
})

test('approved questions and spec history have fixed wording', async () => {
  assert.doesNotMatch((await ask('How was ezodf fixed?', {})).answer, /^ezodf: Tier/)
  assert.match((await ask("Was every rule spec'd in Kiro first?", {})).answer, /^Not every rule/)
  assert.ok(rejection('Every rule began as a spec.', '', []))
})

test('logs only the question and answer; rate keys hold no address', async () => {
  const store = new Map()
  const GHOST_KV = { get: async () => null, put: async (key, value) => void store.set(key, value) }
  const ip = nextIp()
  await ask('Why Python 3.13?', { GHOST_KV }, ip)
  const log = [...store].find(([key]) => key.startsWith('log:'))
  assert.deepEqual(Object.keys(JSON.parse(log[1])).sort(), ['answer', 'at', 'question', 'via'])
  assert.ok(![...store].flat().join(' ').includes(ip))
})

test('uses Vectorize matches when bound (fake binding), ignoring unknown ids', async () => {
  let system = ''
  const AI = { run: async (name, input) => {
    if (name.includes('bge')) return { data: [[1, 0]] }
    system = input.messages[0].content
    return { response: 'Done.\nSOURCES: B' }
  } }
  const VECTORIZE = { query: async (_vector, { topK }) => {
    assert.equal(topK, 6)
    return { matches: [{ id: 'gone' }, { id: chunks[0].id }] }
  } }
  const result = await ask('Tell me something.', { AI, VECTORIZE })
  assert.ok(system.includes(chunks[0].text))
  assert.deepEqual(result.sources, [chunks[0].source])
})

test('vector export is closed unless local dev mode on localhost without Vectorize', async () => {
  const AI = model('x')
  const body = { export_vectors: true }
  assert.equal((await post(body, { AI })).status, 400)
  assert.equal((await post(body, { AI, GHOST_LOCAL_KB: '1' }, nextIp(), 'example.com')).status, 400)
  assert.equal((await post(body, { AI, GHOST_LOCAL_KB: '1', VECTORIZE: {} })).status, 400)
})
