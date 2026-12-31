// Les chaînes issues des formulaires, CSV et réponses passent par esc avant insertion.
export const esc = (value) =>
  String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;')
export const fmt = (n, d = 0) =>
  n.toLocaleString('fr-FR', { minimumFractionDigits: d, maximumFractionDigits: d })
export const pct = (x, d = 1) => fmt(x * 100, d) + ' %'
export const icon = (name, size = 18) =>
  `<svg class="icon" width="${size}" height="${size}" aria-hidden="true"><use href="/assets/icons.svg#${name}"/></svg>`
export const button = (act, label, glyph = '', cls = '', attr = '') =>
  `<button type="button" class="btn ${cls}" data-act="${act}" ${attr}>${glyph ? icon(glyph) : ''}${label}</button>`
export const tool = (act, label, glyph, attr = '') =>
  button(act, '', glyph, 'tool', `aria-label="${label}" title="${label}" ${attr}`)
export const link = (page, title, glyph, cls = '') =>
  `<a href="#${page}" class="btn ${cls}">${icon(glyph)}${title}</a>`
export const external = (url, label) =>
  `<a href="/${url}" target="_blank" rel="noopener">${label} ${icon('arrow-up-right', 15)}</a>`
export const heading = (title, subtitle, actions = '') =>
  `<div class="intro between"><div><h2>${title}</h2><p>${subtitle}</p></div><div class="actions">${actions}</div></div>`
export const badge = (review) =>
  `<span class="badge ${review ? 'warning' : 'ok'}">${icon(review ? 'user-round-check' : 'check', 15)}${review ? 'À relire' : 'Sans relecture'}</span>`
export const box = (name, tone = 'purple') => `<span class="box ${tone}">${icon(name, 21)}</span>`
export const error = (text) =>
  text ? `<p role="alert" class="alert">${icon('circle-alert')}${esc(text)}</p>` : ''
export const waiting = (text = 'Analyse en cours…') =>
  `<span role="status" class="inline">${icon('loader-circle')}${text}</span>`
export const empty = (glyph, title, text, action = '') =>
  `<div class="empty">${box(glyph)}<h3>${title}</h3><p>${text}</p>${action}</div>`
export const bar = (value, color = 'var(--primary)') =>
  `<span class="bar" aria-hidden="true"><i style="width:${100 * value}%;background:${color}"></i></span>`
export const colors = [
  '#655bf2',
  '#10af9f',
  '#5495ee',
  '#f5a445',
  '#c066db',
  '#e67585',
  '#8294b1',
  '#3588a5',
]
export const glyphs = [
  'banknote',
  'credit-card',
  'landmark',
  'folder-closed',
  'house',
  'graduation-cap',
  'hand-coins',
  'arrow-left-right',
]
export const pages = {
  tableau: ['Tableau de bord', 'layout-dashboard'],
  classification: ['Classification', 'scan-text'],
  lot: ['Classification par lot', 'layers'],
  assistant: ['Assistant documentaire', 'messages-square'],
  historique: ['Historique', 'history'],
  performances: ['Performances du modèle', 'chart-no-axes-combined'],
  parametres: ['Paramètres', 'settings-2'],
}
const brand = `<span class="brand"><img width="37" height="37" src="/assets/logo.svg" alt=""><span>Recla<b>ML</b></span></span>`
const themeButton = (dark) =>
  tool('theme', dark ? 'Passer au thème clair' : 'Passer au thème sombre', dark ? 'sun' : 'moon')
