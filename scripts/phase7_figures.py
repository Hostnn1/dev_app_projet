"""Huit figures de phase 7, issues des exports et du graphe DVC réel."""

import csv, json
from pathlib import Path
import re
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import numpy as np

REPORT = Path("reports")
OUT = REPORT / "figures/phase7"
OUT.mkdir(parents=True, exist_ok=True)
INK, BLUE, TEAL, SLATE, ORANGE = "#0F172A", "#4F46E5", "#0D9488", "#475569", "#B45309"
plt.rcParams.update(
    {
        "font.size": 11,
        "font.family": "DejaVu Sans",
        "text.color": INK,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.spines.bottom": False,
        "xtick.color": SLATE,
        "ytick.color": SLATE,
        "axes.axisbelow": True,
    }
)


def read(f):
    return json.loads((REPORT / (f + ".json")).read_text())


with (REPORT / "mlflow_runs.csv").open() as stream:
    rows = list(csv.DictReader(stream))
runs = {r["name"]: json.loads(r["metrics"]) for r in rows}
proof = read("phase7_verification")
restore = read("phase7_restoration")


def canvas(title, subtitle, h=5.5, left=0.05):
    fig, ax = plt.subplots(figsize=(11, h))
    fig.subplots_adjust(left=left, right=0.95, bottom=0.105, top=1 - 1.43 / h)
    fig.text(
        0.05,
        1 - 0.31 / h,
        "ReclaML     /     EMSI CASABLANCA                                      PHASE 07     •     MLOPS",
        color=BLUE,
        fontsize=10,
        weight="bold",
    )
    fig.text(0.05, 1 - 0.79 / h, title, weight="bold", fontsize=19)
    fig.text(0.05, 1 - 1.12 / h, subtitle, color=SLATE, fontsize=11)
    ax.tick_params(length=0, pad=7)
    return fig, ax


def save(fig, name):
    fig.savefig(OUT / (name + ".png"), dpi=300)
    plt.close(fig)


