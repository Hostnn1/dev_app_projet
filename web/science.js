import { heading, bar, metrics, fmt, pct, esc, icon, glyphs, waiting, error, button } from './ui.js'

const metric = (label, x, teal = false) =>
  `<div class="metric-bar"><small>${label}</small>${bar(x, teal ? '#12af9f' : undefined)}<b>${pct(x, 2)}</b></div>`
const named = (id) => ({ Dummy: 'DummyClassifier', SGD: 'SGDClassifier' })[id] || id
function matrix({ matrix, classes }) {
  return `<section class="card"><h3>Matrice de confusion · Logistique optimisée</h3>
  <p>Chaque ligne représente la vraie catégorie et chaque colonne la prédiction. Les cellules indiquent les effectifs.</p>
  <div class="matrix-layout"><div class="scroll" role="region" aria-label="Matrice de confusion" tabindex="0">
  <table class="matrix"><thead><tr><th>Réel ↓</th>${classes.map((c, i) => `<th title="${esc(c.label)}" scope="col">${i + 1}</th>`).join('')}</tr></thead><tbody>
  ${matrix
    .map(
      (row, i) =>
        `<tr><th scope="row">${i + 1}</th>${row
          .map((v, j) => {
            const share = v / classes[i].support
            const title = esc(classes[i].label + ' → ' + classes[j].label + ' · ' + pct(share))
            return `<td style="--ratio:${Math.round(share * 100)}%;color:${share > 0.72 ? 'white' : '#09082c'}" title="${title}" aria-label="${title}, ${v}">${fmt(v)}</td>`
          })
          .join('')}</tr>`,
    )
    .join('')}</tbody></table></div>
  <div><ol>${classes.map((c) => '<li>' + esc(c.label) + '</li>').join('')}</ol>
  <small>Part de la ligne</small><div class="scale"><span>0 %</span><i></i>100 %</div></div></div></section>`
}
export function performance(s) {
  const m = s.model,
    d = s.science
  return (
    heading('Performances du modèle', 'Métadonnées du service et résultats scientifiques enregistrés.') +
    `<section class="card"><div class="between"><h3 class="inline">${icon('cpu', 22)}${esc(m.algorithm)} <code>${esc(m.version)}</code></h3><span class="badge ok">Modèle actif</span></div>
    <div class="facts"><div><small>Variables TF-IDF</small><strong>${fmt(m.features)}</strong></div><div><small>Représentation</small><strong>${m.ngram_range[1] === 2 ? 'Unigrammes et bigrammes' : 'Unigrammes'}</strong></div><div><small>Langue</small><strong>Anglais</strong></div><div><small>Seuil de relecture</small><strong>${pct(m.threshold)}</strong></div></div>
    <details><summary>Huit catégories disponibles</summary><div class="families">${s.categories.map((c, i) => `<span>${icon(glyphs[i])} ${esc(c.name)}</span>`).join('')}</div></details></section>` +
    metrics([
      ['target', 'purple', 'Accuracy historique', pct(m.historical_accuracy, 2)],
      ['gauge', 'mint', 'F1 macro historique', pct(m.historical_f1_macro, 2)],
    ]) +
    (d
      ? `<div class="section-title"><span class="eyebrow">Phase 3 · Validation</span><h2>Comparaison des algorithmes</h2><p>18 000 récits · Représentation initiale commune · Sélection par F1 macro</p></div>
    <div class="split charts"><section class="card"><h3>Six modèles de départ</h3>
    ${d.comparison.map((r) => `<div class="compare"><strong>${named(r.name)}</strong>${metric('F1 macro', r.base.f1_macro)}${metric('Accuracy', r.base.accuracy, true)}</div>`).join('')}</section>
    <section class="card"><h3>Optimisation</h3><p>Recherche sur 3 plis stratifiés, limitée aux 84 000 récits d’entraînement. F1 macro mesuré ensuite sur la validation.</p>
    ${d.comparison
      .filter((r) => r.tuned)
      .map(
        (r) => `<div class="compare"><strong>${named(r.name)}</strong>
    <div class="gain">${pct(r.base.f1_macro, 2)} ${icon('arrow-right')} <b>${pct(r.tuned.f1_macro, 2)}</b></div>
    <small>${r.param} = ${r.value} · ${fmt(r.features)} variables maximum</small><br><small>Accuracy après optimisation · ${pct(r.tuned.accuracy, 2)}</small></div>`,
      )
      .join('')}
    <div class="hint">Le F1 macro accorde autant de poids à chaque famille, même peu représentée.</div></section></div>
    <div class="section-title"><span class="eyebrow">Phase 3 · Test historique</span><h2>Évaluation finale</h2><p>18 000 récits · Test déjà consulté pour le SGD, sans validation externe indépendante.</p></div>
    <div class="split equal">${d.historical.map((r) => `<div class="card"><h3>${r.name}</h3>${metric('F1 macro', r.f1_macro)}${metric('Accuracy', r.accuracy, true)}</div>`).join('')}</div>
    ${matrix(d)}
    <section class="card flush"><h3 class="pad">Résultats par famille · Logistique optimisée</h3><div class="scroll classes" tabindex="0" role="region" aria-label="Performances par catégorie"><table><thead><tr><th>Famille</th><th>Précision</th><th>Rappel</th><th>F1</th><th>Effectif</th></tr></thead><tbody>
    ${d.classes.map((c) => `<tr><td>${esc(c.label)}</td><td data-label="Précision">${pct(c.precision, 2)}</td><td data-label="Rappel">${pct(c.recall, 2)}</td><td data-label="F1"><b>${pct(c['f1-score'], 2)}</b></td><td data-label="Effectif">${fmt(c.support)}</td></tr>`).join('')}</tbody></table></div></section>
    <div class="section-title"><span class="eyebrow">Phase 4 · Validation</span><h2>Seuil de relecture</h2><p>Logistique optimisée · 18 000 récits de validation · Hors plafond de longueur de l’API</p></div>
    <section class="card"><div class="thresholds">${d.thresholds.map((t) => `<div class="threshold"><strong>${pct(t.threshold, 0)}</strong><div>${metric('Couverture', t.coverage)}${metric('Accuracy¹', t.accuracy, true)}</div><small>${fmt(t.review)} à relire<br>${fmt(t.errors)} erreurs acceptées</small></div>`).join('')}</div>
    <p>¹ Exactitude parmi les décisions acceptées. Avec une capacité supposée de 20 % de relecture, 60 % offre le meilleur compromis des seuils étudiés.</p></section>
    <div class="hint">${icon('info')}Les écarts sur ce test réutilisé restent descriptifs. Le déséquilibre des familles, le vocabulaire commun et les cas ambigus limitent la généralisation. Un score individuel reste indicatif.</div>`
      : s.errors.science
        ? error(s.errors.science) + button('reload', 'Réessayer', 'refresh-cw')
        : waiting('Chargement des mesures…'))
  )
}