export function status(health, ready, compact = false) {
  return [
    [health, 'Serveur', 'en ligne'],
    [ready, 'Modèle', 'prêt'],
  ]
    .slice(0, compact ? 1 : 2)
    .map(
      ([up, label, ok]) =>
        `<span title="${label} ${up === false ? 'indisponible' : up ? ok : 'en attente'}" class="status ${up === false ? 'offline' : up ? 'online' : ''}"><span>${label} ${up === false ? 'indisponible' : up ? ok : 'en attente'}</span></span>`,
    )
    .join('')
}
export function login(dark) {
  return `<main class="login">
    <section class="hero">
      ${brand}
      <div class="promise"><h1>Chaque réclamation,<br><em>à sa juste place.</em></h1>
      <p>Classez les réclamations clients et consultez vos documents dans un seul espace intelligent.</p></div>
      <img class="routing" src="/assets/routing.svg" alt="">
      <div class="signature">EMSI Casablanca <span></span> Intelligence Artificielle &amp; Data</div>
    </section>
    <section class="gate">
      <div class="gate-top">${brand}<div class="inline"><div id="connection"></div>${themeButton(dark)}</div></div>
      <form id="login" autocomplete="off">
        <span class="keymark">${icon('key-round', 26)}</span>
        <h2>Connexion</h2><p>Entrez votre clé API pour accéder à votre espace de travail ReclaML.</p>
        <div class="between"><label for="key">Clé API</label>${button('help', 'Où trouver ma clé ?', '', 'link')}</div>
        <div class="password">${icon('lock-keyhole')}<input id="key" type="password" autocomplete="off" autocapitalize="none" spellcheck="false" placeholder="Collez votre clé API" required>${tool('reveal', 'Afficher la clé', 'eye')}</div>
        <div id="login-error"></div>
        <button class="btn primary wide" id="access">Se connecter ${icon('arrow-right')}</button>
        <div class="privacy">${icon('shield-check', 17)}Clé conservée en mémoire le temps de la session.</div>
      </form>
      <footer>${external('docs', 'Documentation API')}</footer>
    </section></main>`
}
export function shell(page, dark, collapsed) {
  const nav = Object.entries(pages)
    .map(
      ([id, [name, glyph]], i) => `${i === 5 ? '<small>Analyse &amp; réglages</small>' : ''}
    <a href="#${id}" title="${name}" aria-label="${name}" ${id === page ? 'aria-current="page"' : ''}>${icon(glyph, 19)}<span>${name}</span></a>`,
    )
    .join('')
  return `<div class="workspace ${collapsed ? 'mini' : ''}"><a class="skip" href="#content">Aller au contenu</a>
    <div class="veil" data-act="menu"></div>
    <aside id="sidebar"><div class="side-logo between">${brand}${tool('menu', 'Fermer le menu', 'x')}</div>
    <nav aria-label="Navigation principale"><small>Espace de travail</small>${nav}
    <small>Ressources</small>
    ${[
      ['openapi.json', 'Documentation API', 'book-open'],
      ['docs', 'Swagger', 'file-code-2'],
      ['redoc', 'ReDoc', 'book-text'],
    ]
      .map(
        ([url, label, g]) =>
          `<a href="/${url}" title="${label}" aria-label="${label}" target="_blank" rel="noopener">${icon(g, 19)}<span>${label}</span>${icon('arrow-up-right', 15)}</a>`,
      )
      .join('')}
    </nav><div class="session inline">${box('shield-check', 'mint')}<div><strong>Session locale</strong><small>Accès par clé API</small></div>${tool('logout', 'Déconnexion', 'log-out')}</div></aside>
    <div class="surface">
    <header class="between"><div class="inline">${tool('menu', 'Menu de navigation', 'panel-left', 'aria-controls="sidebar"')}<h1>${pages[page][0]}</h1></div>
    <div class="inline"><div id="connection"></div>${themeButton(dark)}${tool('settings', 'Paramètres de connexion', 'settings-2')}</div></header>
    <main id="content" tabindex="-1"></main></div></div>`
}
export function options(values, current) {
  return values
    .map(([v, l]) => `<option value="${esc(v)}" ${v === current ? 'selected' : ''}>${esc(l)}</option>`)
    .join('')
}
export function metrics(entries) {
  return `<div class="metrics ${entries.length === 5 ? 'session-metrics' : ''}" style="--n:${entries.length}">${entries.map(([glyph, tone, label, value]) => `<div class="card metric"><div class="inline">${box(glyph, tone)}${label}</div><strong>${value}</strong></div>`).join('')}</div>`
}
