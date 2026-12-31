"""Parcours réels du service publié et des ressources hors ligne, dans Chrome."""

from pathlib import Path
from types import SimpleNamespace
import sys, os, subprocess
from playwright.sync_api import sync_playwright
from check_ui import exercise

OUT = Path(".ops/screenshots")


def check(p):
    addr = subprocess.check_output(
        ["docker", "compose", "port", "ingress", "8080"], text=True
    ).strip()
    assert addr.startswith("127.0.0.1:") and addr.split(":")[1].isdigit()
    url = "http://" + addr
    key = subprocess.check_output(["docker","compose","exec","-T","app","cat","/run/secrets/api_key"], text=True).strip()
    options = SimpleNamespace(
        output=OUT, capture="--capture" in sys.argv, live="--rag" in sys.argv, axe=None
    )
    exercise(p, url, key, options)
    browser = p.chromium.launch(channel="chrome")
    page = browser.new_page(viewport=dict(width=1440, height=920), locale="fr-FR")
    outside = []

    def guard(route):
        if route.request.url.startswith(url + "/"):
            route.continue_()
        else:
            outside.append(True)
            route.abort()

    page.route("**/*", guard)
    page.on("pageerror", lambda _: outside.append(True))

    def snap(name):
        if options.capture:
            assert key not in page.content() and "/Users/" not in page.inner_text(
                "body"
            )
            page.screenshot(path=OUT / (name + ".png"))

    page.goto(url + "/docs")
    page.locator(".auth-wrapper .authorize").wait_for()
    snap("15_swagger")
    page.locator(".auth-wrapper .authorize").click()
    box = page.locator(".dialog-ux")
    box.locator("input").first.fill(key)
    box.locator("button.authorize").click()
    box.locator("button.btn-done").click()
    op = page.locator(".opblock-get").filter(has_text="/api/v1/model/info").first
    op.locator(".opblock-summary").click()
    op.locator("button.try-out__btn").click()
    with page.expect_response(url + "/api/v1/model/info") as resp:
        op.locator("button.execute").click()
    assert resp.value.json()["model"] == "logistic"
    page.goto(url + "/redoc")
    page.get_by_text("Classification par lot", exact=False).first.wait_for(
        state="attached"
    )
    page.wait_for_timeout(700)
    snap("16_redoc")
    assert not outside
    if "--ops" in sys.argv:
        url = "http://" + subprocess.check_output(["docker","compose","port","mlflow","5000"],text=True).strip()
        assert url.startswith("http://127.0.0.1:")
        page.goto(url + "/#/experiments")
        page.get_by_text("ReclaML_02_Model_Comparison", exact=True).first.wait_for()
        page.wait_for_timeout(850)
        snap("17_mlflow")
    browser.close()
    print("Swagger autorisé, ReDoc et navigation sur la cible Docker vérifiés.")


if __name__ == "__main__":
    os.environ.pop("DEBUG", None)
    try:
        with sync_playwright() as p:
            check(p)
    except Exception as exc:
        trace = exc.__traceback__
        while trace:
            print(Path(trace.tb_frame.f_code.co_filename).name, trace.tb_lineno)
            trace = trace.tb_next
        sys.exit(type(exc).__name__)
