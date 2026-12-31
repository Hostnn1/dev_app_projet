// Une liste fermée de chemins locaux. Aucune clé dans le DOM après connexion.
const paths = {
  health: '/health',
  ready: '/ready',
  model: '/api/v1/model/info',
  categories: '/api/v1/categories',
  predict: '/api/v1/predict',
  batch: '/api/v1/predict/batch',
  ask: '/api/v1/ask',
  assistantStatus: '/api/v1/assistant/status',
  spec: '/openapi.json',
  science: '/assets/science.json',
}
const protectedRoutes = new Set([
  'model',
  'categories',
  'predict',
  'batch',
  'ask',
  'assistantStatus',
])
const errors = {
  400: 'La requête est incorrecte.',
  401: 'Clé API refusée. Vérifiez la clé du serveur local.',
  403: 'Accès refusé. Ouvrez l’application depuis le serveur local.',
  404: 'Ressource indisponible.',
  413: 'Corps trop volumineux. Réduisez le contenu.',
  415: 'Format non pris en charge.',
  422: 'Données invalides. Vérifiez le texte et sa longueur.',
  500: 'Erreur interne du serveur. Réessayez plus tard.',
  503: 'Modèle indisponible. Vérifiez le serveur.',
}
export class ApiError extends Error {
  constructor(status, message) {
    super(message)
    this.status = status
  }
}
export function client(transport = fetch, timeout = 20000) {
  let token = '',
    controller = new AbortController()
  const retry = new Map()
  function reset() {
    controller.abort()
    controller = new AbortController()
    token = ''
  }
  async function call(name, body, key = token, progress, limit) {
    if (!Object.hasOwn(paths, name)) throw new Error('Route inconnue')
    const group = ['categories', 'assistantStatus'].includes(name) ? 'model' : name
    const remaining = () => Math.ceil((retry.get(group) - Date.now()) / 1000)
    const wait = () => new ApiError(429, `Quota atteint. Réessayez dans ${remaining()} s.`)
    if (remaining() > 0) throw wait()
    const headers = {}
    if (protectedRoutes.has(name)) headers['X-API-Key'] = key
    if (body) headers['Content-Type'] = 'application/json'
    if (progress) headers.Accept = 'application/x-ndjson'
    const current = controller,
      request = new AbortController()
    const abort = () => request.abort()
    current.signal.addEventListener('abort', abort)
    const timer = setTimeout(abort, name === 'ask' ? limit || 130000 : timeout)
    try {
      const response = await transport(paths[name], {
        method: body ? 'POST' : 'GET',
        headers,
        signal: request.signal,
        redirect: 'error',
        mode: 'same-origin',
        cache: 'no-store',
        body: JSON.stringify(body),
      })
      if (response.status === 429) {
        retry.set(group, Date.now() + (Number(response.headers.get('Retry-After')) || 60) * 1000)
        throw wait()
      }
      if (
        response.ok &&
        progress &&
        response.headers.get('Content-Type')?.startsWith('application/x-ndjson')
      ) {
        return await readEvents(response.body, progress)
      }
      const data = await response.json().catch(() => null)
      if (!response.ok)
        throw new ApiError(
          response.status,
          data?.code === 'unusable_text'
            ? 'Récit inexploitable. Ajoutez des précisions en anglais à chaque texte.'
            : errors[response.status] || 'Service indisponible.',
        )
      if (!data) throw new ApiError(502, 'Réponse du serveur illisible.')
      return data
    } catch (error) {
      if (error instanceof ApiError) throw error
      throw new ApiError(
        0,
        request.signal.aborted
          ? 'Délai dépassé. Vérifiez la connexion.'
          : 'Serveur inaccessible. Vérifiez la connexion locale.',
      )
    } finally {
      clearTimeout(timer)
      current.signal.removeEventListener('abort', abort)
    }
  }
  async function login(key) {
    const current = controller
    if (!/^[\x21-\x7e]+$/.test(key)) throw new ApiError(401, errors[401])
    const model = await call('model', undefined, key)
    const categories = await call('categories', undefined, key)
    if (controller !== current) throw new Error('Session terminée.')
    token = key
    return { model, categories }
  }
  function ask(question, progress, seconds) {
    return call('ask', { question }, token, progress, seconds * 1000)
  }
  return { login, call, reset, ask }
}

// Une ligne NDJSON peut être répartie sur plusieurs paquets réseau.
export async function readEvents(body, progress) {
  const reader = body.pipeThrough(new TextDecoderStream()).getReader()
  let pending = '',
    result
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    const lines = (pending + value).split('\n')
    pending = lines.pop()
    for (const line of lines) {
      const event = JSON.parse(line)
      if (event.stage === 'result') result = event.data
      else if (['search', 'generation'].includes(event.stage)) progress(event.stage)
    }
  }
  if (!result || pending.trim()) throw new ApiError(502, 'Réponse interrompue. Réessayez.')
  return result
}
