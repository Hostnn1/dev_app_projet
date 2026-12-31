"""Figures de synthèse sur agrégats seulement. Les axes sont libellés en français."""
from io import BytesIO
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np
import seaborn as sns
from IPython.display import Image, display

from scripts.phase3_ml import LABELS, MINOR

FIG = Path(__file__).resolve().parents[1]/"reports/figures/phase3"
INK, BLUE, TEAL, AMBER, PALE = "#162D48", "#3066AB", "#087E78", "#B94F25", "#DBE7F3"
SHORT = ["Autres prêts", "Carte", "Compte", "Dossier crédit", "Immobilier",
         "Étudiant", "Recouvrement", "Transfert"]
sns.set_theme(style="white", font="DejaVu Sans", rc={
    "text.color": INK, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.bottom": False,
    "axes.spines.left": False, "axes.axisbelow": True, "font.size": 11})


def canvas(title, subtitle, h=6, left=.23, bottom=.84, cols=1, width=13):
    fig, ax = plt.subplots(1, cols, figsize=(width, h))
    fig.subplots_adjust(left=left, right=.955, bottom=bottom/h, top=1-1.28/h, wspace=.26)
    fig.text(.04, 1-.43/h, title, fontsize=18, weight="bold")
    fig.text(.04, 1-.82/h, subtitle, color="#48617A", fontsize=11)
    fig.text(.04, .15/h, "ReclaML    /    EMSI Casablanca     •     Phase 3     /     Consumer Complaint Database",
             fontsize=9, color="#506980")
    return fig, ax


def publish(fig, name):
    FIG.mkdir(exist_ok=True, parents=True)
    fig.savefig(FIG/(name+".png"), dpi=300, facecolor="white")
    buf = BytesIO()
    fig.savefig(buf, format="png", dpi=105, facecolor="white")
    plt.close(fig)
    display(Image(data=buf.getvalue(), width=950, format="png"), metadata={"phase3": name})


def fr(v, places=2):
    return f"{v:.{places}f}".replace(".", ",")


def bars(runs, key, title, name, unit):
    values = [100*r["validation"][key] if unit == "%" else r[key] for r in runs]
    h = "Validation sur 18 000 textes • TF-IDF commun • modèles standard"
    if key == "fit_s":
        h = "84 000 textes • ajustement du classifieur seul • durée en secondes"
    if key == "inference_ms":
        h = "18 000 textes déjà vectorisés • médiane de cinq prédictions par lot • millisecondes"
    fig, ax = canvas(title, h, h=5.9)
    mx = max(values)
    winner = np.argmax(values) if unit == "%" else np.argmin(values)
    for i, v in enumerate(values):
        ax.barh(i, v, color=TEAL if i == winner else BLUE, height=.57)
        ax.text(v+.014*mx, i, fr(v, 2 if unit == "%" else 3)+" "+unit, va="center", fontsize=10)
    ax.set_yticks(range(len(values)), [r["id"] for r in runs])
    ax.invert_yaxis()
    ax.set_xlim(0, 100 if unit == "%" else mx*1.24)
    if unit == "%":
        ax.xaxis.set_major_formatter(PercentFormatter(100))
    ax.grid(axis="x", color=PALE)
    publish(fig, name)


def confusion(data, normalized=False):
    test = data["test"]
    matrix = np.array(test["normalized" if normalized else "matrix"])
    title = "Part des prédictions par famille réelle" if normalized else "Où se concentrent les erreurs de routage ?"
    fig, ax = canvas(title, data["selection"]["candidate"]+" • test historique • lignes réelles, colonnes prédites",
                     h=9.4, left=.20, bottom=1.95, width=11.5)
    annotations = np.array([[fr(v*100, 1)+" %" if normalized else str(v) for v in row] for row in matrix])
    sns.heatmap(matrix, ax=ax, annot=annotations, fmt="", cmap=sns.light_palette(BLUE, as_cmap=True),
                xticklabels=SHORT, yticklabels=SHORT, annot_kws={"size": 10}, linewidths=1,
                cbar=False, vmin=0, vmax=1 if normalized else matrix.max())
    plt.setp(ax.get_xticklabels(), rotation=34, ha="right", rotation_mode="anchor", fontsize=10)
    ax.set_yticklabels(SHORT, rotation=0, fontsize=10)
    ax.set_xlabel("Famille prédite")
    ax.set_ylabel("Famille réelle")
    publish(fig, "06_confusion_normalisee" if normalized else "05_confusion_brute")


def by_class(data):
    fig, ax = canvas("Précision, rappel et F1 par famille",
                     data["selection"]["candidate"]+" • test historique • scores en pourcentage",
                     h=7, left=.26, bottom=1.18)
    y = np.arange(8)
    for key, label, color, dy in [("precision", "Précision", BLUE, -.2),
                                  ("recall", "Rappel", AMBER, 0), ("f1-score", "F1", TEAL, .2)]:
        v = [data["test"]["report"][f][key] for f in LABELS]
        ax.scatter(v, y+dy, s=68, label=label, color=color)
    ax.set_yticks(y, LABELS, fontsize=10)
    ax.invert_yaxis()
    ax.set_xlim(.45, 1)
    ax.xaxis.set_major_formatter(PercentFormatter(1))
    ax.grid(axis="x", color=PALE)
    ax.legend(loc="upper center", bbox_to_anchor=(.5,-.09), ncol=3, frameon=False)
    publish(fig, "07_scores_classes")


