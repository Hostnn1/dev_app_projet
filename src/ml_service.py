"""Registre fermé des deux artefacts locaux approuvés. Aucune opération fit."""

import hashlib
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from time import perf_counter

import joblib
import numpy as np
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression, SGDClassifier

from src.config import ROOT
from src.preprocess import clean

CATEGORIES = {
    "Autres prêts": "Crédit personnel, automobile ou sur salaire.",
    "Carte bancaire": "Carte de crédit ou prépayée, achats et facturation.",
    "Compte bancaire": "Compte courant, épargne, dépôts et retraits.",
    "Dossier de crédit": "Informations de solvabilité, consultations et corrections.",
    "Prêt immobilier": "Crédit hypothécaire, échéances et garanties.",
    "Prêt étudiant": "Financement des études et remboursement.",
    "Recouvrement": "Relances et contestations de dettes.",
    "Transfert et monnaie virtuelle": "Virements, envois de fonds et actifs virtuels.",
}


@dataclass(frozen=True)
class Metadata:
    path: Path
    digest: str
    classifier: type
    features: int
    order: int
    min_df: int
    cap: int
    accuracy: float
    f1_macro: float

    @property
    def version(self):
        return self.digest[:12]


REGISTRY = {
    "sgd": Metadata(
        ROOT / "models/classifier.joblib",
        "c59f63846f98526afd1951d7364e4979876e8a95132047fb3b9660423b1ae924",
        SGDClassifier,
        17523,
        1,
        4,
        45000,
        0.8402777777777778,
        0.8167948020410849,
    ),
    "logistic": Metadata(
        ROOT / "models/experiments/phase3/candidate.joblib",
        "32df0cd2539f0efe79e0c4df3bdecf1b233dd85c9d21e75869cb4ffb010f82bf",
        LogisticRegression,
        90000,
        2,
        3,
        90000,
        0.8447222222222223,
        0.8205069352812007,
    ),
}


class UnusableText(ValueError):
    pass


def validate_pair(meta, vec, clf):
    if not (
        type(vec) is TfidfVectorizer
        and type(clf) is meta.classifier
        and vec.ngram_range == (1, meta.order)
        and vec.min_df == meta.min_df
        and vec.max_features == meta.cap
        and vec.norm == "l2"
        and vec.sublinear_tf
        and len(vec.vocabulary_) == len(vec.idf_) == clf.n_features_in_ == meta.features
        and np.isfinite(vec.idf_).all()
        and list(clf.classes_) == list(CATEGORIES)
        and callable(getattr(clf, "predict_proba", None))
    ):
        raise ValueError("Paire vectoriseur/classifieur incompatible")


class Classifier:
    def __init__(self, meta):
        start = perf_counter()
        if sklearn.__version__ != "1.9.0":
            raise RuntimeError("Version scikit-learn incompatible")
        payload = meta.path.read_bytes()
        if hashlib.sha256(payload).hexdigest() != meta.digest:
            raise ValueError("Intégrité du modèle non vérifiée")
        # Désérialiser les octets effectivement contrôlés, sans rouvrir le chemin.
        self.vectorizer, self.model = joblib.load(BytesIO(payload))
        validate_pair(meta, self.vectorizer, self.model)
        self.meta = meta
        self.predict(["A mortgage payment was charged twice."], 0.6)
        self.load_ms = (perf_counter() - start) * 1000

    def predict(self, texts, threshold):
        normalized = [clean(text) for text in texts]
        if any(len(t) < 15 for t in normalized):
            raise UnusableText()
        rows = self.vectorizer.transform(normalized)
        if np.any(np.diff(rows.indptr) < 2):
            raise UnusableText()
        scores = self.model.predict_proba(rows)
        if (
            scores.shape != (len(texts), len(CATEGORIES))
            or not np.isfinite(scores).all()
            or np.any((scores < 0) | (scores > 1))
            or not np.allclose(scores.sum(1), 1)
        ):
            raise RuntimeError("Sortie du classifieur invalide")
        results = []
        for p in scores:
            top = [
                dict(category=str(self.model.classes_[i]), score=float(p[i]))
                for i in p.argsort()[::-1][:3]
            ]
            results.append(
                dict(
                    **top[0],
                    top3=top,
                    review=top[0]["score"] < threshold,
                    threshold=threshold,
                    version=self.meta.version,
                )
            )
        return results
