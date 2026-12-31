// Lecture bornée, séparateur détecté sur l'en-tête. Les retours à la ligne
// entre guillemets font partie du champ. Une anomalie invalide tout l'import.
export function decode(buffer, limit) {
  if (buffer.byteLength > limit) throw Error('Fichier trop volumineux.')
  const [a, b] = new Uint8Array(buffer)
  const enc = a === 255 && b === 254 ? 'utf-16le' : a === 254 && b === 255 ? 'utf-16be' : 'utf-8'
  try {
    return new TextDecoder(enc, { fatal: true }).decode(buffer)
  } catch {
    if (enc !== 'utf-8' || (a === 239 && b === 187)) throw Error('Encodage incorrect.')
    return new TextDecoder('windows-1252').decode(buffer)
  }
}
export function parseCsv(input, limit) {
  const text = input.replace(/^\uFEFF/, '').replace(/\r\n?/g, '\n')
  if (!text.trim()) throw Error('Fichier vide.')
  if (text.includes('\0')) throw Error('Fichier illisible. Sélectionnez un CSV texte.')
  const result = []
  let separator,
    columns,
    index,
    row = [],
    field = '',
    quoted = false,
    ended = false
  function finish() {
    row.push(field)
    ended = false
    field = ''
    if (row.length > 128) throw Error('Plus de 128 colonnes.')
  }
  function line() {
    finish()
    if (!columns) {
      columns = row.map((c) => c.trim().toLowerCase())
      const hits = columns.filter((c) => ['text', 'consumer complaint narrative'].includes(c))
      if (hits.length !== 1)
        throw Error('Une seule colonne « text » ou « Consumer complaint narrative » est requise.')
      index = columns.indexOf(hits[0])
      separator ||= ','
    } else {
      if (row.length !== columns.length)
        throw Error(`Nombre de champs incorrect au récit ${result.length + 1}.`)
      result.push(row[index])
      if (result.length > limit) throw Error(`Maximum ${limit} récits. Divisez le fichier.`)
    }
    row = []
  }
  for (let i = 0; i < text.length; i++) {
    const ch = text[i]
    if (quoted) {
      if (ch !== '"') field += ch
      else if (text[i + 1] === '"') {
        field += '"'
        i++
      } else {
        quoted = false
        ended = true
      }
      continue
    }
    if (!separator && ',;\t'.includes(ch)) separator = ch
    if (ch === separator) finish()
    else if (ch === '\n') line()
    else if (ended || (ch === '"' && field)) throw Error('Guillemets CSV mal placés.')
    else if (ch === '"') quoted = true
    else field += ch
  }
  if (quoted) throw Error('Champ CSV non fermé.')
  if (field || row.length || ended) line()
  if (!result.length) throw Error('Aucun récit après l’en-tête.')
  return result
}
export function csv(rows) {
  function cell(value) {
    const s = String(value)
    const safe = /^[\s\p{Cf}\p{Cc}]*[=+\-@＝＋－＠]|^[\t\r\n]/u.test(s) ? "'" + s : s
    return '"' + safe.replaceAll('"', '""') + '"'
  }
  return '\uFEFF' + rows.map((row) => row.map(cell).join(',')).join('\r\n') + '\r\n'
}
export function download(items) {
  const content = csv([
    ['ligne', 'date_utc', 'text', 'catégorie', 'score', 'relecture', 'seuil', 'version', 'requête'],
    ...items.map((r) => [
      r.line,
      new Date(r.time).toISOString(),
      r.text,
      r.category,
      r.score,
      r.review ? 'oui' : 'non',
      r.threshold,
      r.version,
      r.request_id,
    ]),
  ])
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([content], { type: 'text/csv;charset=utf-8' }))
  a.download = 'reclaml-resultats.csv'
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}
