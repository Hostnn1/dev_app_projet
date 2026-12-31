"""Contrats métier et sécurité de l'API. Uniquement des données et clés éphémères."""

import json
import os
from dataclasses import replace
from pathlib import Path
import re
import secrets
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from src.auth import Limiter
from src.config import MAX_BODY, Settings
from src.ml_service import CATEGORIES, REGISTRY, Classifier, validate_pair
from src.preprocess import clean
from src.schemas import QUESTION, SAMPLE, Result

with patch.dict(os.environ, {"API_KEY": secrets.token_hex(32)}):
    from src.api import create_app

P = "/api/v1/predict"
A = "/api/v1/ask"
B = P + "/batch"
M = "/api/v1/model/info"
C = "/api/v1/categories"
ITEM = {"text": SAMPLE}
SECOND = "My student loan servicer refused my repayment."
QUERY = {"question": QUESTION}


def client(settings):
    return TestClient(create_app(settings), headers={"X-API-Key": settings.key})


def story(n):
    return ((SAMPLE + " ") * ((n // len(SAMPLE)) + 2))[: n - 1] + "."


class ModelTests(unittest.TestCase):
    def test_key_and_configuration(self):
        for key in ("", "password", "a" * 64, "0123456789abcdef" * 4):
            with self.assertRaises(ValueError):
                Settings(key=key)
        for field, value in (("model", "../other"), ("threshold", float("nan")), ("ask_rpm", 0)):
            with self.assertRaises(ValueError):
                Settings(key=secrets.token_hex(32), **{field: value})
        with patch.dict(os.environ, {"API_KEY": "invalid"}), self.assertRaises(RuntimeError):
            Settings.load()

    def test_rollback_and_model_metadata(self):
        for name in ("logistic", "sgd"):
            with patch.dict(os.environ, {"RECLAML_MODEL": name, "API_KEY": secrets.token_hex(32)}):
                cfg = Settings.load()
            with client(cfg) as c:
                meta = REGISTRY[name]
                actual = c.get(M).json()
                self.assertEqual(actual["model"], name)
                self.assertEqual(actual["features"], meta.features)
                self.assertEqual(actual["algorithm"], meta.classifier.__name__)
                self.assertNotIn("path", actual)
                self.assertEqual(c.post(P, json=ITEM).json()["version"], meta.version)
                self.assertEqual(c.get("/ready").json()["version"], meta.version)

    def test_integrity_before_deserialization(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "broken.joblib"
            path.write_bytes(b"not an artifact")
            with patch("src.ml_service.joblib.load") as load, self.assertRaises(ValueError):
                Classifier(replace(REGISTRY["logistic"], path=path))
            load.assert_not_called()

    def test_incompatible_model_or_categories(self):
        service = Classifier(REGISTRY["sgd"])
        with self.assertRaises(ValueError):
            validate_pair(REGISTRY["logistic"], service.vectorizer, service.model)
        with patch.object(service.model, "classes_", ["inconnue"]):
            with self.assertRaises(ValueError):
                validate_pair(service.meta, service.vectorizer, service.model)

    def test_one_load_for_multiple_requests(self):
        with patch("src.api.Classifier", wraps=Classifier) as load:
            with client(Settings(key=secrets.token_hex(32))) as c:
                for _ in range(3):
                    self.assertEqual(c.post(P, json=ITEM).status_code, 200)
            self.assertEqual(load.call_count, 1)

    def test_unavailable_never_silently_switches(self):
        with patch("src.api.Classifier", side_effect=OSError("private-path")):
            with client(Settings(key=secrets.token_hex(32))) as c:
                self.assertEqual(c.get("/health").status_code, 200)
                for path in ("/ready", M, P):
                    r = c.post(path, json=ITEM) if path == P else c.get(path)
                    self.assertEqual(r.status_code, 503)
                    self.assertNotIn("private-path", r.text)
                    self.assertEqual(r.json()["code"], "not_ready")

    def test_normalization_equivalence(self):
        for x in [
            "XX Payment - my.loan@example.org",
            "paid $30 for https://example.org",
            "LongMortgageBlock" * 100,
            "a@b @x x@y@@z",
            "HTTP://bank.invalid xx yyyy email",
        ]:
            old = re.sub(r"https?://\S+|\S+@\S+", " ", x.lower())
            expected = " ".join(t for t in re.findall("[a-z]{2,}", old) if set(t) != {"x"})
            self.assertEqual(clean(x), expected)

    def test_clock_boundary(self):
        ticks = iter([0, 59.2, 60])
        rate = Limiter({"ask": 1}, lambda: next(ticks))
        rate.take("ask")
        from fastapi import HTTPException

        with self.assertRaises(HTTPException) as outcome:
            rate.take("ask")
        self.assertEqual(outcome.exception.headers["Retry-After"], "1")
        rate.take("ask")


class ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = Settings(key=secrets.token_hex(32))
        cls.c = cls.enterClassContext(client(cls.settings))

    def error(self, r, expected):
        self.assertEqual(r.status_code, expected)
        d = r.json()
        self.assertEqual(set(d), {"code", "message", "detail", "request_id"})
        self.assertEqual(d["request_id"], r.headers["x-request-id"])
        self.assertTrue(d["code"] and d["message"] == d["detail"])
        self.assertNotIn(self.settings.key, r.text)
        self.assertNotIn(SAMPLE, r.text)

    def test_health_and_categories(self):
        self.assertEqual(self.c.get("/health").json()["status"], "ok")
        self.assertEqual(self.c.get("/ready").json()["status"], "ready")
        items = self.c.get(C).json()
        self.assertEqual([d["name"] for d in items], list(CATEGORIES))
        self.assertTrue(all(d["description"] for d in items))

    def test_authorization_all_routes(self):
        for path, data in [
            (P, ITEM),
            (B, {"texts": [SAMPLE]}),
            (A, QUERY),
            ("/ask", QUERY),
            ("/predict", ITEM),
            (M, None),
            (C, None),
        ]:
            for value in ("wrong", None):
                req = self.c.build_request("POST" if data else "GET", path, json=data)
                if value:
                    req.headers["X-API-Key"] = value
                else:
                    del req.headers["X-API-Key"]
                self.error(self.c.send(req), 401)
        self.error(
            self.c.get(M, headers=[("X-API-Key", self.settings.key), ("X-API-Key", "wrong")]), 401
        )

    def test_order_review_version_and_alias(self):
        v1, legacy = [self.c.post(p, json=ITEM).json() for p in (P, "/predict")]
        self.assertNotEqual(v1["request_id"], legacy["request_id"])
        self.assertEqual(v1["top3"], legacy["top3"])
        self.assertGreaterEqual(v1["processing_ms"], 0)
        self.assertEqual(v1["category"], "Prêt immobilier")
        self.assertEqual(v1["score"], v1["top3"][0]["score"])
        self.assertEqual(v1["review"], v1["score"] < 0.60)
        self.assertEqual(len({t["category"] for t in v1["top3"]}), 3)
        self.assertEqual(v1["top3"], sorted(v1["top3"], key=lambda t: t["score"], reverse=True))
        with self.assertRaises(ValidationError):
            Result.model_validate(dict(v1, top3=v1["top3"][:1] * 3))

    def test_threshold_inclusive(self):
        engine = self.c.app.state.classifier
        score = engine.predict([SAMPLE], 0)[0]["score"]
        self.assertFalse(engine.predict([SAMPLE], score)[0]["review"])
        self.assertTrue(engine.predict([SAMPLE], 1)[0]["review"])

    def test_batch_atomicity_and_order(self):
        texts = [SECOND, SAMPLE] * 5
        data = self.c.post(B, json={"texts": texts}).json()
        self.assertEqual(len(data["results"]), 10)
        for text, result in zip(texts, data["results"]):
            self.assertEqual(result["top3"], self.c.post(P, json={"text": text}).json()["top3"])
        for values in (
            [],
            [SAMPLE] * 11,
            [SAMPLE, None],
            [SAMPLE, "XXXX " * 10],
            [SAMPLE, story(10001)],
            SAMPLE,
        ):
            self.error(self.c.post(B, json={"texts": values}), 422)

    def test_lengths(self):
        for path, limit in ((P, 10000), ("/predict", 6000)):
            self.assertEqual(self.c.post(path, json={"text": story(limit)}).status_code, 200)
            self.error(self.c.post(path, json={"text": story(limit + 1)}), 422)
        self.assertEqual(self.c.post(P, json={"text": "my card payment"}).status_code, 200)
        self.error(self.c.post(P, json={"text": "my card paymen"}), 422)
        self.assertEqual(self.c.post(A, json={"question": "q" * 500}).status_code, 200)
        self.error(self.c.post(A, json={"question": "q" * 501}), 422)

    def test_invalid_types_and_cleaning(self):
        for value in (
            None,
            "",
            " " * 16,
            55,
            True,
            [],
            {},
            "xxx $$$ xxx 1234 456",
            "zzzzzzzzzzzzzzzz",
        ):
            self.error(self.c.post(P, json={"text": value}), 422)
        self.error(self.c.post(P, json=dict(ITEM, extra="no")), 422)
        self.error(self.c.post(A, json={"question": "    "}), 422)

    def test_transport_and_sanitized_errors(self):
        self.error(self.c.get("/not-a-route"), 404)
        self.error(self.c.get(P), 405)
        self.error(self.c.post(P, content=b"plain", headers={"Content-Type": "text/plain"}), 415)
        for body in (b"{", b'{"text":NaN}', b'{"text":1,"text":2}', b"\xff"):
            self.error(
                self.c.post(P, content=body, headers={"Content-Type": "application/json"}), 400
            )
        self.error(self.c.post(P, content=b"x" * (MAX_BODY + 1)), 413)
        self.error(
            self.c.post(
                P,
                content=iter([b"x" * MAX_BODY, b"y"]),
                headers={"Content-Type": "application/json"},
            ),
            413,
        )

    def test_cors_and_headers(self):
        self.error(self.c.post(P, json=ITEM, headers={"Origin": "https://example.org"}), 403)
        self.error(self.c.get("/health", headers={"Host": "example.org"}), 403)
        r = self.c.post(P, json=ITEM, headers={"Origin": "http://testserver"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(r.headers["Cache-Control"], "no-store")
        self.assertNotIn("access-control-allow-origin", r.headers)

    def test_limits_shared_aliases_separate_groups(self):
        cfg = Settings(key=secrets.token_hex(32), predict_rpm=1, batch_rpm=1, ask_rpm=1, info_rpm=1)
        with client(cfg) as c:
            for path, alias, body in (
                (P, "/predict", ITEM),
                (A, "/ask", QUERY),
                (B, B, {"texts": [SECOND]}),
            ):
                self.assertEqual(c.post(path, json=body).status_code, 200)
                r = c.post(alias, json=body)
                self.error(r, 429)
                self.assertGreater(int(r.headers["Retry-After"]), 0)
            self.assertEqual(c.get(M).status_code, 200)
            self.error(c.get(C), 429)
            self.assertEqual(c.get("/health").status_code, 200)

    def test_logs_do_not_echo_secrets_or_text(self):
        with (
            self.assertLogs("reclaml.http") as logs,
            patch.object(
                self.c.app.state.classifier, "predict", side_effect=RuntimeError("private-path")
            ),
        ):
            result = self.c.post(P + "?private-query", json=ITEM)
            self.error(result, 500)
            self.c.get("/unknown-private-path")
            self.c.post(A, json=QUERY)
        for value in (self.settings.key, "private-path", "private-query", SAMPLE, QUESTION):
            self.assertNotIn(value, str(logs.output))
            self.assertNotIn(value, result.text)
        event = json.loads(logs.records[0].getMessage())
        self.assertEqual(event["request_id"], result.json()["request_id"])
        self.assertEqual(event["route"], P)
        self.assertEqual(event["status"], 500)

    def test_docs_and_excerpts(self):
        spec = self.c.get("/openapi.json")
        self.assertNotIn(self.settings.key, spec.text)
        schema = spec.json()
        self.assertEqual(
            schema["components"]["schemas"]["Complaint"]["properties"]["text"]["maxLength"], 10000
        )
        for path in (P, A, B, M, C, "/predict", "/ask"):
            operation = next(iter(schema["paths"][path].values()))
            self.assertTrue(operation["security"])
            self.assertEqual(bool(operation.get("deprecated")), path in ("/predict", "/ask"))
        for path in ("/docs", "/redoc", "/", "/assets/app.js"):
            r = self.c.get(path)
            self.assertEqual(r.status_code, 200)
            self.assertNotIn(self.settings.key, r.text)
        for path in (A, "/ask"):
            result = self.c.post(path, json=QUERY).json()
            self.assertEqual(result["mode"], "extrait")
            self.assertEqual(result["sources"][0]["section"], "V3")


class ReleaseTests(unittest.TestCase):
    def test_exported_contract_and_collection(self):
        schema = json.loads(Path("docs/openapi.json").read_text())
        generated = create_app(Settings(key=secrets.token_hex(32))).openapi()
        self.assertEqual(schema, generated)
        postman = json.loads(Path("docs/ReclaML_Postman_Collection.json").read_text())
        self.assertEqual({v["key"]: v["value"] for v in postman["variable"]}["api_key"], "")
        self.assertEqual(
            {
                (v["request"]["method"].lower(), v["request"]["url"].removeprefix("{{base_url}}"))
                for v in postman["item"]
            },
            {(m, k) for k, ops in schema["paths"].items() for m in ops},
        )

    def test_rotation_is_private_and_preserves_other_settings(self):
        import subprocess
        import sys
        import shutil

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            script = root / "scripts/key.py"
            shutil.copyfile("scripts/key.py", script)
            target = root / ".env"
            target.write_text("RECLAML_MODEL=sgd\nAPI_KEY=\n")

            def run(*args):
                env = dict(os.environ)
                env.pop("API_KEY", None)
                result = subprocess.run(
                    [sys.executable, str(script), *args], env=env, capture_output=True, check=True
                )
                key = target.read_text().strip().split("=")[-1]
                Settings(key=key)
                self.assertFalse(key.encode() in result.stdout + result.stderr)
                self.assertEqual(target.stat().st_mode & 0o777, 0o600)
                self.assertTrue(target.read_text().startswith("RECLAML_MODEL=sgd"))
                return key

            initial = run()
            self.assertTrue(initial == run())
            self.assertTrue(initial != run("--rotate"))

    def test_direct_candidate_and_sgd_against_http(self):
        import joblib
        from hashlib import sha256
        from io import BytesIO
        from scripts.run_phase3 import predict_three, FICTIONS

        for key, meta in REGISTRY.items():
            payload = meta.path.read_bytes()
            self.assertEqual(sha256(payload).hexdigest(), meta.digest)
            vec, model = joblib.load(BytesIO(payload))
            texts = [t[0] for t in FICTIONS]
            with client(Settings(key=secrets.token_hex(32), model=key)) as c:
                rows = c.post(B, json={"texts": texts}).json()["results"]
                for text, row in zip(texts, rows, strict=True):
                    direct = predict_three(vec, model, text)
                    for (category, score), got in zip(direct, row["top3"], strict=True):
                        self.assertEqual(category, got["category"])
                        self.assertAlmostEqual(score, got["score"], places=12)
