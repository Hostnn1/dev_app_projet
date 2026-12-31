// Réseau simulé pour éprouver le client. Chrome vérifie le serveur réel séparément.
import test from 'node:test'
import assert from 'node:assert/strict'
import { client, readEvents } from '../web/api.js'

function stream(text) {
  const bytes = new TextEncoder().encode(text)
  return new ReadableStream({
    start(controller) {
      for (const byte of bytes) controller.enqueue(Uint8Array.of(byte))
      controller.close()
    },
  })
}

test('Les événements et caractères UTF-8 fragmentés sont réassemblés', async () => {
  const steps = []
  const text =
    '{"stage":"search"}\n{"stage":"generation"}\n{"stage":"result","data":{"answer":"écrit"}}\n'
  const result = await readEvents(stream(text), (stage) => steps.push(stage))
  assert.deepEqual(steps, ['search', 'generation'])
  assert.equal(result.answer, 'écrit')
})

test('Un flux incomplet ne devient jamais une réponse', async () => {
  await assert.rejects(
    readEvents(stream('{"stage":"search"}\n{"sta'), () => {}),
    { status: 502 },
  )
})

test('Seule la question est envoyée à la route documentaire', async () => {
  const api = client(async (path, options) => {
    assert.equal(path, '/api/v1/ask')
    assert.deepEqual(JSON.parse(options.body), { question: 'Une question ?' })
    assert.equal(options.headers.Accept, 'application/x-ndjson')
    assert.equal(options.mode, 'same-origin')
    return new Response(stream('{"stage":"result","data":{"mode":"extrait"}}\n'), {
      headers: { 'Content-Type': 'application/x-ndjson' },
    })
  })
  assert.equal((await api.ask('Une question ?', () => {}, 65)).mode, 'extrait')
})

test('Le délai spécifique expire et interrompt la requête', async () => {
  const api = client(
    (_, { signal }) =>
      new Promise((resolve, reject) => {
        signal.addEventListener('abort', () => reject(new Error()))
      }),
    20000,
  )
  await assert.rejects(
    api.ask('Question ?', () => {}, 0.01),
    /Délai dépassé/,
  )
})

test('Le quota des métadonnées est partagé avec la disponibilité documentaire', async () => {
  let calls = 0
  const api = client(async () => {
    calls++
    return new Response('', { status: 429, headers: { 'Retry-After': '10' } })
  })
  await assert.rejects(api.call('assistantStatus'), { status: 429 })
  await assert.rejects(api.call('categories'), { status: 429 })
  assert.equal(calls, 1)
})
