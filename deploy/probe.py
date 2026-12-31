"""Sonde fonctionnelle dans le conteneur, sans Python sur la machine hôte."""

from pathlib import Path
import sys
import httpx
from src.schemas import QUESTION, SAMPLE

with httpx.Client(base_url="http://127.0.0.1:8000", trust_env=False, timeout=135) as c:
    assert c.get("/health").json()["status"] == "ok"
    assert c.get("/api/v1/model/info").status_code == 401
    assert c.post("/api/v1/predict", json={"text": SAMPLE}).status_code == 401
    c.headers["X-API-Key"] = Path("/run/secrets/api_key").read_text().strip()
    version = c.get("/ready").raise_for_status().json()["version"]
    r = c.post("/api/v1/predict", json={"text": SAMPLE}).raise_for_status().json()
    assert r["version"] == version and r["category"] == "Prêt immobilier"
    assert (
        len(
            c.post("/api/v1/predict/batch", json={"texts": [SAMPLE, SAMPLE]})
            .raise_for_status()
            .json()["results"]
        )
        == 2
    )
    a = c.post("/api/v1/ask", json={"question": QUESTION}).raise_for_status().json()
    assert (
        "7 jours ouvrés" in a["answer"]
        and "écrit" in a["answer"]
        and a["sources"][0]["section"] == "V3"
    )
    refusal = c.post("/api/v1/ask", json={"question": "Quelle sera la météo demain ?"}).raise_for_status().json()
    assert refusal["mode"] == "abstention" and not refusal["sources"]
    if "--rag" in sys.argv:
        assert (
            a["method"] == "semantic" and a["mode"] == "rag" and a["generation_ms"] > 0
        )
    print(
        "Authentification, classement et lot validés •",
        version,
        "• assistant",
        a["mode"],
        "• V3",
    )
