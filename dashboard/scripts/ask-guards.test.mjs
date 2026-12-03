import assert from 'node:assert/strict'
import { mock, test } from 'node:test'
import { onRequestPost } from '../functions/api/ask.ts'

const fallback = "I don't know that one — the full record is on GitHub: https://github.com/atharv109/necromancer"
const binding = (response) => ({ run: async () => ({ response }) })
const good = '3,438 packages broke on Python 3.13.'

function ask(ip, question, AI) {
  return onRequestPost({
    request: new Request('http://localhost/api/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'CF-Connecting-IP': ip },
      body: JSON.stringify({ question }),
    }),
    env: { AI },
  })
}

test('accepts recorded counts, Python versions and years', async () => {
  for (const answer of [good, 'Python 3.8 and Python 3.13.', 'The project started in 2026.']) {
    const response = await ask('192.0.2.1', 'What does the record say?', binding(answer))
    assert.equal(response.status, 200)
    assert.deepEqual(await response.json(), { answer })
  }
})

test('replaces an unrecorded integer or decimal with the exact fallback', async () => {
  for (const answer of ['3,439 packages broke on Python 3.13.', '3,438.5 packages broke.']) {
    const response = await ask('192.0.2.2', 'How many broke?', binding(answer))
    assert.equal(response.status, 200)
    assert.deepEqual(await response.json(), { answer: fallback })
  }
})

test('filters every banned phrase and permits the ezodf exception', async () => {
  const banned = ['PROVEN', 'proof that', 'behavior-verified', 'guarantee', 'untouched',
    'every one passes', 'all tests pass']
  for (const phrase of banned) {
    const response = await ask('192.0.2.3', 'What does the record say?', binding(phrase))
    assert.equal(response.status, 200)
    assert.deepEqual(await response.json(), { answer: fallback }, phrase)
  }
  const answer = "ezodf's original tests, untouched, now pass."
  assert.deepEqual(await (await ask('192.0.2.3', 'How was ezodf fixed?', binding(answer))).json(), { answer })
})

test('enforces the 300-character limit and strips HTML before calling AI', async () => {
  const received = []
  const AI = { run: async (_model, { messages }) => {
    received.push(messages[1].content)
    return { response: good }
  } }
  const boundary = 'a'.repeat(300)
  assert.equal((await ask('192.0.2.4', boundary, AI)).status, 200)
  assert.equal((await ask('192.0.2.4', '<b title=">">How many?</b><!-- comment -->', AI)).status, 200)
  for (const question of ['a'.repeat(301), '<b></b>', '', 12, null]) {
    const response = await ask('192.0.2.4', question, AI)
    assert.equal(response.status, 400)
    assert.deepEqual(await response.json(), { error: 'invalid_question' })
  }
  assert.deepEqual(received, [boundary, 'How many?'])
})

test('limits each IP to 10 per rolling minute and 50 per rolling day', async (t) => {
  const minute = 60_000
  const day = 24 * 60 * minute
  let now = Date.now()
  t.mock.method(Date, 'now', () => now)
  const ip = '192.0.2.5'
  const AI = { run: mock.fn(async () => ({ response: good })) }
  const request = () => ask(ip, 'How many broke?', AI)
  for (let window = 0; window < 5; window++) {
    for (let i = 0; i < 10; i++) assert.equal((await request()).status, 200)
    now += minute - 1
    const limited = await request()
    assert.equal(limited.status, 429)
    assert.deepEqual(await limited.json(), { error: 'rate_limited' })
    now++
  }
  const daily = await request()
  assert.equal(daily.status, 429)
  assert.equal(AI.run.mock.callCount(), 50)
  assert.equal((await ask('192.0.2.6', 'How many broke?', AI)).status, 200)
  now += day - 5 * minute
  assert.equal((await request()).status, 200)
})

test('preserves the exact refusal and returns an unavailable response on AI failure', async (t) => {
  const ip = '192.0.2.7'
  const question = 'Is numpy dead?'
  const refusal = await ask(ip, question, binding(fallback))
  assert.deepEqual(await refusal.json(), { answer: fallback })
  const log = t.mock.method(console, 'error', () => {})
  const failed = { run: async () => { throw new Error('Stubbed AI failure') } }
  for (const AI of [undefined, binding(undefined), binding('  '), failed]) {
    const response = await ask(ip, question, AI)
    assert.equal(response.status, 503)
    assert.deepEqual(await response.json(), { error: 'unavailable' })
  }
  assert.equal(log.mock.callCount(), 1)
})
