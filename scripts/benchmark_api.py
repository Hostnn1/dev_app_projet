"""Serveurs Uvicorn éphémères. Mesures de bout en bout exclusivement sur localhost."""

from contextlib import contextmanager
import json
import multiprocessing as mp
import os
from pathlib import Path
import platform
import secrets
import socket
import sys
from time import perf_counter

import httpx
import joblib
import numpy as np
import psutil
import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.config import Settings
from src.ml_service import REGISTRY
from src.preprocess import clean

REPEATS = 120
WARMUP = 10


def serve(settings, connection):
    # Clé éphémère en mémoire, jamais passée sur la ligne de commande.
    os.environ["API_KEY"] = settings.key
    os.environ.pop("RECLAML_GENERATION", None)
    from src.api import create_app

    app = create_app(settings)

    class MeasuredServer(uvicorn.Server):
        async def startup(self, sockets=None):
            await super().startup(sockets)
            if self.started and app.state.classifier:
                connection.send((sock.getsockname()[1], app.state.classifier.load_ms))
            else:
                connection.send(None)

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        config = uvicorn.Config(
            app,
            host="127.0.0.1",
            log_level="critical",
            proxy_headers=False,
            access_log=False,
            server_header=False,
        )
        # Le journal JSON reste actif, sans conservation d'un fichier par requête.
        from src.audit import logger

        with open(os.devnull, "w") as sink:
            logger.handlers[0].setStream(sink)
            MeasuredServer(config).run(sockets=[sock])


@contextmanager
def server(settings):
    ctx = mp.get_context("spawn")
    reader, writer = ctx.Pipe(duplex=False)
    child = ctx.Process(target=serve, args=(settings, writer))
    child.start()
    writer.close()
    try:
        if not reader.poll(45) or not (info := reader.recv()):
            raise RuntimeError("Serveur de mesure indisponible")
        port, load = info
        yield f"http://127.0.0.1:{port}", load, psutil.Process(child.pid)
    finally:
        reader.close()
        if child.is_alive():
            child.terminate()
        child.join(8)
        if child.is_alive():
            child.kill()
            child.join()


def synthetic(size):
    text = "My mortgage payment was charged twice and the lender has not corrected my account. "
    return (text * (size // len(text) + 1))[: size - 1] + "."


def stats(values):
    return dict(
        mean_ms=np.mean(values),
        median_ms=np.median(values),
        p95_ms=np.percentile(values, 95),
        p99_ms=np.percentile(values, 99),
    )


def measure(name):
    settings = Settings(
        key=secrets.token_hex(32), model=name, max_text=15000, predict_rpm=3000, batch_rpm=3000
    )
    meta = REGISTRY[name]
    fixtures = json.loads((ROOT / "reports/phase3_results.json").read_text())["fiction"]
    samples = [ex["fiction"] for ex in fixtures]
    from hashlib import sha256
    from io import BytesIO

    payload = meta.path.read_bytes()
    if sha256(payload).hexdigest() != meta.digest:
        raise ValueError("Modèle incorrect")
    vector, classifier = joblib.load(BytesIO(payload))
    probs = classifier.predict_proba(vector.transform([clean(s) for s in samples]))
    max_gap, parity = 0.0, 0
    with (
        server(settings) as (url, load_ms, process),
        httpx.Client(
            base_url=url, headers={"X-API-Key": settings.key}, trust_env=False, timeout=10
        ) as client,
    ):
        assert client.get("/ready").json()["version"] == meta.version
        result = dict(
            model=name,
            version=meta.version,
            load_ms=load_ms,
            rss_ready_mib=process.memory_info().rss / 2**20,
            measurements=[],
        )
        single = "/api/v1/predict"
        for i, text in enumerate(samples):
            item = client.post(single, json={"text": text}).raise_for_status().json()
            for choice, j in zip(item["top3"], probs[i].argsort()[::-1][:3], strict=True):
                assert choice["category"] == classifier.classes_[j]
                max_gap = max(max_gap, abs(choice["score"] - probs[i, j]))
            assert item["review"] == bool(probs[i].max() < settings.threshold)
            parity += 1
        result.update(max_score_gap=max_gap, parity=parity)
        for size, count in [
            (200, 1),
            (1000, 1),
            (6000, 1),
            (10000, 1),
            (15000, 1),
            (1000, 10),
            (10000, 10),
        ]:
            text = synthetic(size)
            body = {"text": text} if count == 1 else {"texts": [text] * count}
            endpoint = single if count == 1 else single + "/batch"
            for _ in range(WARMUP):
                client.post(endpoint, json=body).raise_for_status()
            times, errors, samples_rss = [], 0, []
            for i in range(REPEATS):
                start = perf_counter()
                response = client.post(endpoint, json=body)
                times.append(1000 * (perf_counter() - start))
                data = response.json()
                if (
                    response.status_code != 200
                    or data.get("version") != meta.version
                    or (count > 1 and len(data.get("results", [])) != count)
                ):
                    errors += 1
                if i % 10 == 0:
                    samples_rss.append(process.memory_info().rss / 2**20)
            result["measurements"].append(
                dict(
                    characters=size,
                    batch=count,
                    errors=errors,
                    error_rate=errors / REPEATS,
                    rss_sample_max_mib=max(samples_rss),
                    **stats(times),
                )
            )
            print(
                name,
                size,
                count,
                "P95 (ms)",
                round(np.percentile(times, 95), 3),
                "erreurs",
                errors,
                flush=True,
            )
    return result


def main():
    runs = [measure(k) for k in ("sgd", "logistic")]
    out = dict(
        repeats=REPEATS,
        warmup=WARMUP,
        max_text=15000,
        isolated_rpm=3000,
        sequential=True,
        machine=platform.machine(),
        python=platform.python_version(),
        models=runs,
    )
    (ROOT / "reports/phase4_benchmark.json").write_text(json.dumps(out, indent=2) + "\n")
    for run in runs:
        assert run["max_score_gap"] < 1e-12 and run["parity"] == 16
        assert all(
            not r["errors"] and r["p95_ms"] < (100 if r["batch"] == 1 else 200)
            for r in run["measurements"]
        )


if __name__ == "__main__":
    main()
