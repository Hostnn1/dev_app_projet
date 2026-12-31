"""Chronométrer deux réponses HTTP V3 sans jamais décharger un modèle partagé."""

import argparse
import json
from pathlib import Path
import sys
import time
import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.config import Settings
from src.rag_index import local, tag
from src.schemas import QUESTION


def measure(wait):
    settings = Settings.load()
    cfg = settings.rag

    def resident():
        names = {m["name"] for m in local(cfg, "ps")["models"]}
        return [n for n in (tag(cfg.encoder), tag(cfg.llm)) if n in names]

    deadline = time.monotonic() + wait
    while resident() and time.monotonic() < deadline:
        time.sleep(min(5, max(0, deadline - time.monotonic())))
    calls = []
    for _ in range(2):
        before = resident()
        # Une connexion neuve par demande. Exclure la création de l'objet client.
        with httpx.Client(
            trust_env=False, follow_redirects=False, timeout=cfg.client_timeout
        ) as client:
            start = time.monotonic()
            response = client.post(
                "http://127.0.0.1:8000/api/v1/ask",
                headers={"X-API-Key": settings.key},
                json={"question": QUESTION},
            )
            body = response.raise_for_status().json()
            elapsed = 1000 * (time.monotonic() - start)
        assert (
            body["mode"] == "rag"
            and body["method"] == "semantic"
            and not body["fallback"]
        )
        assert (
            body["sources"][0]["section"] == "V3"
            and "7 jours ouvrés" in body["answer"]
            and "écrit" in body["answer"]
        )
        calls.append(
            dict(
                resident_before=before,
                http_ms=elapsed,
                **{
                    k: body[k]
                    for k in (
                        "mode",
                        "method",
                        "search_ms",
                        "generation_ms",
                        "processing_ms",
                        "answer",
                    )
                },
            )
        )
    return dict(question=QUESTION, section="V3", calls=calls)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--wait",
        type=int,
        default=0,
        help="Attente maximale de l’éviction naturelle en secondes",
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = measure(args.wait)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.output:
        with args.output.open("x") as file:
            json.dump(result, file, ensure_ascii=False, indent=2)
            file.write("\n")
