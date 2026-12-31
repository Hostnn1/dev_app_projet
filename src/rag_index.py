"""Index documentaire local, sans stockage des questions."""

import asyncio
import json
import os
import re
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from time import monotonic

import httpx
import numpy as np

from src.config import ROOT

PREPARATION = "section-title-body-v1"
CACHE = ROOT / ".rag-cache"
INDEX_LOCK = Lock()
MAX_CHARS = 850


def chunks(body):
    # Garder les phrases entières lorsque possible. Les fragments sont contigus.
    while len(body) > MAX_CHARS:
        split = body.rfind(". ", 0, MAX_CHARS)
        if split < 0:
            split = body.rfind(" ", 0, MAX_CHARS)
        stop = split + 1 if split >= 0 else MAX_CHARS
        yield body[:stop].strip()
        body = body[stop:].lstrip()
    yield body


def load(folder=ROOT / "knowledge"):
    docs, sections, titles = [], {}, set()
    for file, prefix, minimum in (("FAQ.md", "F", 7), ("CGV.md", "V", 6)):
        raw = (folder / file).read_bytes()
        digest = sha256(raw).hexdigest()
        header, *entries = re.split(r"^## ", raw.decode(), flags=re.M)
        if "Noria Démo" not in header:
            raise ValueError("En-tête absent")
        for entry in entries:
            label, body = entry.strip().split("\n", 1)
            ref, title = label.split(" | ", 1)
            body = body.strip()
            if (
                not re.fullmatch(prefix + r"[1-9]\d*", ref)
                or ref in sections
                or not title.strip()
                or title in titles
                or not body
                or re.search(r"^#", body, re.M)
            ):
                raise ValueError("Section vide, dupliquée ou mal formée")
            titles.add(title)
            sections[ref] = body
            for i, part in enumerate(chunks(body), 1):
                docs.append(
                    dict(
                        id=f"{ref}.{i}",
                        document=file,
                        section=ref,
                        title=title,
                        excerpt=part,
                        sha256=digest,
                    )
                )
        if (
            not {prefix + str(i) for i in range(1, max(len(entries), minimum) + 1)}
            <= sections.keys()
        ):
            raise ValueError(
                "Numérotation discontinue ou référence historique manquante"
            )
    for body in sections.values():
        if set(re.findall(r"\b[FV]\d+\b", body)) - sections.keys():
            raise ValueError("Renvoi inconnu")
    if not all(t in sections["V3"] for t in ("approuvé par écrit", "7 jours ouvrés")):
        raise ValueError("Règle de remboursement modifiée")
    return docs


class Unavailable(RuntimeError):
    """Incident Ollama ou index non utilisable."""


def remaining(deadline):
    t = deadline - monotonic()
    if t <= 0:
        raise Unavailable("Délai épuisé")
    return t


def local(cfg, endpoint, payload=None, timeout=3):
    async def exchange():
        async with (
            asyncio.timeout(timeout),
            httpx.AsyncClient(
                base_url=cfg.url,
                timeout=timeout,
                trust_env=False,
                follow_redirects=False,
            ) as client,
        ):
            r = (
                await client.get("/api/" + endpoint)
                if payload is None
                else await client.post("/api/" + endpoint, json=payload)
            )
            data = r.raise_for_status().json()
            if not isinstance(data, dict) or "error" in data:
                raise Unavailable("Réponse invalide")
            return data

    try:
        return asyncio.run(exchange())
    except (httpx.HTTPError, ValueError, OSError) as exc:
        raise Unavailable("Service local indisponible") from exc


def tag(name):
    return name if ":" in name else name + ":latest"


def inventory(cfg, timeout=2):
    return {
        m["name"]: m
        for m in local(cfg, "tags", timeout=timeout)["models"]
        if not m.get("remote_model") and not m.get("remote_host") and m.get("digest")
    }


def unit(values, n, dimension=None):
    v = np.asarray(values, dtype=np.float32)
    if (
        v.ndim != 2
        or v.shape[0] != n
        or not v.shape[1]
        or (dimension and v.shape[1] != dimension)
        or not np.isfinite(v).all()
    ):
        raise Unavailable("Dimensions ou composantes invalides")
    norms = np.linalg.norm(v, axis=1, keepdims=True)
    if np.any(norms < 1e-8) or not np.isfinite(norms).all():
        raise Unavailable("Norme invalide")
    return v / norms


def embed(cfg, texts, timeout, dimension=None):
    r = local(
        cfg, "embed", dict(model=cfg.encoder, input=texts, truncate=False), timeout
    )
    return unit(
        r["embeddings"],
        len(texts),
        dimension or (1024 if tag(cfg.encoder) == "bge-m3:latest" else None),
    )


def prepared(d):
    return d["title"] + "\n" + d["excerpt"]


def signature(docs, cfg, digest):
    material = [
        PREPARATION,
        MAX_CHARS,
        tag(cfg.encoder),
        digest,
        docs,
        [prepared(d) for d in docs],
    ]
    return sha256(
        json.dumps(material, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()


def index(docs, cfg, digest, deadline, folder=CACHE):
    key = signature(docs, cfg, digest)
    path = folder / (key + ".npz")
    if not INDEX_LOCK.acquire(timeout=remaining(deadline)):
        raise Unavailable("Index occupé")
    try:
        dimension = 1024 if tag(cfg.encoder) == "bge-m3:latest" else None
        if path.exists():
            try:
                with np.load(path, allow_pickle=False) as archive:
                    values = archive["vectors"]
                    if (
                        archive["key"].item() == key
                        and archive["checksum"].item()
                        == sha256(values.tobytes()).hexdigest()
                    ):
                        return unit(values, len(docs), dimension), key, True
            except (OSError, ValueError, KeyError, Unavailable, EOFError):
                pass
        values = embed(cfg, [prepared(d) for d in docs], remaining(deadline), dimension)
        folder.mkdir(exist_ok=True, parents=True)
        with NamedTemporaryFile(dir=folder, delete=False) as tmp:
            np.savez(
                tmp,
                vectors=values,
                key=key,
                checksum=sha256(values.tobytes()).hexdigest(),
            )
        os.replace(tmp.name, path)
        return values, key, False
    finally:
        INDEX_LOCK.release()
