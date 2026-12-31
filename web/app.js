import { client } from './api.js'
import { fresh, examples, questions, invalid, checkBatch, record, count, bytes } from './session.js'
import { decode, parseCsv, download } from './csv.js'
import { pages, login, shell, status, esc, tool, button, icon, fmt, error, waiting } from './ui.js'
import {
  dashboard,
  classification,
  result,
  batch,
  assistant,
  assistantStatus,
  history,
  historyTable,
  filtered,
  settings,
} from './views.js'
import { performance as science } from './science.js'

const $ = (selector) => document.querySelector(selector)
const root = $('#root'),
  dialog = $('#dialog'),
  notice = $('#notice'),
  api = client()
const views = {
  tableau: dashboard,
  classification,
  lot: batch,
  assistant,
  historique: history,
  performances: science,
  parametres: settings,
}
const system = matchMedia('(prefers-color-scheme: dark)'),
  mobile = matchMedia('(max-width: 880px)')
let theme = 'auto',
  page = 'tableau',
  s = fresh(),
  collapsed = matchMedia('(max-width: 1120px)').matches
let health, ready, timer, accept, probePromise
try {
  theme = localStorage.getItem('theme') || theme
} catch {}
function dark() {
  return theme === 'dark' || (theme === 'auto' && system.matches)
}
function paint() {
  document.documentElement.dataset.theme = dark() ? 'dark' : 'light'
}
function toast(text) {
  clearTimeout(timer)
  notice.textContent = text
  timer = setTimeout(() => {
    notice.textContent = ''
  }, 3600)
}
function modal(title, body, action, label = 'Confirmer') {
  accept = action
  dialog.innerHTML = `<div class="between"><h2 id="dialog-title">${title}</h2>${tool('close', 'Fermer', 'x')}</div>${body}${action ? '<div class="actions">' + button('close', 'Annuler') + button('confirm', label, '', 'primary') + '</div>' : ''}`
  dialog.showModal()
}
function close() {
  dialog.close()
  dialog.replaceChildren()
  accept = null
}
dialog.addEventListener('cancel', close)
function connection() {
  if ($('#connection')) $('#connection').innerHTML = status(health, ready, !s.model)
}
function probe() {
  if (probePromise) return probePromise
  const session = s
  probePromise = Promise.allSettled([api.call('health'), api.call('ready')]).then(([a, b]) => {
    if (s !== session) return
    health = a.value?.status === 'ok'
    ready = b.value?.status === 'ready'
    connection()
    probePromise = null
    if (ready && s.model && b.value.version !== s.model.version)
      logout('Le modèle a changé. Reconnectez-vous.')
  })
  return probePromise
}
function logout(message = 'Session fermée.') {
  api.reset()
  close()
  probePromise = null
  s = fresh()
  window.history.replaceState(null, '', '/')
  render()
  toast(message)
  probe()
}
function route() {
  const id = location.hash.slice(1)
  page = Object.hasOwn(views, id) ? id : 'tableau'
}
function render() {
  paint()
  route()
  document.title = (s.model ? pages[page][0] : 'Connexion') + ' · ReclaML'
  root.innerHTML = s.model ? shell(page, dark(), collapsed) : login(dark())
  connection()
  if (s.model) {
    draw()
    $('#content').focus({ preventScroll: true })
    const toggle = $('header [data-act="menu"]')
    toggle.setAttribute('aria-expanded', String(!mobile.matches && !collapsed))
  }
}
function draw() {
  if (!s.model) return
  $('#content').innerHTML = views[page](s, theme, health, ready)
  if (page === 'assistant') refreshAssistant()
  if (page === 'assistant' && s.chats[s.chat].length)
    $('#thread').scrollTop = $('#thread').scrollHeight
  if (page === 'performances' && !s.science && !s.busy.science && !s.errors.science) {
    run('science', async (state) => {
      state.science = await api.call('science')
    })
  }
  if (page === 'classification') counter(s.text, s.model.max_text)
}
async function refreshAssistant(force = false) {
  const state = s
  if (state.busy.status || (!force && Date.now() - state.statusAt < 30000)) return
  state.busy.status = true
  try {
    state.assistantStatus = await api.call('assistantStatus')
  } catch {
    state.assistantStatus = null
  } finally {
    state.busy.status = false
    state.statusAt = Date.now()
    if (state === s && page === 'assistant' && s.model) {
      const target = $('#rag-status')
      if (target) target.textContent = assistantStatus(state)
    }
  }
}
function changeTheme(value) {
  theme = value
  try {
    localStorage.setItem('theme', theme)
  } catch {}
  paint()
  const btn = $('[data-act="theme"]')
  btn.innerHTML = icon(dark() ? 'sun' : 'moon')
  btn.title = dark() ? 'Passer au thème clair' : 'Passer au thème sombre'
  btn.setAttribute('aria-label', btn.title)
  if (page === 'parametres') draw()
}
system.addEventListener('change', () => changeTheme(theme))
window.addEventListener('hashchange', () => {
  close()
  render()
  window.scrollTo(0, 0)
})
window.addEventListener('pagehide', () => {
  api.reset()
  s = fresh()
  close()
  root.replaceChildren()
  notice.textContent = ''
})
window.addEventListener('pageshow', (e) => {
  if (e.persisted) logout()
})
mobile.addEventListener('change', () => {
  if (!s.model) return
  // Conserver les sources dépliées, la sélection et le focus au redimensionnement.
  $('.workspace').classList.remove('open')
  $('.surface').inert = false
  $('header [data-act="menu"]').setAttribute('aria-expanded', String(!mobile.matches && !collapsed))
})
document.addEventListener('visibilitychange', () => {
  if (!document.hidden && s.model) probe()
})

