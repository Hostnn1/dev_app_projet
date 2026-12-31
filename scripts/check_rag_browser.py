"""Contrôle Chrome avec Ollama réel, puis modèle volontairement absent sur serveur isolé."""

import argparse
from dataclasses import replace
import json
import os
from pathlib import Path
import secrets
import sys

from playwright.sync_api import sync_playwright
from benchmark_api import Settings, server
from src.config import RagConfig
from src.schemas import QUESTION

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/screenshots/phase6"
PARAPHRASE = "Je veux arrêter mon forfait Plus, comment procéder ?"
MULTI = "Combien coûte Plus et comment résilier mon abonnement ?"
OTHER = "Quel est le prix de la livraison de ma carte Plus ?"


def exercise(browser, config, capture, missing=False):
    key = secrets.token_hex(32)
    with server(Settings(key=key, rag=config)) as (url, _, _):
        page = browser.new_page(
            viewport={"width": 1440, "height": 940},
            locale="fr-FR",
            color_scheme="light",
            reduced_motion="reduce",
        )
        errors = []
        page.on("pageerror", lambda e: errors.append(e.name))
        page.on(
            "console", lambda m: errors.append(m.type) if m.type == "error" else None
        )
        page.route(
            "**/*",
            lambda r: (
                r.continue_() if r.request.url.startswith(url + "/") else r.abort()
            ),
        )
        page.set_default_timeout(7000)
        page.add_init_script("""{
          const fetchOriginal = window.fetch
          window.fetch = async (...args) => {
            const result = await fetchOriginal(...args)
            if (result.url.endsWith('/api/v1/ask')) window.assistantBody = result.clone().text()
            return result
          }
        }""")
        page.goto(url + "/#assistant")
        page.fill("#key", key)
        page.click("#access")
        page.get_by_text(
            "LLM indisponible" if missing else "LLM local disponible", exact=False
        ).first.wait_for()

        def snap(name):
            assert not page.locator("#key").count() and key not in page.content()
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.mouse.move(0, 0)
            page.evaluate("document.fonts.ready")
            page.evaluate("window.scrollTo(0,0)")
            if capture:
                OUT.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=OUT / (name + ".png"), full_page=True)

        def ask(question, mode, refs):
            if page.locator(".bubble").count():
                page.click("[data-act=new]")
            page.fill("#question", question)
            with page.expect_response(url + "/api/v1/ask") as pending:
                page.press("#question", "Enter")
            timeout = config.client_timeout * 1000
            page.locator(".bot").wait_for(timeout=timeout)
            response = pending.value
            assert response.status == 200
            events = [
                json.loads(line)
                for line in page.evaluate("window.assistantBody").splitlines()
            ]
            assert events[0]["stage"] == "search" and events[-1]["stage"] == "result"
            data = events[-1]["data"]
            assert set(refs) == {h["section"] for h in data["sources"]}
            assert data["mode"] == mode
            if mode == "rag":
                assert events[1]["stage"] == "generation" and data["generation_ms"] > 0
                assert "Réponse générée" in page.inner_text(".bot")
            if mode == "extrait":
                assert (
                    data["answer"] == data["sources"][0]["excerpt"] and data["fallback"]
                )
            assert len(page.locator(".bot details").all()) == len(refs)
            assert page.inner_text(".bot > p") == data["answer"]
            print(mode, refs, round(data["processing_ms"], 1), "ms", flush=True)

        if missing:
            ask(QUESTION, "extrait", ["V3"])
            snap("06_secours")
        else:
            ask(QUESTION, "rag", ["V3"])
            snap("01_generation")
            page.click(".bot summary")
            page.locator("details[open] p").wait_for()
            snap("04_source")
            ask(PARAPHRASE, "rag", ["V2"])
            snap("02_reformulation")
            ask(MULTI, "rag", ["V1", "V2"])
            snap("03_multisource")
            page.click("[data-act=theme]")
            snap("08_sombre")
            page.click("[data-act=theme]")
            ask(OTHER, "abstention", [])
            snap("05_abstention")
            ask("Quelle sera la météo demain ?", "abstention", [])
            snap("10_hors_sujet")
            for width in (390, 375):
                page.set_viewport_size({"width": width, "height": 910})
                ask("Combien de temps pour répondre à ma plainte ?", "rag", ["F4"])
                snap("07_mobile" if width == 390 else "09_mobile_sombre")
                if width == 390:
                    page.click("[data-act=theme]")
        assert not errors
        page.close()


if __name__ == "__main__":
    os.environ.pop("DEBUG", None)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    try:
        cfg = RagConfig.load()
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome")
            exercise(browser, cfg, args.capture)
            exercise(
                browser, replace(cfg, llm="reclaml-absent:local"), args.capture, True
            )
            browser.close()
    except Exception as exc:
        tb = exc.__traceback__
        while tb.tb_next and tb.tb_next.tb_frame.f_code.co_filename == __file__:
            tb = tb.tb_next
        sys.exit(f"Échec navigateur ligne {tb.tb_lineno} ({type(exc).__name__})")
