"""Contrôle du registre local, sondes et indexation sans téléchargement automatique."""

import argparse
import json
import platform
import sys
from pathlib import Path
from time import monotonic

import numpy as np
import psutil

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.config import RagConfig
from src.rag_index import index, inventory, load, local, tag, unit


def probe(cfg):
    installed = inventory(cfg)
    report = dict(
        ollama=local(cfg, "version")["version"],
        python=platform.python_version(),
        machine=platform.machine(),
        ram=psutil.virtual_memory().total,
        models={},
    )
    for method, name in (("embed", cfg.encoder), ("generate", cfg.llm)):
        info = installed[tag(name)]
        data = dict(
            name=tag(name),
            size_bytes=info["size"],
            digest=info["digest"],
            quantization=info["details"]["quantization_level"],
            calls=[],
        )
        report["models"][method] = data
        payload = dict(model=name)
        if method == "embed":
            payload.update(
                input=["Comment suivre mon dossier ?", "Je souhaite un remboursement."],
                truncate=False,
            )
        else:
            payload.update(
                prompt="En français, indiquez brièvement à quoi sert une FAQ.",
                stream=False,
                options=dict(temperature=0, num_predict=85, num_ctx=2048, seed=42),
            )
        for _ in range(2):
            resident = {m["name"] for m in local(cfg, "ps")["models"]}
            start = monotonic()
            r = local(cfg, method, payload, timeout=cfg.timeout)
            call = dict(
                resident_before=tag(name) in resident,
                wall_ms=(monotonic() - start) * 1000,
                load_ms=r.get("load_duration", 0) / 1e6
                if "load_duration" in r
                else None,
            )
            if method == "embed":
                data["dimension"] = unit(r["embeddings"], 2).shape[1]
            else:
                assert r["done"] and r["response"].strip()
                call.update(text=r["response"], tokens=r["eval_count"])
            data["calls"].append(call)
        print(name, data, flush=True)
    report["resident"] = [
        {k: m[k] for k in ("name", "size", "size_vram") if k in m}
        for m in local(cfg, "ps")["models"]
        if m["name"] in {tag(cfg.encoder), tag(cfg.llm)}
    ]
    return report


def build(cfg):
    docs = load()
    start = monotonic()
    meta = inventory(cfg)[tag(cfg.encoder)]
    values, key, cached = index(docs, cfg, meta["digest"], start + cfg.embed_timeout)
    print(
        "Index",
        values.shape,
        "cache",
        cached,
        "clé",
        key,
        "ms",
        round(1000 * (monotonic() - start), 2),
    )
    assert np.allclose(np.linalg.norm(values, axis=1), 1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["probe", "index"])
    parser.add_argument(
        "--save", action="store_true", help="Enregistrer la nouvelle mesure des sondes"
    )
    args = parser.parse_args()
    cfg = RagConfig.load()
    if args.action == "probe":
        result = probe(cfg)
        if args.save:
            (ROOT / "reports/phase6_models.json").write_text(
                json.dumps(result, indent=2, ensure_ascii=False) + "\n"
            )
    else:
        build(cfg)
