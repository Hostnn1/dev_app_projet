"""Visualisations de phase 6 depuis les mesures figées. Aucun appel à Ollama."""

import json
import sys
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
from matplotlib.patches import FancyBboxPatch
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.rag_index import load

REPORT = ROOT / "reports"
OUT = REPORT / "figures/phase6"
INK, SLATE, INDIGO, TEAL, AMBER = "#0F172A", "#475569", "#4F46E5", "#0F9488", "#B45309"
COLORS = [SLATE, INDIGO, TEAL]
LABELS = ["TF-IDF enrichi", "Sémantique", "Hybride"]
METHODS = ["lexical", "semantic", "hybrid"]
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 11,
        "text.color": INK,
        "axes.labelcolor": SLATE,
        "ytick.color": SLATE,
        "xtick.color": SLATE,
        "axes.spines.top": False,
        "axes.spines.bottom": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.axisbelow": True,
    }
)


def canvas(title, subtitle, left=0.21):
    fig, ax = plt.subplots(figsize=(10, 5.1))
    fig.subplots_adjust(left=left, top=0.73, bottom=0.15, right=0.94)
    fig.text(
        0.05,
        0.93,
        "ReclaML     /     EMSI CASABLANCA                                    ASSISTANT DOCUMENTAIRE     •     06",
        color=INDIGO,
        fontsize=9,
        weight="bold",
    )
    fig.text(0.05, 0.837, title, weight="bold", fontsize=18)
    fig.text(0.05, 0.78, subtitle, color=SLATE, fontsize=10)
    ax.tick_params(length=0, pad=7)
    return fig, ax


def save(fig, name):
    fig.savefig(OUT / (name + ".png"), dpi=300, facecolor="white")
    plt.close(fig)


def fr(value, digits=1):
    return f"{value:.{digits}f}".replace(".", ",")


def bars(
    name,
    title,
    subtitle,
    labels,
    values,
    colors,
    unit="",
    digits=0,
    limit=None,
    left=0.21,
):
    fig, ax = canvas(title, subtitle, left)
    ax.barh(labels, values, color=colors, height=0.56)
    ax.grid(axis="x", color="#E2E8F0")
    ax.invert_yaxis()
    upper = limit or max(values)
    ax.set_xlim(0, upper * 1.18)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=6, integer=True))
    for i, v in enumerate(values):
        ax.text(v + 0.018 * upper, i, fr(v, digits) + unit, va="center", weight="bold")
    save(fig, name)


def grouped(name, title, subtitle, labels, series):
    fig, ax = canvas(title, subtitle, 0.1)
    x = np.arange(len(labels))
    for j, (attr, values) in enumerate(series.items()):
        offset = (j - (len(series) - 1) / 2) * 0.255
        rects = ax.bar(
            x + offset,
            np.array(values) * 100,
            0.22,
            label=attr,
            color=[INDIGO, TEAL, SLATE][j],
        )
        ax.bar_label(
            rects, labels=[fr(v * 100) for v in values], padding=3, fontsize=10
        )
    ax.set_xticks(x, labels)
    ax.set_ylabel("Pourcentage")
    ax.set_ylim(0, 118)
    ax.grid(axis="y", color="#E2E8F0")
    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.12),
        ncol=3,
        frameon=False,
        fontsize=10,
    )
    save(fig, name)


