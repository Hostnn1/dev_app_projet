"""Test fonctionnel en navigateur isolé. Aucun secret du projet ni capture."""

import os
import secrets
import sys
from pathlib import Path

from benchmark_api import Settings, server
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    settings = Settings(key=secrets.token_hex(32))
    stage = "démarrage"
    try:
        with server(settings) as (url, _, _), sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            page = browser.new_page()
            page.set_default_timeout(9000)
            # Refuser les dépendances distantes, même si une ressource change.
            page.route(
                "**/*",
                lambda r: (
                    r.continue_() if r.request.url.startswith(url + "/") else r.abort()
                ),
            )
            stage = "Swagger"
            page.goto(url + "/docs")
            page.locator(".auth-wrapper .authorize").click()
            stage = "Authorize"
            dialog = page.locator(".dialog-ux")
            dialog.locator("input").first.fill(settings.key)
            dialog.locator("button.authorize").click()
            dialog.locator("button.btn-done").click()
            stage = "Exécution Swagger"
            op = (
                page.locator(".opblock-get").filter(has_text="/api/v1/model/info").first
            )
            op.locator(".opblock-summary").click()
            op.locator("button.try-out__btn").click()
            with page.expect_response(url + "/api/v1/model/info") as resp:
                op.locator("button.execute").click()
            assert (
                resp.value.status == 200
                and resp.value.json()["model"] == settings.model
            )
            print("Swagger Authorize et requête protégée HTTP 200", flush=True)
            stage = "ReDoc"
            page.goto(url + "/redoc")
            page.get_by_text("Classification par lot", exact=False).first.wait_for(
                state="attached"
            )
            print("ReDoc chargé", flush=True)
            stage = "Interface de classement"
            page.goto(url)
            page.locator("#key").fill(settings.key)
            page.locator("#access").click()
            page.locator('nav a[href="#classification"]').click()
            page.locator("#sample").select_option("Prêt immobilier")
            page.locator("#send").click()
            page.locator("#out h2").filter(has_text="Prêt immobilier").wait_for()
            assert page.locator("#out .scores .bar").count() == 3
            stage = "Interface documentaire"
            page.locator('nav a[href="#assistant"]').click()
            page.locator('[data-act="suggest"]').nth(2).click()
            page.get_by_role("button", name="Envoyer").click()
            page.locator("#thread summary").filter(has_text="V3").first.click()
            page.locator("#thread details p").filter(
                has_text="7 jours"
            ).first.wait_for()
            print("Interface, trois scores, extrait et source V3 vérifiés.")
            browser.close()
    except Exception as exc:  # noqa: BLE001 — filtrer toute trace contenant la clé
        # Les traces du navigateur peuvent contenir des valeurs de champs.
        sys.exit(f"Échec du contrôle {stage} ({type(exc).__name__})")


if __name__ == "__main__":
    os.environ.pop("DEBUG", None)
    main()
