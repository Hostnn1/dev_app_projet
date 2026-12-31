import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { randomUUID } from 'node:crypto'
import { client } from '../web/api.js'
import { csv, decode, parseCsv } from '../web/csv.js'
import { count, invalid, checkBatch, bytes, record, stats, fresh, examples } from '../web/session.js'
import { esc, pct } from '../web/ui.js'
import { filtered, result } from '../web/views.js'

const story = examples['Carte bancaire']
const model = { max_text: 10000, max_batch: 10, max_body_bytes: 524288 }
const read = (file) => readFileSync(new URL('../' + file, import.meta.url), 'utf8')
test('La session commence vide, sans durée ni score inventé', () => {
  const { average, duration, review, byCategory } = stats(fresh().history)
  assert.deepEqual([average, duration, review, byCategory.size], [null, null, 0, 0])
})
test('Un lot compte comme une durée, avec dédoublonnage par requête', () => {
  const s = fresh(),
    a = { category: 'A', score: 1, review: false },
    b = { category: 'B', score: 0.2, review: true }
  const batch = { results: [a, b], request_id: 'b', processing_ms: 10 }
  record(s, ['a', 'b'], batch)
  record(s, ['a', 'b'], batch)
  record(s, ['c'], { ...a, request_id: 'c', processing_ms: 4 })
  const r = stats(s.history)
  assert.equal(s.history.length, 3)
  assert.equal(r.duration, 7)
  assert.equal(r.average, 2.2 / 3)
  assert.equal(r.review, 1)
  assert.equal(r.byCategory.get('A'), 2)
  assert.deepEqual(r.bins, [0, 1, 0, 0, 2])
  s.filter.status = 'true'
  assert.equal(filtered(s)[0].text, 'b')
  assert.equal(fresh().history.length, 0)
})
test('Tri et filtres de session sont non destructifs', () => {
  const s = fresh()
  s.history = [
    { text: 'CREDIT', category: 'A', score: 0.2 },
    { text: 'loan', category: 'B', score: 0.6 },
  ]
  s.filter.sort = 'score'
  assert.equal(filtered(s)[0].category, 'B')
  assert.equal(s.history[0].category, 'A')
  s.filter.category = 'A'
  s.filter.query = 'credit'
  assert.equal(filtered(s).length, 1)
})
test('Validation du texte après nettoyage et limite en points de code', () => {
  assert.equal(count('a🔵'), 2)
  for (const t of ['', '   ', 'XXXX 12 34 XXX XXX', 'test@example.com', 'https://example.org'])
    assert.ok(invalid(t, 10000))
  assert.equal(invalid('a'.repeat(10000), 10000), '')
  assert.ok(invalid('a'.repeat(10001), 10000))
})
test('Taille UTF-8 du corps, limites dynamiques et lot indivisible', () => {
  assert.equal(bytes({ texts: ['é'] }), Buffer.byteLength(JSON.stringify({ texts: ['é'] })))
  assert.ok(checkBatch([], model))
  assert.ok(checkBatch(Array(11).fill(story), model))
  assert.ok(checkBatch([story, ''], model))
  assert.ok(checkBatch([story], { ...model, max_text: 20 }))
  assert.ok(checkBatch([story], { ...model, max_body_bytes: 5 }))
  assert.equal(checkBatch(Array(10).fill(story), model), '')
})
test('Modèle CSV fourni et toutes les familles fictives', () => {
  const rows = parseCsv(read('web/exemple.csv'), 10)
  assert.deepEqual(rows, Object.values(examples))
  assert.equal(rows.length, 8)
  assert.equal(checkBatch(rows, model), '')
})
test('CSV multiligne, guillemets doublés, virgules et séparateurs', () => {
  assert.deepEqual(parseCsv('\uFEFFid;text\r\n1;"A, ""B""\r\nC"\r\n', 3), ['A, "B"\nC'])
  assert.deepEqual(parseCsv('text\tother\n"Hi, you"\t123', 1), ['Hi, you'])
  assert.deepEqual(parseCsv('id,Consumer complaint narrative\n1,"My account, again"', 2), [
    'My account, again',
  ])
})
test('Fichiers mal formés rejetés intégralement', () => {
  for (const t of [
    '',
    'other\n1',
    'text',
    'text,text\n1,2',
    'text\n1\n2',
    'text\n"a',
    'text\n"a"b',
    'text\n1,2',
    'text\n\0',
  ])
    assert.throws(() => parseCsv(t, 1))
  assert.throws(() => decode(new ArrayBuffer(2049), 2048))
})
test('UTF-8, UTF-16 avec BOM et Windows-1252', () => {
  assert.equal(decode(new Uint8Array([0xe9]).buffer, 3), 'é')
  assert.equal(decode(new Uint8Array([255, 254, 233, 0]).buffer, 4), 'é')
  assert.equal(decode(new TextEncoder().encode('été').buffer, 6), 'été')
})
test('Protection contre les formules et les balises', () => {
  for (const x of ['=1', '\t=1', ' @SUM()', ' +1', '\r-1', '-1', '＋1', '\u200b=1'])
    assert.ok(csv([[x]]).includes('"\''))
  assert.equal(esc('<img onerror="x">'), '&lt;img onerror=&quot;x&quot;&gt;')
})
test('Les scores du top 3 ne sont pas renormalisés', () => {
  const html = result(fresh(), {
    category: 'A',
    version: 'demo',
    threshold: 0.6,
    score: 0.45,
    review: true,
    processing_ms: 1,
    top3: [0.45, 0.22, 0.11].map((score, i) => ({ category: String(i), score })),
  })
  assert.ok(html.includes(pct(0.45, 2)) && html.includes(pct(0.11, 2)))
  assert.ok(html.includes('Relecture humaine recommandée'))
})
test('Client simulé · clé seulement sur routes métier, oubli à la fermeture', async () => {
  const key = randomUUID(),
    seen = []
  const api = client(async (url, options) => {
    seen.push([url, options.headers['X-API-Key'] === key, options.method])
    return Response.json({})
  })
  await api.login(key)
  await api.call('health')
  await api.call('predict', { text: story })
  api.reset()
  await api.call('ask', { question: 'Une question ?' })
  assert.deepEqual(seen, [
    ['/api/v1/model/info', true, 'GET'],
    ['/api/v1/categories', true, 'GET'],
    ['/health', false, 'GET'],
    ['/api/v1/predict', true, 'POST'],
    ['/api/v1/ask', false, 'POST'],
  ])
  await assert.rejects(api.call('https://example.org'))
})
test('Client simulé · erreurs filtrées sans reprendre le contenu reçu', async () => {
  for (const status of [400, 401, 403, 413, 415, 422, 500, 503]) {
    const api = client(async () => Response.json({ detail: 'privé' }, { status }))
    await assert.rejects(api.call('predict'), (e) => e.status === status && !e.message.includes('privé'))
  }
})
test('Client simulé · délai et réseau', async () => {
  const timeout = client(
    (_, o) => new Promise((_, reject) => o.signal.addEventListener('abort', () => reject(Error()))),
    10,
  )
  await assert.rejects(timeout.call('ready'), /Délai/)
  await assert.rejects(
    client(async () => {
      throw Error()
    }).call('ready'),
    /inaccessible/,
  )
})
test('Client simulé · Retry-After bloque le même quota et laisse les autres libres', async () => {
  let calls = 0
  const api = client(async () =>
    ++calls === 1
      ? Response.json({}, { status: 429, headers: { 'Retry-After': '12' } })
      : Response.json({}),
  )
  await assert.rejects(api.call('model'), /Quota/)
  await assert.rejects(api.call('categories'), /Quota/)
  await api.call('batch')
  assert.equal(calls, 2)
})
test('Agrégats scientifiques cohérents avec les résultats gelés', () => {
  const s = JSON.parse(read('web/science.json')),
    p = JSON.parse(read('reports/phase3_results.json'))
  assert.equal(s.comparison.length, 6)
  assert.equal(s.classes.length, 8)
  assert.deepEqual(s.matrix, p.test.matrix)
  assert.equal(s.historical[1].f1_macro, p.test.f1_macro)
  assert.equal(s.thresholds.length, 6)
  assert.doesNotMatch(JSON.stringify(s), /joblib|sha256|\/Users\/|\.env/)
})
