"""Figures reproductibles de phase 4 à partir des seuls agrégats."""

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".jupyter-local/mplconfigdir"))
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np

REPORTS = ROOT / "reports"
FIG = REPORTS / "figures/phase4"
INK, BLUE, TEAL, AMBER, PALE = "#162D48", "#3066AB", "#087E78", "#B94F25", "#DBE7F3"
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.bottom": False,
        "axes.spines.left": False,
        "axes.axisbelow": True,
        "text.color": INK,
        "axes.labelcolor": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "font.size": 11,
    }
)


def canvas(title, subtitle, footer, cols=1):
    fig, ax = plt.subplots(1, cols, figsize=(13, 6.5))
    fig.subplots_adjust(top=0.77, bottom=0.20, left=0.09, right=0.955, wspace=0.26)
    fig.text(0.04, 0.914, title, weight="bold", fontsize=19)
    fig.text(0.04, 0.85, subtitle, fontsize=11, color="#48617A")
    fig.text(
        0.04,
        0.035,
        "ReclaML   /   EMSI Casablanca     •     " + footer,
        fontsize=9,
        color="#48617A",
    )
    for a in np.atleast_1d(ax):
        a.grid(axis="y", color=PALE)
        a.tick_params(length=0, pad=8)
    return fig, ax


def publish(fig, name):
    fig.savefig(FIG / name, dpi=300, facecolor="white")
    plt.close(fig)


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    thresholds = json.loads((REPORTS / "phase4_study.json").read_text())["thresholds"]
    runs = json.loads((REPORTS / "phase4_benchmark.json").read_text())["models"]
    fig, ax = canvas(
        "À 60 %, la charge de relecture reste sous 20 %",
        "18 000 récits de validation • seuil appliqué au meilleur score",
        "La précision observée sur les dossiers acceptés ne garantit pas le résultat d’un dossier individuel.",
    )
    x = np.array([r["threshold"] * 100 for r in thresholds])
    ax.axhspan(0.8, 1, alpha=0.16, color=TEAL)
    ax.axhline(0.8, color=TEAL, ls="--", lw=1)
    ax.axvline(60, color=AMBER, ls=":", lw=2)
    for metric, color, label in [
        ("accuracy", BLUE, "Exactitude des acceptés"),
        ("coverage", TEAL, "Couverture"),
    ]:
        y = [r[metric] for r in thresholds]
        ax.plot(x, y, lw=2.5, marker="o", ms=7, color=color, label=label)
        for i, (xi, yi) in enumerate(zip(x, y)):
            offset = 0.027 if (metric == "accuracy") != (i == 0) else -0.055
            ax.text(
                xi,
                yi + offset,
                f"{100 * yi:.1f} %".replace(".", ","),
                color=color,
                ha="center",
                fontsize=10,
            )
    ax.set(ylim=(0.35, 1.035), xlim=(47, 93))
    ax.set_xticks(x, [f"{k:.0f} %" for k in x])
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.set_xlabel("Seuil de relecture")
    ax.legend(ncol=2, loc="lower left", frameon=False)
    publish(fig, "01_seuil_couverture.png")

    fig, axes = canvas(
        "Temps de réponse HTTP des deux modèles",
        "Requêtes séquentielles • 1 000 caractères par récit • millisecondes par requête",
        "Uvicorn sur localhost • 10 échauffements puis 120 mesures par scénario • échelles propres à chaque panneau.",
        2,
    )
    for ax, pos, title in zip(axes, (1, 5), ("Un récit", "Lot de dix récits")):
        x = np.arange(4)
        for i, (run, label, color) in enumerate(
            zip(runs, ("SGD", "Régression logistique"), (BLUE, TEAL))
        ):
            v = [run["measurements"][pos][k] for k in ("mean_ms", "median_ms", "p95_ms", "p99_ms")]
            bars = ax.bar(x + (0.19 if i else -0.19), v, 0.36, label=label, color=color)
            ax.bar_label(
                bars, labels=[f"{k:.2f}".replace(".", ",") for k in v], padding=4, fontsize=10
            )
        ax.set_title(title, weight="bold", color=INK)
        ax.set_xticks(x, ["Moyenne", "Médiane", "P95", "P99"])
        ax.set_ylim(0, ax.get_ylim()[1] * 1.1)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(
        handles, labels, loc="lower center", bbox_to_anchor=(0.5, 0.064), ncol=2, frameon=False
    )
    publish(fig, "02_latences.png")

    fig, ax = canvas(
        "Les récits longs augmentent le temps de réponse",
        "95ᵉ percentile en millisecondes • prédiction individuelle, validation et transport compris",
        "120 mesures par longueur et par modèle • 15 000 caractères uniquement sur serveur expérimental.",
    )
    for run, label, color in zip(runs, ("SGD", "Régression logistique"), (BLUE, TEAL)):
        points = run["measurements"][:5]
        ax.plot(
            [r["characters"] for r in points],
            [r["p95_ms"] for r in points],
            marker="o",
            ms=7,
            color=color,
            lw=2.5,
            label=label,
        )
    ax.axvline(10000, color=AMBER, lw=1.5, ls="--")
    ax.text(9700, 2.04, "Limite v1", ha="right", color=AMBER)
    ax.set(ylim=(0, 2.22), xlabel="Caractères par récit", ylabel="P95 (ms)")
    ax.set_xticks([200, 1000, 6000, 10000, 15000], ["200", "1 000", "6 000", "10 000", "15 000"])
    ax.legend(loc="upper left", frameon=False)
    publish(fig, "03_longueurs.png")


if __name__ == "__main__":
    main()
