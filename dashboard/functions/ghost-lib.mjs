// Pure parts of the ghost: package spotting, the fallback matcher, and the answer guards.
import { containsBannedWords, hasUnexpectedNumber, numbers, unknown } from './ask-guards.mjs'
import { packageKey } from './ghost-record.mjs'

// Words that are also package names but are ordinary talk in a question about this project.
const NEVER = new Set(('a an the this that these those it its is are was were be do does did you your yours my we our they their them '
  + 'one any all each every some other another more most rest everything anything something nothing what which who whom why how when where '
  + 'can could would will should not no yes and or but if then than so with without from into about over under for of on in at to by as '
  + 'package packages python tests test fix fixed run running revive revived save saved list full site project ghost necromancer kiro '
  + 'docker pytest pip setuptools distutils pkg-resources imp configparser collections versioneer lxml flask six rule rules spell spells '
  + 'spec specs hook hooks tier tiers number numbers count counts funnel stage stages chapter chapters answer question please tell me '
  + 'hello hey thanks weather code coding help new old next last first same').split(' '))

let cache
function prepare(names) {
  if (cache?.names !== names) {
    cache = {
      names,
      brought: new Set(names.brought),
      withTests: new Set(names.withTests.split(' ')),
      vocabulary: new Set(names.vocabulary.split(' ')),
    }
  }
  return cache
}

/**
 * Names in a question. `found` are names the pool has with tests (or that came back);
 * `asked` is a name the visitor clearly asked about, whether or not the pool has it.
 */