async function enter() {
  if (s.busy.login) return
  const session = s
  s.busy.login = true
  const key = $('#key'),
    access = $('#access')
  key.disabled = access.disabled = true
  access.innerHTML = waiting('Connexion…')
  $('#login-error').replaceChildren()
  try {
    const connected = await api.login(key.value.trim())
    if (s !== session) return
    key.value = ''
    Object.assign(s, connected)
    health = ready = true
    render()
    api
      .call('spec')
      .then((spec) => {
        if (session !== s) return
        s.spec = spec
        if (page === 'parametres') draw()
      })
      .catch(() => {})
  } catch (e) {
    if (s !== session) return
    key.disabled = access.disabled = false
    access.innerHTML = 'Se connecter ' + icon('arrow-right')
    key.value = ''
    key.focus()
    $('#login-error').innerHTML = error(e.message)
    probe()
  } finally {
    session.busy.login = false
  }
}

// Une requête par outil à la fois. Une ancienne session ne peut pas
// repeupler l’interface après une déconnexion.
async function run(name, task) {
  if (s.busy[name]) return
  const session = s,
    origin = page
  s.busy[name] = true
  s.errors[name] = ''
  draw()
  try {
    await task(session)
  } catch (e) {
    if (s !== session) return
    if (e.status === 401) {
      logout(e.message)
      return
    }
    if (e.status === 503 || e.status === 0) probe()
    s.errors[name] = e.message
  } finally {
    session.busy[name] = false
    if (session === s) {
      if (page === origin) {
        draw()
        if (name === 'assistant') $('#question').focus({ preventScroll: true })
        if (name === 'classification' && mobile.matches && s.result)
          $('#out').scrollIntoView({ block: 'center' })
        if (name === 'lot' && s.batch.length && !s.errors.lot) {
          $('#batch-result').focus()
          $('#batch-result').scrollIntoView({ block: 'start' })
        }
        if (s.errors[name]) $('[role="alert"]')?.scrollIntoView({ block: 'nearest' })
      } else {
        if (['tableau', 'historique', 'performances'].includes(page)) draw()
        toast(s.errors[name] || 'Traitement terminé.')
      }
    }
  }
}
function checkVersion(state, data) {
  if (state === s && data.version !== s.model.version) {
    logout('Version du modèle modifiée. Reconnectez-vous.')
    throw Error()
  }
}
function issue(message) {
  s.errors[page] = message
  $('#form-message').innerHTML = error(message)
}
document.addEventListener('submit', (event) => {
  event.preventDefault()
  const id = event.target.id
  if (id === 'login') return enter()
  if (s.busy[id]) return
  if (id === 'classification') {
    const text = s.text.trim(),
      reason = invalid(text, s.model.max_text)
    if (reason) return issue(reason)
    // Même un aller-retour HTTP très rapide peut finir entre deux clics.
    if (s.result?.text === text && Date.now() - s.result.time < 500) return
    s.result = null
    run(id, async (state) => {
      const data = await api.call('predict', { text })
      checkVersion(state, data)
      state.result = record(state, [text], data)[0]
    })
  }
  if (id === 'lot') {
    const texts = s.rows.map((x) => x.trim()),
      reason = checkBatch(texts, s.model)
    if (reason) return issue(reason)
    if (
      s.batch.length === texts.length &&
      Date.now() - s.batch[0].time < 500 &&
      s.batch.every((item, i) => item.text === texts[i])
    )
      return
    s.batch = []
    run(id, async (state) => {
      const data = await api.call('batch', { texts })
      checkVersion(state, data)
      state.batch = record(state, texts, data)
    })
  }
  if (id === 'assistant') {
    const question = s.question.trim()
    if (count(question) < 5 || count(question) > 500)
      return issue('La question doit contenir de 5 à 500 caractères.')
    const thread = s.chats[s.chat],
      entry = { question }
    s.stage = 'search'
    thread.push(entry)
    s.question = ''
    run(id, async (state) => {
      try {
        entry.answer = await api.ask(
          question,
          (stage) => {
            state.stage = stage
            if (s === state && page === 'assistant') {
              const target = $('#rag-progress')
              if (target)
                target.textContent =
                  stage === 'search'
                    ? 'Recherche documentaire…'
                    : 'Génération locale et contrôle des sources…'
            }
          },
          state.assistantStatus?.timeout_s,
        )
        if (s === state && entry.answer.fallback) refreshAssistant(true)
      } catch (e) {
        thread.pop()
        state.question = question
        throw e
      }
    })
  }
})

