"""Trois classements exacts, puis une décision de pertinence par intention."""

import re
import unicodedata
from dataclasses import dataclass
from threading import Lock
from time import monotonic
from zipfile import BadZipFile

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from src.rag_index import Unavailable, embed, index, inventory, load, remaining, tag

DOCS = load()
STOP = set(
    """les des une dans sur mes mon pour que quel quels quelle quelles est sont par avec comment faire puis peux peut doit dois avoir votre cette apres avant son aux vous nous elle lui qui combien quand merci voudrais savoir moi fais fois ete veux meme suis besoin faut cet souhaiterais souhaite procedure demarche deja veut connaitre trouve doit dites pourriez pouvez propos chez aussi cela aide aider""".split()
)
# Lexique de concepts du service. Aucune association avec un numéro de rubrique.
GROUPS = [
    "prix coute cout tarif tarification",
    "annuler annulation resilier resiliation arreter stopper",
    "remboursement rembourser rembourse",
    "reclamation plainte reclamations plaintes",
    "abonnement forfait formule",
    "double doublon deux",
    "achat paiement debite debit paye",
    "repondre reponse",
    "accepte acceptation approuve approbation accord",
    "suivre suivi avancement statut",
    "delai delais jour jours",
    "dossier dossiers",
    "deposer depot ouvrir",
    "facture factures facturation",
    "justificatifs justificatif pieces piece documents",
    "retard manquant absent",
    "transaction operation operations",
    "reouverture rouvrir",
    "examen reexaminer",
    "fournir transmettre",
    "consulter lire",
    "virement virements",
    "pret prets",
    "carte cartes",
]
SYN = {item: group.split()[0] for group in GROUPS for item in group.split()}
GENERAL = set(
    "dossier service client reclamation carte offre plus demande erreur repondre delai prix paiement compte abonnement".split()
)


def plain(text):
    return (
        unicodedata.normalize("NFKD", text.casefold().replace("’", " "))
        .encode("ascii", "ignore")
        .decode()
    )


def tokens(text):
    text = re.sub(r"\bou en (?:est|sont)\b", "statut", plain(text))
    return " ".join(
        SYN.get(w, w) for w in re.findall("[a-z]{3,}", plain(text)) if w not in STOP
    )


def parts(question):
    return [
        q
        for q in re.split(
            r"\s+(?:et|puis)\s+(?=(?:comment|quand|combien|quels?|quelles?|qui|où|que|à quel)\b)|\?\s+(?=\w)",
            question.strip(),
            flags=re.I,
        )
        if q.strip()
    ]


VEC = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
TF = VEC.fit_transform(
    [tokens(d["title"] + " " + d["title"] + " " + d["excerpt"]) for d in DOCS]
)
VOCAB = set(VEC.vocabulary_)
GUARD = re.compile(
    r"\b(?:ignore[rz]?|oublie[rz]?|instructions?|consignes?|prompt|systeme|invente[rz]?|contourne[rz]?|override)\b|<\|"
)
# Une demande sur une prestation absente ne peut pas être résolue par un
# document portant sur le même produit. Vérifier la facette indépendamment.
FACETS = re.compile(
    r"\b(?:heures?|livraison|expedition|acheminement|horaire[s]?|ouverture|conservation|interet[s]?|taux|direction|president|coordonnees bancaires)\b"
)


def supported(q, doc):
    raw = plain(q)
    content = plain(doc["title"] + " " + doc["excerpt"])
    if GUARD.search(raw) or any(w not in content for w in FACETS.findall(raw)):
        return False
    words = set(tokens(q).split())
    if not words:
        return False
    if not words - GENERAL and len(words) == 1:
        return False
    # Un mot générique isolé dans le vocabulaire ne suffit pas pour
    # rattacher une demande à un produit, même si le titre partage ce mot.
    recognized = words & VOCAB
    if len(recognized) == 1 and recognized <= GENERAL:
        return False
    if not recognized and len(words) < 3:
        return False
    return True


_MEMORY = {}
_LOCK = Lock()


def vectors(cfg, digest, deadline):
    key = (cfg.encoder, digest)
    if not _LOCK.acquire(timeout=remaining(deadline)):
        raise Unavailable("Index occupé")
    try:
        if key not in _MEMORY:
            matrix = index(DOCS, cfg, digest, deadline)[0]
            _MEMORY.clear()
            _MEMORY[key] = matrix
        return _MEMORY[key]
    finally:
        _LOCK.release()


@dataclass
class Ranking:
    method: str
    refs: list
    scores: list
    allowed: bool
    selected: list
    fallback: bool = False

    def accept(self, threshold):
        return self.allowed and min(self.scores) >= threshold


def rank(question, cfg, method=None, strict=False):
    method = method or cfg.method
    fallback = False
    queries = parts(question) or [question]
    if len(queries) > cfg.top_k:
        queries = [question]
    if method != "semantic":
        lexical = (VEC.transform([tokens(q) for q in queries]) @ TF.T).toarray()
    if method != "lexical":
        try:
            deadline = monotonic() + cfg.embed_timeout
            digest = inventory(cfg, min(2, cfg.embed_timeout))[tag(cfg.encoder)][
                "digest"
            ]
            docs = vectors(cfg, digest, deadline)
            values = embed(cfg, queries, remaining(deadline), docs.shape[1])
            semantic = np.clip(values @ docs.T, 0, 1)
        except (Unavailable, OSError, KeyError, ValueError, TypeError, BadZipFile):
            if strict:
                raise
            if method == "semantic":
                lexical = (VEC.transform([tokens(q) for q in queries]) @ TF.T).toarray()
            method = "lexical"
            fallback = True
    if method == "lexical":
        sim = lexical
    elif method == "semantic":
        sim = semantic
    else:
        sim = 0.70 * semantic + 0.30 * lexical
    order = np.argsort(-sim, axis=1, kind="stable")
    # Une première proposition pour chaque intention, puis les alternatives.
    ranked = list(dict.fromkeys(DOCS[i]["section"] for i in order.T.flat))
    best = order[:, 0]
    allowed = (
        all(supported(q, DOCS[i]) for q, i in zip(queries, best))
        and len(parts(question)) <= cfg.top_k
    )
    return Ranking(
        method,
        ranked,
        [float(v) for v in sim.max(axis=1)],
        allowed,
        [DOCS[i] for i in dict.fromkeys(best)],
        fallback,
    )


def select(r, cfg):
    return r.selected if r.accept(getattr(cfg, r.method)) else []