def diagram(name, title, sub, cards, edges):
    fig, ax = canvas(title, sub)
    ax.set_axis_off()
    for i, (heading, detail) in enumerate(cards):
        x = 0.17 + 0.33 * (i % 3)
        y = 0.76 - 0.51 * (i // 3)
        color = [SLATE, BLUE, TEAL][i % 3]
        ax.add_patch(
            FancyBboxPatch(
                (x - 0.14, y - 0.145),
                0.28,
                0.29,
                boxstyle="round,pad=.008,rounding_size=.018",
                facecolor="#F8FAFC",
                edgecolor=color,
            )
        )
        ax.text(
            x, y + 0.051, heading, color=color, fontsize=12, weight="bold", ha="center"
        )
        ax.text(
            x, y - 0.057, detail, fontsize=10, ha="center", va="center", linespacing=1.5
        )
    for i, j in edges:
        a = np.array([0.17 + 0.33 * (i % 3), 0.76 - 0.51 * (i // 3)])
        b = np.array([0.17 + 0.33 * (j % 3), 0.76 - 0.51 * (j // 3)])
        step = np.sign(b - a) * 0.148
        ax.annotate(
            "", b - step, a + step, arrowprops=dict(arrowstyle="-|>", color=SLATE)
        )
    save(fig, name)


diagram(
    "01_architecture",
    "Comment relier les expériences à l’application",
    "Deux environnements Python sur le Mac   •   Déploiement FastAPI inchangé",
    [
        ("Références Git", "Code et paramètres\nManifestes vérifiables"),
        ("Pipeline DVC", "Contrôle des données\net des partitions"),
        ("Résultats", "Rapports historiques\net reproduction isolée"),
        ("FastAPI · 8000", "Registre local contrôlé\nPython 3.14"),
        ("Model Registry", "Deux versions PyFunc\nParité avec les originaux"),
        ("MLflow · 5001", f"{len(rows)} runs • SQLite\nPython 3.11"),
    ],
    [(0, 1), (1, 2), (2, 5), (5, 4)],
)
diagram(
    "02_stockage",
    "Répartition des responsabilités",
    "Les flèches relient chaque technologie à son stockage sur le Mac.",
    [
        ("Git", "Code, YAML, rapports\net pointeurs .dvc"),
        ("DVC", "Archive ZIP, SGD\net répertoire de phase 3"),
        ("MLflow", "Paramètres, métriques\net modèles rechargeables"),
        ("Historique Git", "Versions et empreintes\nsans données brutes"),
        ("Cache + dépôt local", "Copies distinctes\nsur un même disque"),
        ("SQLite + artefacts", "Métadonnées, graphiques\net deux paquets PyFunc"),
    ],
    [(0, 3), (1, 4), (2, 5)],
)


def dag():
    edges = re.findall(r'"([^"]+)" -> "([^"]+)"', proof["dag"])
    pos = {
        "data/raw/complaints.zip.dvc": (0.125, 0.82),
        "dataset": (0.38, 0.82),
        "models/classifier.joblib.dvc": (0.125, 0.51),
        "models/experiments/phase3.dvc": (0.125, 0.21),
        "classification": (0.38, 0.45),
        "partitions": (0.635, 0.73),
        "documents": (0.635, 0.20),
        "metrics": (0.885, 0.47),
    }
    assert set(sum(([a, b] for a, b in edges), [])) == set(pos)
    fig, ax = canvas(
        "Graphe des dépendances DVC",
        "Lecture directe de dvc dag --dot   •   Pointeurs en gris, contrôles en indigo, métriques en turquoise",
    )
    ax.set_axis_off()
    nodes = {}
    for n, (x, y) in pos.items():
        color = SLATE if n.endswith(".dvc") else TEAL if n == "metrics" else BLUE
        label = (
            n.replace("models/experiments/", "models/experiments/\n")
            .replace("data/raw/", "data/raw/\n")
            .replace("models/classifier", "models/\nclassifier")
        )
        nodes[n] = ax.text(
            x,
            y,
            label,
            fontsize=10,
            weight="bold",
            ha="center",
            va="center",
            color="white",
            bbox=dict(boxstyle="round,pad=.83", facecolor=color, linewidth=0),
        )
    fig.canvas.draw()
    for a, b in edges:
        curve = (
            "arc3,rad=-0.19" if a.startswith("data/") and b == "partitions" else "arc3"
        )
        ax.annotate(
            "",
            pos[b],
            pos[a],
            arrowprops=dict(
                arrowstyle="-|>",
                color=SLATE,
                lw=1.5,
                patchA=nodes[a].get_bbox_patch(),
                patchB=nodes[b].get_bbox_patch(),
                connectionstyle=curve,
            ),
        )
    save(fig, "03_dag")


dag()
ml = sorted(
    (
        (r["name"], runs[r["name"]]["val_f1_macro"])
        for r in rows
        if r["experiment"].startswith("ReclaML_02")
    ),
    key=lambda item: item[1],
)
fig, ax = canvas(
    "F1 macro de validation des 16 configurations",
    "18 000 réclamations   •   Les runs importés reprennent les mesures de phase 3.",
    8.4,
    0.305,
)
ax.barh(
    [r[0] for r in ml],
    [100 * r[1] for r in ml],
    color=[TEAL if s[0] == "LogisticRegression-CV" else BLUE for s in ml],
    height=0.6,
)
ax.grid(axis="x", color="#E2E8F0")
ax.set_xlim(0, 98)
for i, (_, score) in enumerate(ml):
    ax.text(
        score * 100 + 1, i, f"{score:.2%}".replace(".", ","), va="center", fontsize=10
    )
save(fig, "04_classification")
fig, ax = canvas(
    "Effet de la recherche d’hyperparamètres",
    "F1 macro sur la validation fixe   •   Comparaison avec la variante de départ de chaque famille",
    left=0.22,
)
for i, cv in enumerate(read("phase3_results")["cv"]):
    a = runs[cv["before"]]["val_f1_macro"] * 100
    b = runs[cv["family"] + "-CV"]["val_f1_macro"] * 100
    ax.plot([a, b], [i, i], lw=3, color="#CBD5E1")
    ax.scatter([a, b], [i, i], c=[SLATE, TEAL], s=110)
    for val, dy, t in [(a, -0.20, "Avant"), (b, 0.18, "Après")]:
        ax.text(
            val,
            i + dy,
            f"{t}   {val:.3f} %".replace(".", ","),
            ha="center",
            weight="bold",
            color=SLATE if dy < 0 else TEAL,
        )
ax.set_yticks(range(3), [cv["family"] for cv in read("phase3_results")["cv"]])
ax.set_ylim(-0.45, 2.45)
ax.set_xlim(80.9, 82.5)
ax.grid(axis="x", color="#E2E8F0")
save(fig, "05_optimisation")
fig, ax = canvas(
    "Recherche documentaire sur le test de phase 6",
    "26 questions documentées pour les sources et 14 demandes à refuser pour l’abstention",
    left=0.11,
)
for i, (name, label, c) in enumerate(
    [
        ("lexical", "TF-IDF", SLATE),
        ("semantic", "Sémantique", BLUE),
        ("hybrid", "Hybride", TEAL),
    ]
):
    r = runs["Recherche · " + name]
    vals = [100 * r["test_" + k] for k in ("hit1", "recall3", "exact", "abstention")]
    bars = ax.bar(
        np.arange(4) + (i - 1) * 0.25, vals, width=0.225, label=label, color=c
    )
    ax.bar_label(
        bars,
        labels=[f"{v:.1f}".replace(".", ",") for v in vals],
        fontsize=10,
        padding=3,
    )
ax.set_ylim(0, 125)
ax.legend(ncols=3, loc="upper left", frameon=False)
ax.set_xticks(
    range(4), ["Hit Rate@1", "Recall@3", "Sources exactes", "Abstention correcte"]
)
ax.set_ylabel("Pourcentage")
ax.grid(axis="y", color="#E2E8F0")
save(fig, "06_rag")
diagram(
    "07_cycle",
    "Du candidat à la version approuvée",
    "Une promotion dans le registre ne remplace aucun fichier FastAPI.",
    [
        ("1   Comparer", "16 configurations\nF1 macro de validation"),
        ("2   Figer", "Sélection et SHA-256\navant le test"),
        ("3   Évaluer", "Test historique\n18 000 observations"),
        ("6   Décider", "Activation explicite\nou retour au SGD"),
        ("5   Vérifier", "17 exemples par version\nTop 3 et scores"),
        ("4   Enregistrer", "v1 • baseline\nv2 • champion"),
    ],
    [(0, 1), (1, 2), (2, 5), (5, 4), (4, 3)],
)
manifest = read("artifacts_manifest")["resources"]
d = [i for i in manifest if i["versioning"] == "DVC"]
assert len(d) == restore["matched"]
fig, ax = canvas(
    "Restauration dans une copie isolée",
    f"{len(d)} fichiers conformes sur {restore['files']}   •   Tailles et empreintes SHA-256 comparées après dvc pull",
    left=0.27,
)
labels = ["Archive brute", "SGD historique", "Répertoire de phase 3"]
for i, key in enumerate(("dataset", "baseline", "phase3")):
    files = [x for x in d if x["type"] == key]
    mb = sum(f["bytes"] for f in files) / 1e6
    ax.barh(i, mb, height=0.48, color=[SLATE, BLUE, TEAL][i])
    ax.text(
        mb + 3,
        i,
        f"{mb:.2f} Mo   •   {len(files)}/{len(files)}".replace(".", ","),
        va="center",
        weight="bold",
    )
ax.set_xlim(0, 235)
ax.set_yticks(range(3), labels)
ax.grid(axis="x", color="#E2E8F0")
ax.invert_yaxis()
save(fig, "08_restauration")