function counter(text, limit) {
  $('#counter').textContent = fmt(count(text)) + ' / ' + fmt(limit)
  $('#counter').classList.toggle('bad', count(text.trim()) > limit)
}
function refreshTable() {
  $('#list').innerHTML = historyTable(s)
  $('[data-act="export"]').disabled = !filtered(s).length
}
document.addEventListener('input', ({ target: t }) => {
  if (t.id === 'input') {
    s.text = t.value
    counter(t.value, s.model.max_text)
    if (s.result) {
      s.result = null
      $('#out').textContent = 'Récit modifié. Relancez la classification.'
    }
    issue('')
  }
  if (t.id === 'question') {
    s.question = t.value
    counter(t.value, 500)
    issue('')
  }
  if (t.dataset.row !== undefined) {
    s.rows[t.dataset.row] = t.value
    t.nextElementSibling.textContent = invalid(t.value, s.model.max_text)
    $('#size').textContent = fmt(bytes({ texts: s.rows }))
    s.batch = []
    $('#batch-result')?.remove()
    issue('')
  }
  if (t.dataset.filter) {
    s.filter[t.dataset.filter] = t.value
    s.filter.page = 0
    refreshTable()
  }
})
function rows(values) {
  s.rows = values
  s.batch = []
  s.errors.lot = ''
  draw()
}
function loadFile(files) {
  if (s.busy.lot) return
  if (files.length !== 1 || !files[0].name.toLowerCase().endsWith('.csv'))
    return issue('Sélectionnez un seul fichier CSV.')
  const file = files[0],
    state = s
  if (file.size > s.model.max_body_bytes) return issue('Fichier trop volumineux.')
  const read = () =>
    run('lot', async (current) => {
      let buffer
      try {
        buffer = await file.arrayBuffer()
      } catch {
        throw Error('Impossible de lire le fichier CSV.')
      }
      const data = decode(buffer, current.model.max_body_bytes)
      const values = parseCsv(data, current.model.max_batch)
      current.rows = values
      current.batch = []
    })
  if (state.rows.some((t) => t.trim()))
    modal(
      'Remplacer le lot ?',
      '<p>Les lignes actuelles seront remplacées après lecture du fichier.</p>',
      read,
      'Importer',
    )
  else read()
}
document.addEventListener('change', ({ target: t }) => {
  if (t.id === 'sample' && Object.hasOwn(examples, t.value)) {
    s.result = null
    s.text = examples[t.value]
    s.errors.classification = ''
    draw()
    $('#input').focus()
  }
  if (t.id === 'file' && t.files.length) {
    const files = [...t.files]
    t.value = ''
    loadFile(files)
  }
  if (t.id === 'chat') {
    s.chat = Number(t.value)
    s.question = ''
    s.errors.assistant = ''
    draw()
  }
})
for (const name of ['dragover', 'dragleave', 'drop'])
  document.addEventListener(name, (event) => {
    event.preventDefault()
    const zone = event.target.closest('#drop')
    if (!zone) return
    zone.classList.toggle('hover', name === 'dragover')
    if (name === 'drop') loadFile(event.dataTransfer.files)
  })
