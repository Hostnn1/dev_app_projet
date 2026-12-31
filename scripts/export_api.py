"""Exporter le contrat par défaut et la collection Postman à partir des routes réelles."""

import json
import os
from pathlib import Path
import secrets
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def write(path, data):
    (ROOT / "docs" / path).write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def export():
    with patch.dict(os.environ, {"API_KEY": secrets.token_hex(32)}):
        from src.api import create_app
        from src.config import Settings
        from src.schemas import QUESTION, SAMPLE

        api = create_app(Settings(key=secrets.token_hex(32)))
    schema = api.openapi()
    items = []
    for path, methods in schema["paths"].items():
        for method, operation in methods.items():
            request = dict(
                method=method.upper(),
                url="{{base_url}}" + path,
                description=operation.get("description", operation["summary"]),
            )
            if not operation.get("security"):
                request["auth"] = {"type": "noauth"}
            if method == "post":
                body = {"text": SAMPLE}
                if path.endswith("/ask"):
                    body = {"question": QUESTION}
                elif path.endswith("/batch"):
                    body = {"texts": [SAMPLE, "My student loan balance is wrong."]}
                request.update(
                    header=[{"key": "Content-Type", "value": "application/json"}],
                    body=dict(
                        mode="raw",
                        raw=json.dumps(body, indent=2, ensure_ascii=False),
                        options={"raw": {"language": "json"}},
                    ),
                )
            items.append({"name": operation["summary"], "request": request})
    write("openapi.json", schema)
    write(
        "ReclaML_Postman_Collection.json",
        dict(
            info={
                "name": "ReclaML · API v1",
                "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
            },
            variable=[
                dict(key="base_url", value="http://127.0.0.1:8000", type="string"),
                dict(key="api_key", value="", type="string"),
            ],
            auth={
                "type": "apikey",
                "apikey": [
                    dict(key=k, value=v, type="string")
                    for k, v in [("key", "X-API-Key"), ("value", "{{api_key}}"), ("in", "header")]
                ],
            },
            item=items,
        ),
    )


if __name__ == "__main__":
    export()
