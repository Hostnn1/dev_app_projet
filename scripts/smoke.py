"""Vérifier le serveur local avec une clé privée et des données fictives."""

import argparse
import json
import subprocess
import re
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import Settings
from src.ml_service import REGISTRY
from src.schemas import SAMPLE, QUESTION

# Aucun proxy ou renvoi vers un service distant.
from urllib.request import HTTPRedirectHandler


class LocalOnly(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-rag", action="store_true")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    docker = args.url != "http://127.0.0.1:8000"
    if docker:
        addr = subprocess.check_output(
            ["docker", "compose", "port", "ingress", "8080"], text=True
        ).strip()
        if (
            not re.fullmatch(r"127\.0\.0\.1:[0-9]{4,5}", addr)
            or args.url != "http://" + addr
        ):
            parser.error("Adresse locale Compose non reconnue")
        key = subprocess.check_output(["docker","compose","exec","-T","app","cat","/run/secrets/api_key"], text=True).strip()
        timeout = 133
    else:
        settings = Settings.load()
        key = settings.key
        timeout = settings.rag.client_timeout
    http = build_opener(ProxyHandler({}), LocalOnly())

    def call(path, body=None, auth=True):
        data = json.dumps(body).encode() if body else None
        headers = {"Content-Type": "application/json"}
        if auth:
            headers["X-API-Key"] = key
        request = Request(args.url + path, data=data, headers=headers)
        with http.open(
            request,
            timeout=timeout if path.endswith("/ask") else 10,
        ) as response:
            return json.load(response)

    assert call("/health", auth=False)["status"] == "ok"
    version = call("/ready", auth=False)["version"]
    assert version in {m.version for m in REGISTRY.values()}
    sample = {"text": SAMPLE}
    try:
        call("/predict", sample, False)
    except HTTPError as exc:
        assert exc.code == 401
    else:
        raise RuntimeError("Accès sans clé accepté")
    result = call("/api/v1/predict", sample)
    assert result["version"] == version and result["category"] == "Prêt immobilier"
    assert call("/predict", sample)["top3"] == result["top3"]
    for route in ("/ask", "/api/v1/ask"):
        answer = call(route, {"question": QUESTION})
        source = answer["sources"][0]
        assert source["document"] == "CGV.md" and source["section"] == "V3"
        assert source["excerpt"] in Path("knowledge/CGV.md").read_text()
        assert "7 jours ouvrés" in answer["answer"] and "écrit" in answer["answer"]
        assert re.search("accord|accept|approb|approuv", answer["answer"], re.I)
        if args.require_rag:
            assert answer["mode"] == "rag" and answer["generation_ms"] > 0
            assert answer["answer"] not in source["excerpt"]
    assert answer["sources"][0]["section"] == "V3"
    print("API, clé et prédiction validées.", version, "Source V3.", answer["mode"])
    if args.require_rag and answer["mode"] != "rag":
        sys.exit("Génération non validée.")


if __name__ == "__main__":
    main()
