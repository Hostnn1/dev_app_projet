"""Profilage local en flux. Ne jamais afficher les dictionnaires de travail."""
import csv
import hashlib
import io
import re
import zipfile
from collections import Counter, defaultdict
from datetime import datetime
from functools import lru_cache

from src.preprocess import clean
from src.train import LABELS

TEXT = "Consumer complaint narrative"
DATES = ("Date received", "Date sent to company")


@lru_cache(maxsize=10000)
def valid_date(value):
    try:
        datetime.strptime(value, "%m/%d/%Y")
        return True
    except ValueError:
        return False


def fingerprint(value):
    # Comparaison en mémoire uniquement, sans exporter d'empreinte individuelle.
    return hashlib.sha256(value.encode("utf-8")).digest()


def observe(index, key, product, family):
    """Compter les occurrences et signaler tout changement depuis la première."""
    if key not in index:
        index[key] = [product, family, 1, False, False]
    else:
        entry = index[key]
        entry[2] += 1
        entry[3] |= entry[0] != product
        entry[4] |= entry[1] != family


def repetitions(index):
    values = list(index.values())
    return dict(
        distinct=len(index),
        repeated=sum(v[2] > 1 for v in values),
        extra=sum(v[2] - 1 for v in values),
        multi_product=sum(v[3] for v in values),
        rows_multi_product=sum(v[2] for v in values if v[3]),
        multi_family=sum(v[4] for v in values),
        rows_multi_family=sum(v[2] for v in values if v[4]),
    )


def scan(archive):
    """Lire chaque enregistrement CSV, y compris les champs multilignes."""
    csv.field_size_limit(10_000_000)
    counts, missing, na, invalid, markers = (Counter() for _ in range(5))
    products, narrated, by_family = Counter(), Counter(), Counter()
    raw, comparable, normalized = {}, {}, {}
    full_rows, without_id, ids = set(), set(), set()
    lengths = defaultdict(list)
    with zipfile.ZipFile(archive) as z, z.open("rows.csv") as stream:
        reader = csv.reader(io.TextIOWrapper(stream, encoding="utf-8-sig", newline=""))
        names = next(reader)
        assert len(names) == len(set(names)) and {TEXT, "Product"} <= set(names)
        for row in reader:
            assert len(row) == len(names), "Ligne de largeur inattendue"
            counts["total"] += 1
            record = dict(zip(names, row))
            for field, value in record.items():
                if not value.strip():
                    missing[field] += 1
                elif value.strip() == "N/A":
                    na[field] += 1
            for field in DATES:
                if record[field] and not valid_date(record[field]):
                    invalid[field] += 1
            identifier = record.pop("Complaint ID")
            if identifier and not identifier.isdecimal():
                invalid["Complaint ID"] += 1
            ids.add(identifier)
            # La représentation d'un tuple conserve les frontières des champs.
            full_rows.add(fingerprint(repr(tuple(row))))
            without_id.add(fingerprint(repr(tuple(record.values()))))
            product, story = record["Product"], record[TEXT]
            products[product] += 1
            if not story.strip():
                counts["empty"] += 1
                continue
            narrated[product] += 1
            markers["over_limit"] += len(story.strip()) > 6000
            markers["under_limit"] += len(story.strip()) < 15
            key = fingerprint(story)
            family = LABELS.get(product)
            observe(raw, key, product, family)
            lengths["raw_chars"].append(len(story))
            lengths["raw_words"].append(len(story.split()))
            if family is None:
                counts["excluded"] += 1
                continue
            by_family[family] += 1
            markers["url"] += bool(re.search(r"https?://\S+", story, re.I))
            markers["mail"] += bool(re.search(r"\S+@\S+", story))
            markers["mask"] += bool(re.search(r"\bX{2,}\b", story, re.I))
            cleaned = clean(story)
            for prefix, text in (("before", story), ("after", cleaned)):
                lengths[prefix + "_chars"].append(len(text))
                lengths[prefix + "_words"].append(len(text.split()))
            if len(cleaned) < 15:
                counts["short"] += 1
                continue
            observe(comparable, key, product, family)
            observe(normalized, cleaned, product, family)

    quality = dict(full=counts["total"] - len(full_rows),
                   without_id=counts["total"] - len(without_id),
                   id=counts["total"] - len(ids))
    del full_rows, without_id, ids
    repeats = [repetitions(idx) for idx in (raw, comparable, normalized)]
    del raw, comparable
    counts["duplicates"] = repeats[-1]["extra"]
    counts["conflicts"] = repeats[-1]["multi_family"]
    # Conserver l'ordre de première apparition du pipeline de référence.
    texts, labels = [], []
    for text, (_, family, _, _, conflict) in normalized.items():
        if not conflict:
            texts.append(text)
            labels.append(family)
            lengths["final_chars"].append(len(text))
            lengths["final_words"].append(len(text.split()))
    counts["eligible"] = len(texts)
    assert counts["total"] == sum(counts[k] for k in (
        "empty", "excluded", "short", "duplicates", "conflicts", "eligible"))
    summary = dict(columns=names, missing=missing, na=na, invalid=invalid,
                   counts=counts, products=products, narrated=narrated,
                   markers=markers, quality=quality, repeats=repeats,
                   before=by_family, final=Counter(labels))
    return summary, lengths, texts, labels