def tuning(data, index):
    names = [cv["family"] for cv in data["cv"]]
    fig, ax = canvas("Effet de la recherche sur le F1 macro de validation",
                     "Avant = meilleure pondération sur TF-IDF commun • après = profil choisi sur trois plis",
                     h=5.5, left=.22, bottom=1.2)
    for i, cv in enumerate(data["cv"]):
        x = [100*index[k]["validation"]["f1_macro"] for k in (cv["before"], cv["family"]+"-CV")]
        ax.plot(x, [i-.1,i+.1], color="#96ADC5")
        for j, (v, color, label) in enumerate(zip(x, (BLUE,TEAL), ("Avant","Après"))):
            y = i-.1+.2*j
            ax.scatter(v,y,color=color,s=75,label=label if not i else None)
            ax.text(v, y+(-.14 if not j else .14), fr(v)+" %", ha="center", va="center", fontsize=10)
    ax.set_yticks(range(len(names)), names)
    ax.set_ylim(2.5,-.5)
    ax.margins(x=.17)
    ax.xaxis.set_major_formatter(PercentFormatter(100, decimals=1))
    ax.grid(axis="x", color=PALE)
    ax.legend(loc="upper center", bbox_to_anchor=(.5,-.12), ncol=2, frameon=False)
    publish(fig, "08_optimisation")


def minorities(index):
    fig, axes = canvas("Pondération des classes et performances minoritaires",
                       "Variation en points sur validation • pondéré moins standard • même vocabulaire",
                       h=6.6, left=.20, cols=2)
    names = ["LogisticRegression", "SGD", "LinearSVC"]
    for ax, key, title in zip(axes, ("recall", "f1-score"), ("Rappel", "F1")):
        delta = [[100*(index[n+"-balanced"]["validation"]["report"][k][key] -
                       index[n]["validation"]["report"][k][key]) for k in MINOR] for n in names]
        lim = np.max(np.abs(delta))
        sns.heatmap(delta, ax=ax, annot=[[fr(v) for v in row] for row in delta], fmt="",
                    xticklabels=["Autres prêts","Transfert","Étudiant"], yticklabels=names if ax is axes[0] else False,
                    cmap=sns.diverging_palette(22, 175, as_cmap=True), center=0, vmin=-lim, vmax=lim,
                    cbar=False, linewidths=2)
        ax.set_title(title, fontsize=12, color=INK, weight="bold")
        ax.tick_params(axis="both", rotation=0, labelsize=10)
    publish(fig, "09_minoritaires")


def weights(data):
    fig, axes = plt.subplots(2, 4, figsize=(15, 8))
    fig.subplots_adjust(top=.81, left=.09, right=.97, bottom=.1, wspace=.84, hspace=.47)
    fig.text(.04, .93, "Termes métier associés à chaque famille", fontsize=19, weight="bold")
    fig.text(.04, .875, "Cinq coefficients positifs parmi un lexique prédéfini • échelle commune • hors effet de l’interception")
    limit = max(v for terms in data["terms"].values() for _, v in terms)
    for ax, label, name in zip(axes.flat, LABELS, SHORT):
        pairs = data["terms"][label]
        ax.barh(range(len(pairs)), [p[1] for p in pairs], color=TEAL, height=.56)
        ax.set_yticks(range(len(pairs)), [p[0] for p in pairs], fontsize=10)
        ax.set_title(name, weight="bold", fontsize=12, color=INK)
        ax.invert_yaxis()
        ax.set_xlim(0, 1.08*limit)
        ax.grid(axis="x", color=PALE)
        ax.tick_params(axis="x", labelsize=9)
    fig.text(.04, .024, "ReclaML    /    EMSI Casablanca     •     Coefficients du modèle linéaire avant toute calibration", fontsize=9)
    publish(fig, "10_termes")


def reliability(index, candidate):
    fig, ax = canvas("Les scores reflètent-ils la fréquence des succès ?",
                     "Validation • confiance maximale moyenne et exactitude par tranche de 10 points",
                     h=7, left=.12, bottom=1.05)
    ax.plot([0,1],[0,1], ls="--", color="#7D92A9", label="Accord parfait")
    for name, color in zip(dict.fromkeys(["SGD", "LinearSVC-cal", candidate]), (BLUE,AMBER,TEAL)):
        curve = index[name]["validation"]["calibration"]["curve"]
        keep = [b for b in curve if b["n"] >= 30]
        ax.plot([b["confidence"] for b in keep], [b["observed"] for b in keep], marker="o", lw=2,
                color=color, label=name)
    ax.set(xlim=(.1,1.01), ylim=(0,1.01), xlabel="Confiance moyenne · tranches d’au moins 30 observations",
           ylabel="Part correcte")
    for axis in (ax.xaxis, ax.yaxis):
        axis.set_major_formatter(PercentFormatter(1))
    ax.legend(frameon=False)
    ax.grid(color=PALE)
    publish(fig, "11_calibration")