def pipeline():
    fig, ax = canvas(
        "De la question à la réponse vérifiable",
        "Base fictive de Noria Démo   •   Traitement local, une demande à la fois par conversation",
        0.04,
    )
    ax.set_axis_off()

    def card(x, y, title, subtitle, color):
        ax.add_patch(
            FancyBboxPatch(
                (x, y),
                0.27,
                0.31,
                boxstyle="round,pad=0.01,rounding_size=0.025",
                facecolor="#F8FAFC",
                edgecolor=color,
                lw=1.2,
            )
        )
        ax.text(
            x + 0.135,
            y + 0.21,
            title,
            ha="center",
            va="center",
            weight="bold",
            color=color,
        )
        ax.text(x + 0.135, y + 0.087, subtitle, ha="center", va="center", fontsize=9)

    def arrow(a, b):
        ax.annotate(
            "", xy=b, xytext=a, arrowprops=dict(arrowstyle="-|>", color=SLATE, lw=1.4)
        )

    card(0.02, 0.62, "1   Question", "API v1 • clé et validation", INDIGO)
    card(0.36, 0.62, "2   Recherche", "BGE-M3 ou repli TF-IDF", INDIGO)
    card(0.70, 0.62, "3   Pertinence", "Seuil et garde-fous", INDIGO)
    card(0.70, 0.06, "4   Contexte", "Passages retenus • Qwen", TEAL)
    card(0.36, 0.06, "5   Contrôle", "Références, chiffres et termes", TEAL)
    card(0.02, 0.06, "6   Restitution", "Synthèse ou extrait sourcé", TEAL)
    for x in (0.30, 0.64):
        arrow((x, 0.78), (x + 0.05, 0.78))
        arrow((x + 0.05, 0.22), (x, 0.22))
    arrow((0.835, 0.61), (0.835, 0.38))
    ax.text(
        0.41,
        0.5,
        "Si le contexte est insuffisant, demander une précision.",
        va="center",
        ha="center",
        color=AMBER,
        weight="bold",
        fontsize=10,
    )
    fig.text(
        0.05,
        0.07,
        "Les références et les extraits proviennent de l’index. Une relecture reste nécessaire.",
        color=SLATE,
        fontsize=10,
    )
    save(fig, "01_architecture")


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    results = json.loads((REPORT / "phase6_results.json").read_text())
    docs = load()
    questions = json.loads((ROOT / "evaluation/test.json").read_text())
    summary = results["summary"]
    metrics = [results["test"][m]["metrics"] for m in METHODS]

    def values(name):
        return [m[name] for m in metrics]

    pipeline()
    counts = Counter(d["document"] for d in docs)
    bars(
        "02_documents",
        "Composition de la base documentaire",
        f"{len(docs)} passages indexés   •   Un passage par rubrique dans cette version",
        list(counts),
        list(counts.values()),
        [INDIGO, TEAL],
    )
    fig, ax = canvas(
        "Taille des passages indexés",
        "Longueur du texte original, espaces inclus, sans titre ni métadonnées",
        0.11,
    )
    sizes = [len(d["excerpt"]) for d in docs]
    ax.hist(
        [[len(d["excerpt"]) for d in docs if d["document"] == name] for name in counts],
        bins=np.arange(10 * (min(sizes) // 10), max(sizes) + 11, 10),
        stacked=True,
        label=list(counts),
        color=[INDIGO, TEAL],
        rwidth=0.86,
    )
    ax.set_xlabel("Caractères par passage")
    ax.set_ylabel("Nombre de passages")
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax.grid(axis="y", color="#E2E8F0")
    ax.legend(frameon=False, loc="upper left")
    save(fig, "03_tailles")
    n = metrics[0]["n_pos"]
    sub = f"Test   •   {n} demandes documentées   •   Moyenne par question"
    grouped(
        "04_comparaison",
        "Du classement à la sélection des sources",
        sub,
        LABELS,
        {
            "Rappel à 3 avant filtrage": values("recall3"),
            "Ensemble exact après filtrage": values("exact"),
        },
    )
    grouped(
        "05_hits",
        "Présence d’au moins une source attendue",
        sub + "   •   Avant filtrage",
        LABELS,
        {f"Hit Rate @{k}": values("hit" + str(k)) for k in range(1, 4)},
    )
    bars(
        "06_mrr",
        "Rang réciproque moyen de la première source juste",
        sub + "   •   Échelle de 0 à 1",
        LABELS,
        values("rr"),
        COLORS,
        digits=3,
        limit=1,
    )
    answers = results["answers"]
    groups = Counter(q["type"] for q in questions)
    correct = Counter(
        q["type"] for q, a in zip(questions, answers, strict=True) if a["exact_sources"]
    )
    fig, ax = canvas(
        "Décision documentaire par type de demande",
        "Test du pipeline retenu   •   Sources exactement attendues ou abstention correcte   •   Petits effectifs",
        0.21,
    )
    for i, (key, total) in enumerate(groups.items()):
        ratio = 100 * correct[key] / total
        ax.barh(i, 100, color="#F1F5F9", height=0.65)
        ax.barh(i, ratio, color=INDIGO if i < 5 else TEAL, height=0.65)
        ax.text(
            103, i, f"{correct[key]} / {total}", va="center", weight="bold", fontsize=10
        )
    ax.set_yticks(
        range(len(groups)), [s.replace("_", " ").capitalize() for s in groups]
    )
    ax.invert_yaxis()
    ax.set_xticks(range(0, 101, 20), [f"{v} %" for v in range(0, 101, 20)])
    ax.set_xlim(0, 115)
    save(fig, "07_types")
    grouped(
        "08_abstention",
        "Savoir refuser une question sans réponse",
        f"Test   •   {metrics[0]['n_neg']} demandes à refuser   •   Décision de recherche avant génération",
        LABELS,
        {
            "Abstention correcte": values("abstention"),
            "Passage proposé à tort": values("unjustified"),
        },
    )
    times = values("search_ms") + [summary["generation_ms"], summary["total_ms"]]
    fig, ax = canvas(
        "Coût des étapes sur le Mac de mesure",
        "Moyennes en millisecondes   •   Échelle logarithmique   •   Mesures locales hors HTTP FastAPI",
        0.29,
    )
    names = LABELS + [
        f"Génération ({summary['attempts']} essais)",
        f"Pipeline ({len(answers)} questions)",
    ]
    for i, v in enumerate(times):
        ax.scatter(v, i, color=(COLORS + [AMBER, INK])[i], s=100)
        ax.annotate(
            fr(v, 2) + " ms",
            (v, i),
            xytext=(10, 0),
            textcoords="offset points",
            va="center",
            weight="bold",
            fontsize=10,
        )
    ax.set_xscale("log")
    ax.set_xticks([0.1, 1, 10, 100, 1000], ["0,1", "1", "10", "100", "1 000"])
    ax.set_yticks(range(5), names)
    ax.set_xlim(0.08, 6700)
    ax.set_ylim(4.5, -0.5)
    ax.grid(axis="x", color="#E2E8F0")
    fig.text(
        0.05,
        0.035,
        "Les trois recherches sont mesurées séparément. La latence totale inclut les abstentions rapides.",
        fontsize=10,
        color=SLATE,
    )
    save(fig, "09_latences")
    errors = [
        summary["missed"],
        n - summary["positive_exact"] - summary["missed"],
        summary["unjustified"],
    ]
    bars(
        "10_erreurs",
        "Erreurs de sélection et d’abstention",
        f"Test du pipeline retenu   •   {sum(errors)} écarts sur {len(questions)} demandes   •   Hors qualité rédactionnelle",
        ["Abstention excessive", "Mauvaises sources", "Réponse injustifiée"],
        errors,
        [SLATE, INDIGO, AMBER],
        left=0.27,
    )


if __name__ == "__main__":
    main()
