export function fresh() {
  return {
    model: null,
    categories: [],
    history: [],
    result: null,
    text: '',
    rows: [],
    batch: [],
    chats: [[]],
    chat: 0,
    question: '',
    filter: { query: '', category: '', status: '', sort: 'recent', page: 0 },
    busy: {},
    errors: {},
    science: null,
    spec: null,
  }
}
export const count = (s) => [...s].length
export const bytes = (body) => new TextEncoder().encode(JSON.stringify(body)).length
export function invalid(text, limit) {
  if (count(text.trim()) > limit) return 'Limite de ' + limit + ' caractères dépassée.'
  if (count(text.trim()) < 15) return 'Saisissez au moins 15 caractères.'
  const words =
    text
      .toLowerCase()
      .replace(/https?:\/\/\S+|(?<!\S)\S+@\S+/g, ' ')
      .match(/[a-z]{2,}/g) || []
  if (words.filter((w) => !/^x+$/.test(w)).join(' ').length < 15)
    return 'Récit trop court après nettoyage.'
  return ''
}
export function checkBatch(rows, model) {
  if (!rows.length || rows.length > model.max_batch)
    return `Le lot doit contenir de 1 à ${model.max_batch} récits.`
  if (bytes({ texts: rows }) > model.max_body_bytes) return 'Corps HTTP trop volumineux. Réduisez le lot.'
  const i = rows.findIndex((t) => invalid(t, model.max_text))
  return i < 0 ? '' : `Ligne ${i + 1} · ${invalid(rows[i], model.max_text)}`
}
export function record(session, texts, response) {
  const time = Date.now()
  const results = response.results || [response]
  if (results.length !== texts.length) throw new Error('Lot incomplet.')
  const items = results.map((p, i) => ({
    ...p,
    text: texts[i],
    time,
    line: i + 1,
    id: response.request_id + '-' + i,
    request_id: response.request_id,
    processing_ms: response.processing_ms,
  }))
  session.history = [...items, ...session.history.filter((h) => h.request_id !== response.request_id)]
  return items
}
export function stats(items) {
  const byCategory = new Map(),
    durations = new Map(),
    bins = [0, 0, 0, 0, 0]
  let total = 0,
    review = 0
  for (const item of items) {
    byCategory.set(item.category, 1 + (byCategory.get(item.category) || 0))
    durations.set(item.request_id, item.processing_ms)
    bins[Math.min(4, Math.floor(item.score * 5))]++
    total += item.score
    review += Number(item.review)
  }
  return {
    byCategory,
    bins,
    review,
    average: items.length ? total / items.length : null,
    duration: durations.size ? [...durations.values()].reduce((a, b) => a + b, 0) / durations.size : null,
  }
}
export const examples = {
  'Prêt immobilier':
    'My mortgage lender charged me twice for my monthly mortgage payment. I asked for a refund, but the extra payment is still missing from my account.',
  'Carte bancaire':
    'I found a duplicate purchase on my credit card statement. The credit card issuer has refused to reverse the second charge.',
  'Compte bancaire':
    'My checking account was closed without notice and the bank has not returned the balance of my savings account.',
  'Dossier de crédit':
    'My credit report contains an account that does not belong to me. The credit bureau has not corrected my credit file.',
  'Prêt étudiant':
    'My student loan servicer has not updated my income based repayment plan for my federal student loans.',
  Recouvrement:
    'A debt collector keeps calling me about a debt I do not owe. The collection agency refuses to provide verification of the debt.',
  'Transfert et monnaie virtuelle':
    'I sent an international money transfer through a mobile app. The recipient has not received the wire transfer or any refund.',
  'Autres prêts':
    'I paid off my auto loan last month, but the car lender still has not released the title to my vehicle.',
}
export const questions = [
  'Comment déposer une réclamation ?',
  'Comment suivre mon dossier ?',
  'Quel est le délai de remboursement ?',
  'Comment résilier mon abonnement ?',
  'Comment contester un paiement en double ?',
]