export function detectPackages(question, names) {
  const { brought, withTests, vocabulary } = prepare(names)
  const words = (question.match(/[A-Za-z0-9_](?:[A-Za-z0-9_.-]*[A-Za-z0-9_])?/g) ?? [])
  const found = []
  const used = new Set()
  const add = (key) => { if (!found.includes(key)) found.push(key) }
  const filename = (word) => /\.(py|md|json|jsonl|toml|cfg)$/i.test(word) || /^[rtc]0\d\d$/i.test(word) || /^[\d.]+$/.test(word)
  for (let i = 0; i + 1 < words.length; i++) {
    const key = packageKey(`${words[i]}-${words[i + 1]}`)
    const plain = [words[i], words[i + 1]].every((w) => vocabulary.has(w.toLowerCase()) || NEVER.has(w.toLowerCase()))
    const small = [words[i], words[i + 1]].some((w) => w.length < 3 || NEVER.has(w.toLowerCase()))
    if (brought.has(key) ? !plain : withTests.has(key) && !plain && !small) { add(key); used.add(i).add(i + 1) }
  }
  words.forEach((word, i) => {
    if (used.has(i) || filename(word)) return
    const key = packageKey(word)
    if (NEVER.has(key) || key.length < 3) return
    if (brought.has(key)) add(key)
    else if (withTests.has(key) && (/[-_.0-9]/.test(word) || (key.length >= 4 && !vocabulary.has(key)))) add(key)
  })
  const cue = question.match(new RegExp(
    '(?:happened (?:to|with)|what about|how about|\\bpackage (?:called |named )?|(?:you|did) (?:revive|save|fix|raise)|'
    + '\\brevive)\\s+["\'`]?([A-Za-z0-9_][A-Za-z0-9_.-]*)', 'i'))
    ?? question.match(/\b(?:is|was)\s+["'`]?([A-Za-z0-9_][A-Za-z0-9_.-]*)["'`]?\s+(?:dead|alive|revived|saved|broken|in the (?:pool|record|register))/i)
  const word = cue?.[1].replace(/[.-]+$/, '')
  const asked = word && !filename(word) && !(NEVER.has(word.toLowerCase()) && !/package (?:called |named )?["'`]?six\b/i.test(question))
    ? packageKey(word) : undefined
  return { found, asked }
}

export const notInPool = (name, pool) =>
  `${name} isn't in the pool of ${new Intl.NumberFormat('en-US').format(pool)} packages this run drew on, so I have no verdict for it. `
  + 'You can search every name the run did draw on at /ledger.'

const STOP = new Set('what does do the a an is are was were how why you your i me my it its of to in on and or for this that them they did can could with be mean means about'.split(' '))
const tokens = (text) => new Set((text.toLowerCase().match(/[a-z0-9]+/g) ?? []).filter((w) => !STOP.has(w)).map((w) => w.replace(/(ed|es|s|ing)$/, '')))

/** No model: a package record, else the closest approved answer, else an honest pointer. */
export function matcher(question, chips, records) {
  const reply = (answer, label, url) => ({ answer, sources: [{ label, url }] })
  // One of the approved questions, asked as written: its approved answer.
  const plain = (text) => text.toLowerCase().replace(/[^a-z0-9]/g, '')
  const approved = chips.find((chip) => plain(chip.q) === plain(question))
  if (approved) return reply(approved.a, 'Register', '/ledger')
  if (/full list|all (the )?packages|search.*packages/i.test(question)) {
    return reply('Every name the run drew on can be searched in the Register at /ledger', 'Register', '/ledger')
  }
  if (/\bchapters?\b/i.test(question)) {
    return reply('The home page chapters are the opening, How it works, the ezodf demo, The Rising, The Spellbook, Built with Kiro and Explore: '
      + 'what breaks, how one spell raises a package, how many came back, which spells did it, and where to check for yourself.', 'Home', '/')
  }
  // A claimed count: answer with the recorded funnel instead of echoing it.
  if (/\b(revived|saved|brought back)\b/i.test(question) && /\d[\d,]{2,}/.test(question)) {
    return reply(chips[5].a, 'Register', '/ledger')
  }
  if (records.length) {
    const { name, text, found } = records[0]
    if (!found) return { answer: text, sources: [{ label: 'Register', url: '/ledger' }] }
    const brief = text.replace(/^Package \S+\. /, '')
    return { answer: `${name}: ${brief} /pkg/${name}`, sources: [{ label: name, url: `/pkg/${name}` }] }
  }
  const register = [{ label: 'Register', url: '/ledger' }]
  if (/\btests?\b/i.test(question) && /edit|chang|modif|touch|cheat|rewr|alter|fak/i.test(question)) {
    return { answer: chips[4].a, sources: register }
  }
  const asked = tokens(question)
  let best = { score: 0 }
  for (const chip of chips) {
    const title = tokens(chip.q)
    const shared = [...asked].filter((word) => title.has(word)).length
    const score = shared / Math.max(2, Math.min(asked.size, title.size))
    if (score > best.score) best = { score, chip }
  }
  return best.score >= 0.5 ? { answer: best.chip.a, sources: register } : { answer: unknown, sources: register }
}

/** Why a model reply may not be shown, or '' when it may. */
export function rejection(answer, context, records) {
  if (!answer) return 'empty'
  if (containsBannedWords(answer) || /\bprove[sd]?\b|\bproving\b|Kenney|not recorded|MR-2026-/i.test(answer)) return 'banned wording'
  if (hasUnexpectedNumber(answer, new Set(numbers(context)))) return 'unexpected number'
  // The git history does not support this, though some site copy reads that way.
  if (/every rule (began|started|was spec)|spec(['’]d|ced)? (in Kiro )?first/i.test(answer) && !/\bnot\b/i.test(answer)) return 'spec-first claim'
  const restored = records.some((record) => record.tier === 'restored to era')
  if (answer.split(/(?<=[.!?])\s+/).some((s) => /pass(es|ed)? again/i.test(s) && (restored || /restor/i.test(s)))) {
    return 'restored described as passing again'
  }
  return ''
}

/** Split the model's "SOURCES: B,C" tail from the reply and drop links we don't serve. */
export function tidy(reply, blocks) {
  const cited = reply.match(/\n?\s*\**SOURCES?\**\s*:\s*([A-Z](?:\s*[,&]\s*[A-Z])*)?\s*\.?\s*$/i)
  const letters = cited?.[1]?.toUpperCase().match(/[A-Z]/g) ?? []
  let answer = (cited ? reply.slice(0, cited.index) : reply).replace(/\s*\[[A-Z](?:\s*,\s*[A-Z])*\]/g, '').trim()
  const repo = 'https://github.com/atharv109/necromancer'
  answer = answer
    .replace(/\[([^\]]*)\]\(([^)\s]+)\)/g, '$1 $2')
    .replace(/https?:\/\/[^\s)\]]+/g, (url) => (url.startsWith(repo) ? url : ''))
    .replace(/(^|\s)\/pkg\/([\w.-]*[\w-])/g, (all, space, name) =>
      (blocks.some((b) => b.text.toLowerCase().includes(name.toLowerCase())) ? all : `${space}/ledger`))
    .replace(/[ \t]{2,}/g, ' ')
    .trim()
  const pick = letters.map((letter) => blocks.find((b) => b.letter === letter)).filter(Boolean)
  // A package chip only when the reply names that package.
  const relevant = pick.filter((b) => !b.source.url.startsWith('/pkg/') || answer.toLowerCase().includes(b.source.label.toLowerCase()))
  const sources = []
  for (const block of relevant.length ? relevant : [blocks[0]]) {
    if (block.source && !sources.some((s) => s.url === block.source.url)) sources.push(block.source)
  }
  return { answer, sources: sources.slice(0, 2) }
}

export { unknown }
