import { readFile, mkdir, writeFile } from 'node:fs/promises'
import ts from 'typescript'

const read = (path) => readFile(new URL(path, import.meta.url), 'utf8')
const load = async (name) => JSON.parse(await read(`../public/data/${name}.json`))
const source = await read('../src/home25d/narrator-text.ts')
const { outputText } = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ESNext },
})
const { QUESTIONS, resolveTemplate } = await import(
  `data:text/javascript;base64,${Buffer.from(outputText).toString('base64')}`
)

const [readme, index, spells, causes, refusals, versioneer, kiro, shard] = await Promise.all([
  read('../../README.md'), load('index'), load('spells'), load('causes'), load('refusals'),
  load('versioneer'), load('kiro'), load('packages/28'),
])
const data = { index, spells, causes, refusals, versioneer, kiro, ezodf: shard.ezodf }
const chips = QUESTIONS.map(({ q, a }) => ({
  question: resolveTemplate(q, data),
  answer: resolveTemplate(a, data),
}))
if (chips.length !== 13 || chips.some(({ question, answer }) => /\{[\w().-]+\}/.test(question + answer))) {
  throw new Error('Expected all 13 narrator answers to resolve against the import')
}

const { stages, broughtBack, verdicts, integrity, provenance } = index
const facts = {
  readme: readme.split(/^## Ground rules/m)[0].trim(),
  import: { stages, broughtBack, verdicts, integrity, provenance },
  chips,
}
const output = new URL('../functions/api/', import.meta.url)
await mkdir(output, { recursive: true })
await writeFile(new URL('facts.json', output), JSON.stringify(facts, null, 2) + '\n')
