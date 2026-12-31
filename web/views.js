import {
  esc,
  fmt,
  pct,
  icon,
  tool,
  button,
  link,
  heading,
  badge,
  box,
  error,
  waiting,
  empty,
  bar,
  colors,
  glyphs,
  external,
  options,
  metrics,
  status,
} from './ui.js'
import { examples, questions, stats, count, bytes, invalid } from './session.js'

const symbol = (s, label) => glyphs[s.categories.findIndex((c) => c.name === label)] || 'tags'
const color = (s, label) => colors[s.categories.findIndex((c) => c.name === label)] || colors[0]
const categories = (s) => s.categories.map((c) => [c.name, c.name])
const next = (page, title) =>
  `<a class="link inline" href="#${page}">${title} ${icon('arrow-right', 16)}</a>`
const date = (stamp) =>
  new Date(stamp).toLocaleString('fr-FR', {
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
const demo =
  '<a class="btn" download href="/assets/exemple.csv">' + icon('download') + 'Modèle CSV</a>'
const exportBtn = (items) =>
  button('export', 'Exporter en CSV', 'download', '', items.length ? '' : 'disabled')

function table(s, items, mode) {
  const batch = mode === 'lot',
    full = mode === 'historique'
  return `<div class="scroll" tabindex="0" role="region" aria-label="Classifications"><table class="records"><thead><tr><th>${batch ? 'Nº' : 'Date et heure'}</th><th>Réclamation</th><th>Catégorie</th><th>Score</th><th>Statut</th><th>Détails</th></tr></thead>
  <tbody>${items
    .map(
      (
        i,
      ) => `<tr><td>${batch ? 'Nº ' + i.line : date(i.time)}</td><td><span class="preview" lang="en">${esc(i.text)}</span></td>
  <td><span class="inline"><i class="dot" style="background:${color(s, i.category)}"></i>${esc(i.category)}</span></td><td><b>${pct(i.score, 2)}</b></td>
  <td>${badge(i.review)}</td><td>${tool('details', 'Voir les détails', 'eye', `data-id="${esc(i.id)}"`)}${full ? tool('remove', 'Supprimer cette entrée', 'trash-2', `data-id="${esc(i.id)}"`) : ''}</td></tr>`,
    )
    .join('')}</tbody></table></div>`
}
export function dashboard(s) {
  const m = s.model,
    n = s.history.length,
    { byCategory, bins, review, average, duration } = stats(s.history)
  const start = link('classification', 'Nouvelle classification', 'plus', 'primary')
  const values = [...byCategory].sort((a, b) => b[1] - a[1])
  return (
    heading(
      'Vue d’ensemble',
      'Activité de la session en cours',
      link('assistant', 'Assistant', 'messages-square') +
        link('lot', 'Importer un lot', 'upload') +
        start,
    ) +
    metrics([
      ['files', 'purple', 'Analysées', fmt(n)],
      ['user-round-check', 'amber', 'À relire', fmt(review)],
      ['target', 'mint', 'Score moyen', n ? pct(average) : '—'],
      ['timer', 'blue', 'Temps / requête', n ? fmt(duration, 2) + ' <small>ms</small>' : '—'],
      ['tags', 'rose', 'Catégories', byCategory.size + ' <small>/ 8</small>'],
    ]) +
    (n
      ? `<div class="split charts"><section class="card"><div class="between"><h3>Répartition par catégorie</h3><small>${n} au total</small></div>
    <div class="bars">${values.map(([label, v]) => `<div><span>${esc(label)}</span>${bar(v / n, color(s, label))}<b>${v}</b></div>`).join('')}</div></section>
    <section class="card"><h3>Relecture humaine</h3><div class="ring-wrap"><div class="ring" style="--part:${(review / n) * 100}%"><div><strong>${pct(review / n, 0)}</strong><small>À relire</small></div></div>
    <div class="legend"><span><i class="dot amber"></i>À relire <b>${review}</b></span><span><i class="dot mint"></i>Sans relecture <b>${n - review}</b></span></div></div></section></div>
    ${n >= 5 ? `<section class="card"><div class="between"><h3>Distribution des scores</h3><small>Nombre de récits · borne haute exclue sauf 100 %</small></div><div class="hist">${bins.map((v, i) => `<div><b>${v}</b>${bar(v / Math.max(...bins))}<small>${i * 20}–${20 + i * 20} %</small></div>`).join('')}</div></section>` : ''}
    <section class="card flush"><div class="between pad"><h3>Dernières classifications</h3>${next('historique', 'Tout voir')}</div>${table(s, s.history.slice(0, 5))}</section>`
      : `<section class="welcome card"><div><h2>Classez votre premier récit</h2><p>Les graphiques et les dernières classifications apparaîtront ici après votre première analyse.</p>${start}</div><img alt="" src="/assets/routing.svg"></section>`) +
    `<section class="card summary"><div class="between"><h3>Modèle actif</h3>${next('performances', 'Voir les performances')}</div>
    <div class="facts"><div><small>Algorithme · version</small><strong>${esc(m.algorithm)} <code>${esc(m.version)}</code></strong></div>
    <div><small>F1 macro historique</small><strong>${pct(m.historical_f1_macro, 2)}</strong></div><div><small>Accuracy historique</small><strong>${pct(m.historical_accuracy, 2)}</strong></div>
    <div><small>Seuil de relecture</small><strong>${pct(m.threshold, 0)}</strong></div></div></section>
    <p class="note">${icon('info', 16)}Les indicateurs suivent l’historique temporaire. Le temps moyen compte chaque requête une seule fois, même pour un lot.</p>`
  )
}
export function result(s, r) {
  return `<div class="result" role="status"><div class="between"><span class="eyebrow">Catégorie prédite</span>${badge(r.review)}</div>
    <div class="winner inline">${box(symbol(s, r.category))}<h2>${esc(r.category)}</h2><strong>${pct(r.score, 2)}</strong></div>
    <p>${esc(s.categories.find((c) => c.name === r.category)?.description || '')}</p>
    <div class="scores">${r.top3.map((c, i) => `<div><div class="between"><span>${esc(c.category)}</span><b>${pct(c.score, 2)}</b></div>${bar(c.score, ['var(--primary)', '#14b8a6', '#85a1eb'][i])}</div>`).join('')}</div>
    <div class="hint ${r.review ? 'warning' : ''}">${icon(r.review ? 'user-round-check' : 'info')}<span>${r.review ? '<b>Relecture humaine recommandée.</b> ' : ''}Scores indicatifs sur huit familles. Seuil de relecture de ${pct(r.threshold)}.</span></div>
    <details><summary>${fmt(r.processing_ms, 2)} ms · Modèle ${esc(r.version)}</summary><small>Identifiant de requête<br><code>${esc(r.request_id)}</code></small></details></div>`
}
export function classification(s) {
  const max = s.model.max_text,
    busy = s.busy.classification
  return (
    heading(
      'Classification individuelle',
      'Identifiez la famille de produit à partir du récit client.',
      link('lot', 'Classer un lot', 'layers'),
    ) +
    `
  <div class="split equal"><form autocomplete="off" id="classification" class="card compose">
    <div class="between"><h3><label for="input">Récit du client</label></h3><span class="badge neutral">${icon('globe', 15)}Anglais</span></div>
    <div class="between"><select id="sample" aria-label="Insérer un exemple" ${busy ? 'disabled' : ''}>${options([['', 'Insérer un exemple'], ...Object.keys(examples).map((k) => [k, k])], '')}</select>${button('clear', 'Effacer', 'trash-2', 'plain', busy ? 'disabled' : '')}</div>
    <textarea id="input" lang="en" spellcheck="false" placeholder="Describe the issue in English…" aria-describedby="counter" ${busy ? 'readonly' : ''}>${esc(s.text)}</textarea>
    <div class="between"><small>15 caractères minimum</small><small id="counter">${fmt(count(s.text))} / ${fmt(max)}</small></div>
    <div id="form-message">${error(s.errors.classification)}</div>
    <button class="btn primary wide" id="send" ${busy ? 'disabled' : ''}>${busy ? waiting() : icon('scan-text') + 'Classer la réclamation'}</button>
    <small class="note">${icon('shield-check', 16)}Utilisez un récit anonymisé, sans données personnelles.</small>
    </form>
    <section class="card outcome"><h3>Résultat de l’analyse</h3><div id="out" aria-live="polite">${busy ? waiting() : s.result ? result(s, s.result) : empty('scan-text', 'En attente de classification', 'Les trois catégories les plus probables et leurs scores indicatifs s’afficheront ici.')}</div></section></div>
    <section class="card"><h3>Familles de produits</h3><div class="families">${s.categories.map((c, i) => `<span class="inline">${icon(glyphs[i])}${esc(c.name)}</span>`).join('')}</div></section>`
  )
}
export function batch(s) {
  const m = s.model,
    n = s.rows.length,
    busy = s.busy.lot,
    off = busy ? 'disabled' : ''
  return (
    heading(
      'Classification par lot',
      `Jusqu’à ${m.max_batch} récits en anglais · ${fmt(m.max_text)} caractères par récit`,
      demo,
    ) +
    `
    <form autocomplete="off" id="lot" class="stack">
    <label class="drop" id="drop">${box('cloud-upload')}<strong>Glissez votre fichier CSV ici ou <span>parcourez vos fichiers</span></strong>
    <small>Colonne « text » · UTF-8, UTF-16 avec BOM ou Windows-1252 · ${fmt(m.max_body_bytes / 1024)} Kio maximum</small>
    <input type="file" accept=".csv,text/csv" id="file" aria-label="Importer un fichier CSV" ${off}></label>
    <section class="card"><div class="between"><h3>Aperçu <span class="badge neutral" id="lines">${n} / ${m.max_batch}</span></h3>${button('add', 'Ajouter un récit', 'plus', '', busy || n >= m.max_batch ? 'disabled' : '')}</div>
    <div class="rows">${s.rows.map((t, i) => `<div class="edit"><label for="row${i}">${i + 1}</label><div><textarea spellcheck="false" lang="en" aria-label="Récit ${i + 1}" id="row${i}" data-row="${i}" placeholder="Describe the issue in English…" ${off}>${esc(t)}</textarea><small class="bad">${invalid(t, m.max_text)}</small></div>${tool('drop-row', 'Retirer le récit ' + (i + 1), 'trash-2', `data-index="${i}" ${off}`)}</div>`).join('') || '<p>Importez un fichier ou ajoutez un premier récit manuellement.</p>'}</div>
    <div id="form-message">${error(s.errors.lot)}</div><div class="between"><small>Lot indivisible · <span id="size">${fmt(bytes({ texts: s.rows }))}</span> / ${fmt(m.max_body_bytes)} octets</small>
    <button class="btn primary" id="send" ${busy || !n ? 'disabled' : ''}>${busy ? waiting() : icon('layers') + 'Classer le lot'}</button></div></section></form>
    ${s.batch.length ? `<section class="card flush" id="batch-result" tabindex="-1"><div class="between pad"><h3>Résultats du lot</h3>${exportBtn(s.batch)}</div>${table(s, s.batch, 'lot')}</section>` : ''}`
  )
}
export function filtered(s) {
  const f = s.filter
  const a = s.history.filter(
    (r) =>
      (!f.category || r.category === f.category) &&
      (!f.status || f.status === String(r.review)) &&
      (r.text + ' ' + r.category).toLowerCase().includes(f.query.trim().toLowerCase()),
  )
  if (f.sort === 'old') a.sort((a, b) => a.time - b.time)
  if (f.sort === 'score') a.sort((a, b) => b.score - a.score)
  if (f.sort === 'low') a.sort((a, b) => a.score - b.score)
  return a
}
export function historyTable(s) {
  const items = filtered(s),
    pages = Math.max(1, Math.ceil(items.length / 10))
  const p = (s.filter.page = Math.min(pages - 1, s.filter.page))
  return (
    (items.length
      ? table(s, items.slice(p * 10, p * 10 + 10), 'historique')
      : empty(
          'history',
          'Aucun résultat',
          s.history.length
            ? 'Ajustez les filtres.'
            : 'Les classifications de cette session apparaîtront ici.',
        )) +
    `<div class="pad between"><small>${items.length} résultat(s) · Page ${p + 1} sur ${pages}</small><div>${tool('previous', 'Page précédente', 'chevron-left', p ? '' : 'disabled')}${tool('next', 'Page suivante', 'chevron-right', p + 1 < pages ? '' : 'disabled')}</div></div>`
  )
}
export function history(s) {
  const f = s.filter
  return (
    heading(
      'Historique de session',
      'Les récits disparaissent à la déconnexion ou au rechargement.',
      button('wipe', 'Tout effacer', 'trash-2', 'danger', s.history.length ? '' : 'disabled') +
        exportBtn(filtered(s)),
    ) +
    `<section class="card flush"><div class="filters pad"><label class="search">${icon('search')}<input aria-label="Rechercher" type="search" autocomplete="off" spellcheck="false" placeholder="Rechercher un récit…" data-filter="query" value="${esc(f.query)}"></label>
    <select aria-label="Catégorie" data-filter="category">${options([['', 'Toutes les catégories'], ...categories(s)], f.category)}</select>
    <select aria-label="Statut" data-filter="status">${options(
      [
        ['', 'Tous les statuts'],
        ['true', 'À relire'],
        ['false', 'Sans relecture'],
      ],
      f.status,
    )}</select>
    <select aria-label="Trier" data-filter="sort">${options(
      [
        ['recent', 'Plus récents'],
        ['old', 'Plus anciens'],
        ['score', 'Score décroissant'],
        ['low', 'Score croissant'],
      ],
      f.sort,
    )}</select></div>
    <div id="list">${historyTable(s)}</div></section>`
  )
}
const modes = {
  extrait: 'Extrait direct',
  rag: 'Réponse générée',
  abstention: 'Information introuvable',
}
export function assistantStatus(s) {
  const a = s.assistantStatus
  if (!a) return s.statusAt ? 'État local inconnu' : 'Vérification des modèles…'
  return (
    (a.generator
      ? 'LLM local disponible'
      : a.enabled
        ? 'LLM indisponible'
        : 'Génération désactivée') +
    ' · ' +
    (a.embeddings ? 'Embeddings actifs' : 'Recherche lexicale')
  )
}
export function assistant(s) {
  const entries = s.chats[s.chat],
    busy = s.busy.assistant,
    off = busy ? 'disabled' : ''
  return (
    heading(
      'Assistant documentaire',
      'FAQ et conditions de vente fictives de Noria Démo.',
      button('erase', 'Effacer', 'trash-2', '', busy || !entries.length ? 'disabled' : '') +
        button('new', 'Nouvelle conversation', 'plus', 'primary', off),
    ) +
    `<section class="card chat"><div class="between"><div class="inline">${box('messages-square')}<div><h3>Assistant ReclaML</h3><small id="rag-status" role="status">${assistantStatus(s)}</small></div></div>
    <div class="inline">${tool('rag-status', 'Actualiser la disponibilité', 'refresh-cw')}<select id="chat" aria-label="Conversation" ${off}>${options(
      s.chats.map((_, i) => [i, 'Conversation ' + (i + 1)]),
      s.chat,
    )}</select></div></div>
    <div id="thread" role="log" aria-label="Échanges" tabindex="0">
    ${
      entries.length
        ? entries
            .map(
              ({ question, answer: a }, i) => `<div class="user bubble">${esc(question)}</div>
    ${
      a
        ? `<div class="bot bubble"><div class="between"><b class="inline">${icon('messages-square')}ReclaML</b><span class="badge ${a.mode === 'abstention' ? 'warning' : 'neutral'}">${modes[a.mode]}</span>${tool('copy', 'Copier la réponse', 'copy', `data-index="${i}"`)}</div><p>${esc(a.answer)}</p>
    ${a.sources.length ? `<small>${a.mode === 'rag' ? 'Synthèse à vérifier dans les sources' : 'Texte original du document'} · ${a.method === 'semantic' ? 'Recherche sémantique' : a.method === 'hybrid' ? 'Recherche hybride' : 'Recherche lexicale'} · ${fmt(a.processing_ms / 1000, 2)} s</small>` : ''}
    ${a.sources.map((src) => `<details><summary>${icon('book-open', 16)} ${esc(src.document)} · ${esc(src.section)} — ${esc(src.title)}</summary><p>${esc(src.excerpt)}</p></details>`).join('')}</div>`
        : ''
    }`,
            )
            .join('')
        : `<div class="suggest"><h2>Que souhaitez-vous savoir ?</h2><p>Choisissez une question ou rédigez la vôtre.</p>
    ${questions.map((q, i) => button('suggest', q + icon('arrow-up-right', 16), '', '', `data-index="${i}"`)).join('')}</div>`
    }
    ${busy ? waiting('<span id="rag-progress">' + (s.stage === 'generation' ? 'Génération locale et contrôle des sources…' : 'Recherche documentaire…') + '</span>') : ''}</div>
    <form autocomplete="off" id="assistant"><div id="form-message">${error(s.errors.assistant)}</div><div class="inline"><textarea spellcheck="false" id="question" aria-label="Question" placeholder="Posez une question en français…" rows="2" ${off}>${esc(s.question)}</textarea>
    <button class="btn primary" aria-label="Envoyer" ${off}>${icon('send-horizontal', 21)}</button></div>
    <div class="between"><small>Échanges temporaires. Chaque question est traitée indépendamment.</small><small id="counter">${count(s.question)} / 500</small></div></form></section>`
  )
}
export function settings(s, theme, health, ready) {
  const m = s.model
  const quotas = s.spec?.info.description.match(/Sur 60 secondes[^.]+\./)?.[0]
  return (
    heading('Paramètres', 'Gérez votre accès local et vos préférences d’affichage.') +
    `<div class="split equal"><section class="card"><h3 class="inline">${box('key-round')}Connexion API</h3>
    <div class="state">${status(health, ready)}</div>
    <p>Accès par clé privée. Un changement de clé ou une déconnexion met fin à la session.</p>
    <div class="actions">${button('probe', 'Tester la connexion', 'refresh-cw', 'primary', s.busy.probe ? 'disabled' : '')}${button('change', 'Changer la clé', 'key-round')}${button('logout', 'Déconnexion', 'log-out', 'danger')}</div>${error(s.errors.probe)}</section>
    <section class="card"><h3 class="inline">${box('sun-moon', 'mint')}Apparence</h3><p>Seul le choix du thème est enregistré sur cet appareil.</p>
    <div class="themes">${[
      ['light', 'Clair', 'sun'],
      ['dark', 'Sombre', 'moon'],
      ['auto', 'Système', 'monitor'],
    ]
      .map(([key, label, ic]) =>
        button('appearance', label, ic, '', `aria-pressed="${theme === key}" data-key="${key}"`),
      )
      .join('')}</div></section></div>
    <section class="card"><h3>Informations techniques</h3><div class="facts">
    <div><small>Application</small><strong>ReclaML · API ${esc(s.spec?.info.version || 'v1')}</strong></div>
    <div><small>Modèle</small><strong>${esc(m.algorithm)}</strong></div>
    <div><small>Limites des récits</small><strong>${fmt(m.max_text)} car. · ${m.max_batch} par lot</strong></div>
    <div><small>Corps HTTP</small><strong>${m.max_body_bytes / 1024} Kio</strong></div></div>
    <p>${esc(quotas || 'Consultez le contrat de l’API pour connaître les quotas.')} Questions de 5 à 500 caractères.</p>
    <div class="actions">${external('docs', 'Swagger')}${external('redoc', 'ReDoc')}${external('openapi.json', 'Contrat OpenAPI')}</div></section>`
  )
}