function menu() {
  const frame = $('.workspace'),
    toggle = $('header [data-act="menu"]')
  if (mobile.matches) {
    const open = frame.classList.toggle('open')
    $('.surface').inert = open
    toggle.setAttribute('aria-expanded', String(open))
    if (open) $('#sidebar button').focus()
    else toggle.focus()
  } else {
    collapsed = frame.classList.toggle('mini')
    toggle.setAttribute('aria-expanded', String(!collapsed))
  }
}
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && !dialog.open && $('.open')) menu()
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && e.target.id === 'question') {
    e.preventDefault()
    $('#assistant').requestSubmit()
  }
})
function remove(ids) {
  s.history = s.history.filter((i) => !ids.has(i.id))
  if (ids.has(s.result?.id)) {
    s.text = ''
    s.result = null
  }
  if (s.batch.some((i) => ids.has(i.id))) {
    s.rows = s.batch.filter((i) => !ids.has(i.id)).map((i) => i.text)
    s.batch = s.batch.filter((i) => !ids.has(i.id))
  }
  draw()
}
document.addEventListener('click', async (event) => {
  const t = event.target.closest('[data-act]'),
    a = event.target.closest('a')
  if (a?.matches('.skip')) {
    event.preventDefault()
    $('#content').focus()
    return
  }
  if (a?.closest('nav') && $('.open')) menu()
  if (!t) return
  const { act, index, id, key } = t.dataset
  switch (act) {
    case 'menu':
      menu()
      break
    case 'settings':
      location.hash = 'parametres'
      break
    case 'theme':
      changeTheme(dark() ? 'light' : 'dark')
      break
    case 'appearance':
      changeTheme(key)
      break
    case 'confirm': {
      const fn = accept
      close()
      fn?.()
      break
    }
    case 'close':
      close()
      break
    case 'help':
      modal(
        'Où trouver ma clé ?',
        `<p>Sur le Mac du projet, lancez <code>bash scripts/start.sh</code>. Par défaut, le serveur copie la clé locale dans le presse-papiers. Collez-la dans le champ avec ⌘ + V.</p><p>Sur un autre poste, demandez la clé au responsable du serveur. Gardez-la privée.</p>`,
      )
      break
    case 'reveal': {
      const input = $('#key'),
        show = input.type === 'password'
      input.type = show ? 'text' : 'password'
      t.outerHTML = tool(
        'reveal',
        show ? 'Masquer la clé' : 'Afficher la clé',
        show ? 'eye-off' : 'eye',
      )
      $('[data-act="reveal"]').focus()
      break
    }
    case 'logout':
    case 'change':
      modal(
        act === 'change' ? 'Changer la clé ?' : 'Se déconnecter ?',
        '<p>Les récits, les résultats et les conversations de cette session seront effacés.</p>',
        () => logout(),
        'Fermer la session',
      )
      break
    case 'probe':
      run('probe', async (state) => {
        await probe()
        if (s !== state) return
        const data = await api.call('model')
        checkVersion(state, data)
        if (state === s) {
          state.model = data
          toast('Connexion à l’API vérifiée.')
        }
      })
      break
    case 'clear':
      s.text = ''
      s.result = null
      s.errors.classification = ''
      draw()
      $('#input').focus()
      break
    case 'add':
      if (s.rows.length < s.model.max_batch) {
        rows([...s.rows, ''])
        $('#row' + (s.rows.length - 1)).focus()
      }
      break
    case 'drop-row':
      rows(s.rows.filter((_, i) => i !== Number(index)))
      break
    case 'details': {
      const item = s.history.find((i) => i.id === id)
      if (item)
        modal(
          'Détail du classement',
          '<p lang="en" class="story">' + esc(item.text) + '</p>' + result(s, item),
        )
      break
    }
    case 'export':
      download(page === 'lot' ? s.batch : filtered(s))
      break
    case 'next':
    case 'previous':
      s.filter.page += act === 'next' ? 1 : -1
      refreshTable()
      break
    case 'remove':
      modal(
        'Supprimer cette entrée ?',
        '<p>Les indicateurs de session seront recalculés.</p>',
        () => remove(new Set([id])),
        'Supprimer',
      )
      break
    case 'wipe':
      modal(
        'Effacer tout l’historique ?',
        '<p>Les résultats individuels et par lot seront supprimés de cette session.</p>',
        () => {
          s.filter = fresh().filter
          remove(new Set(s.history.map((r) => r.id)))
        },
        'Tout effacer',
      )
      break
    case 'suggest':
      s.question = questions[index]
      $('#question').value = s.question
      counter(s.question, 500)
      $('#question').focus()
      break
    case 'new':
      if (s.chats[s.chat].length) s.chat = s.chats.push([]) - 1
      s.question = ''
      s.errors.assistant = ''
      draw()
      $('#question').focus()
      break
    case 'erase':
      modal(
        'Effacer cette conversation ?',
        '<p>Les échanges de cette conversation seront supprimés.</p>',
        () => {
          s.chats[s.chat] = []
          s.question = ''
          s.errors.assistant = ''
          draw()
        },
        'Effacer',
      )
      break
    case 'copy':
      try {
        await navigator.clipboard.writeText(s.chats[s.chat][index].answer.answer)
        toast('Réponse copiée.')
      } catch {
        toast('Copie indisponible. Sélectionnez la réponse.')
      }
      break
    case 'rag-status':
      refreshAssistant(true)
      break
    case 'reload':
      s.errors.science = ''
      draw()
      break
  }
})
render()
probe()
