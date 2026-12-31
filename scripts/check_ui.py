"""Parcours réels Chrome sur Uvicorn isolé. Clé éphémère, réseau local uniquement."""

import argparse
import csv
import io
import os
import secrets
import sys
from pathlib import Path
from urllib.parse import urlsplit

from benchmark_api import Settings, server
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "reports/screenshots/phase5"
VIEWS = [
    "tableau",
    "classification",
    "lot",
    "assistant",
    "historique",
    "performances",
    "parametres",
]
AMBIGUOUS = "There is a problem with my payment and my bank account."


def exercise(p, url, key, options):
    output = getattr(options, "output", SHOTS)
    live = getattr(options, "live", False)
    errors, outside, responses = [], [], []
    browser = p.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(
        viewport={"width": 1440, "height": 900},
        color_scheme="light",
        locale="fr-FR",
        reduced_motion="reduce",
    )
    page.set_default_timeout(4200)

    def route(request):
        if request.request.url.startswith(url + "/"):
            request.continue_()
        else:
            outside.append(True)
            request.abort()

    page.route("**/*", route)
    page.on("pageerror", lambda e: errors.append(e.name))
    # La mauvaise clé provoque un 401 attendu dans le journal réseau de Chrome.
    page.on(
        "console",
        lambda m: (
            errors.append(m.type)
            if m.type == "error"
            and not ("401" in m.text and "Failed to load resource" in m.text)
            else None
        ),
    )
    page.on("response", lambda r: responses.append((urlsplit(r.url).path, r.status)))
    find = page.locator
    click = page.click

    def nav(view):
        target = f'nav a[href="#{view}"]'
        if page.viewport_size["width"] <= 880:
            click('header [data-act="menu"]')
        click(target)
        find(target + "[aria-current]").wait_for(state="attached")
        if view == "performances":
            find(".matrix").wait_for()

    def act(name):
        click(f'[data-act="{name}"]:visible')

    def snap(name, full=True):
        page.mouse.move(0, 0)
        page.evaluate("window.scrollTo(0,0)")
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(100)
        assert not find("#key").count() or find("#key").input_value() == ""
        assert key not in page.content()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        if options.capture:
            output.mkdir(parents=True, exist_ok=True)
            page.screenshot(
                path=output / (name + ".png"), full_page=full, animations="disabled"
            )
        if options.axe:
            if not page.evaluate("typeof axe !== 'undefined'"):
                page.evaluate(options.axe.read_text())
            result = page.evaluate("""async () => (await axe.run(document, {runOnly:{
              type:'tag',values:['wcag2a','wcag2aa','wcag21aa']}})).violations
              .map(v=>[v.id, v.nodes.slice(0,3).map(n=>n.target)])""")
            if result:
                print("Accessibilité", name, result, flush=True)
                errors.append("accessibilité")
        print("Vue vérifiée", name, flush=True)

    def login():
        page.fill("#key", key)
        page.press("#key", "Enter")
        find("header").wait_for()
        assert not find("#key").count()

    page.goto(url)
    if live:
        assert page.evaluate("document.fonts.ready.then(()=>document.fonts.check('16px \"DM\"'))")
        assert ("/assets/logo.svg", 200) in responses
    find("#connection .online").wait_for()
    snap("01_connexion")
    assert find("#key").get_attribute("type") == "password"
    page.focus("#key")
    page.keyboard.press("Tab")
    assert find("[data-act=reveal]").evaluate("node=>node.matches(':focus-visible')")
    page.keyboard.press("Enter")
    assert find("#key").get_attribute("type") == "text"
    act("reveal")
    act("help")
    page.keyboard.press("Escape")
    page.fill("#key", "invalide")
    click("#access")
    find("#login-error [role=alert]").wait_for()
    assert ("/api/v1/model/info", 401) in responses
    login()
    find(".welcome").wait_for()
    snap("02_session_vide")
    click("header [data-act=menu]")
    find(".mini").wait_for()
    click("header [data-act=menu]")
    nav("classification")
    snap("03_classification")
    page.fill("#input", "x" * 10001)
    click("#send")
    find(".alert").wait_for()
    assert len(find("#input").input_value()) == 10001
    act("clear")
    page.select_option("#sample", "Prêt immobilier")
    with page.expect_response(url + "/api/v1/predict") as response:
        click("#send")
    data = response.value.json()
    find(".result").wait_for()
    assert data["category"] == "Prêt immobilier"
    assert find(".scores b").count() == 3
    for i, c in enumerate(data["top3"]):
        assert c["category"] in find(".scores > div").nth(i).inner_text()
        assert (
            abs(
                float(
                    find(".scores b")
                    .nth(i)
                    .inner_text()
                    .split("%")[0]
                    .replace(",", ".")
                )
                - 100 * c["score"]
            )
            < 0.006
        )
    click("#send")
    assert responses.count(("/api/v1/predict", 200)) == 1
    snap("04_resultat")
    page.fill("#input", AMBIGUOUS)
    click("#send")
    find(".result .warning").first.wait_for()
    snap("05_relecture")
    nav("lot")
    page.go_back()
    find(".result").wait_for()
    page.go_forward()
    find("#file").wait_for(state="attached")
    assert responses.count(("/api/v1/predict", 200)) == 2
    with page.expect_download() as dl:
        click("a[download]")
    template = dl.value.path().read_bytes()
    assert template == (ROOT / "web/exemple.csv").read_bytes()
    page.set_input_files(
        "#file", {"name": "vide.csv", "mimeType": "text/csv", "buffer": b""}
    )
    find(".alert").wait_for()
    page.set_input_files("#file", ROOT / "web/exemple.csv")
    find("#row7").wait_for()
    act("add")
    page.fill("#row8", "Payment problem with my bank account and mortgage.")
    find('[data-act="drop-row"]').last.click()
    assert find(".edit").count() == 8
    with page.expect_response(url + "/api/v1/predict/batch") as response:
        click("#send")
    find("#batch-result").wait_for()
    records = response.value.json()["results"]
    assert len({r["category"] for r in records}) == 8
    assert find("#batch-result tbody tr").count() == 8
    snap("06_lot")
    with page.expect_download() as dl:
        act("export")
    lines = list(
        csv.DictReader(io.StringIO(dl.value.path().read_text(encoding="utf-8-sig")))
    )
    assert [r["catégorie"] for r in lines] == [r["category"] for r in records]
    assert key not in str(lines)
    nav("tableau")
    assert find(".metric strong").first.inner_text() == "10"
    assert find(".bars b").count() == 8 and find(".ring").count() == 1
    snap("07_tableau")
    nav("assistant")
    find("[data-act=suggest]").nth(2).click()
    page.press("#question", "Enter")
    find(".bot summary").first.click(timeout=133000)
    source = find(".bot details").first
    source.locator("p").wait_for(state="visible")
    assert source.evaluate("node=>node.open")
    assert "V3" in source.inner_text() and "7 jours" in source.inner_text()
    assert ("Réponse générée" if live else "Extrait direct") in find(".bot").inner_text()
    snap("08_assistant")
    assert source.evaluate("node=>node.open")
    page.fill("#question", "Quel est le délai de livraison ?")
    click("#assistant button")
    find(".bot .warning").wait_for(timeout=133000)
    assert not find(".bot").last.locator("details").count()
    act("new")
    assert not find(".bubble").count()
    page.select_option("#chat", "0")
    assert find(".bubble").count() == 4
    nav("historique")
    snap("09_historique")
    page.fill("[data-filter=query]", "mortgage")
    assert find("tbody tr").count() == 2
    page.fill("[data-filter=query]", "")
    page.select_option("[data-filter=status]", "true")
    assert find("tbody tr").count() == 1
    page.select_option("[data-filter=status]", "")
    page.select_option("[data-filter=category]", "Carte bancaire")
    assert find("tbody tr").count() == 1
    page.select_option("[data-filter=category]", "")
    page.select_option("[data-filter=sort]", "low")
    find("[data-act=details]").first.click()
    find("dialog .result").wait_for()
    page.keyboard.press("Escape")
    with page.expect_download() as dl:
        act("export")
    assert len(list(csv.reader(io.StringIO(dl.value.path().read_text())))) == 11
    nav("performances")
    assert find(".matrix td").count() == 64 and find(".threshold").count() == 6
    snap("10_performances")
    nav("parametres")
    snap("11_parametres")
    act("probe")
    find("#notice").get_by_text("Connexion à l’API vérifiée.").wait_for()
    click("[data-key=dark]")
    nav("classification")
    page.wait_for_selector("#notice:empty", state="attached", timeout=5500)
    snap("12_sombre")
    for width in [1440, 1280, 1024, 768, 390, 375]:
        page.set_viewport_size({"width": width, "height": 844})
        for scheme in ["dark", "light"]:
            if page.get_attribute("html", "data-theme") != scheme:
                act("theme")
            for view in VIEWS:
                nav(view)
                assert page.evaluate(
                    "document.documentElement.scrollWidth<=innerWidth"
                ), view
                if (
                    width == 390
                    and scheme == "light"
                    and view
                    in (
                        "tableau",
                        "classification",
                        "assistant",
                        "performances",
                        "historique",
                        "lot",
                    )
                ):
                    if view == "assistant":
                        page.select_option("#chat", "1")
                        find("[data-act=suggest]").first.click()
                        page.press("#question", "Enter")
                        find(".bot .badge").first.wait_for(timeout=133000)
                    snap("13_mobile_" + view)
        print("Largeur", width, "· 7 pages × 2 thèmes", flush=True)
    nav("assistant")
    page.select_option("#chat", "0")
    act("erase")
    act("confirm")
    assert not find(".bubble").count()
    nav("lot")
    page.evaluate("""() => {
      const dt=new DataTransfer()
      dt.items.add(new File(['text\\nMy student loan balance is wrong.'],'test.csv'))
      document.querySelector('#drop').dispatchEvent(new DragEvent('drop',{bubbles:true,dataTransfer:dt}))
    }""")
    act("confirm")
    find("#row1").wait_for(state="detached")
    click("#send")
    find("#batch-result").wait_for()
    nav("historique")
    act("next")
    assert find("tbody tr").count() == 1
    act("remove")
    act("confirm")
    assert find("tbody tr").count() == 10
    act("wipe")
    act("confirm")
    assert not find("tbody tr").count()
    nav("classification")
    page.fill("#input", AMBIGUOUS)
    click("#send")
    find(".result").wait_for()
    nav("parametres")
    click("#content [data-act=logout]")
    act("confirm")
    find("#key").wait_for()
    assert AMBIGUOUS not in page.content()
    assert page.evaluate(
        "Object.keys(localStorage).every(k=>k==='theme') && !sessionStorage.length"
    )
    assert not find("#key").input_value()
    page.go_back()
    assert not find("#key").input_value() and not find("header").count()
    page.goto(url)
    find("#key").wait_for()
    assert not any(path in ["/ask", "/predict"] for path, _ in responses)
    assert not outside and not errors, errors
    for w in [1440, 1280, 1024, 768, 390, 375]:
        page.set_viewport_size({"width": w, "height": 844})
        for scheme in ["dark", "light"]:
            if page.get_attribute("html", "data-theme") != scheme:
                act("theme")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            if w == 375 and scheme == "light":
                page.wait_for_selector("#notice:empty", state="attached", timeout=5500)
                snap("14_mobile_connexion")
    login()
    find(".welcome").wait_for()
    nav("classification")
    assert not find("#input").input_value()
    nav("lot")
    assert not find(".edit").count()
    nav("assistant")
    assert not find(".bubble").count()
    # La route v1 accepte réellement 10 000 caractères, au-delà du plafond historique.
    nav("classification")
    page.fill("#input", ("My mortgage payment was charged twice. " * 300)[:9999] + ".")
    with page.expect_response(url + "/api/v1/predict") as response:
        click("#send")
    assert response.value.status == 200
    find(".result").wait_for()
    # Simuler une réponse retardée et deux validations synchrones.
    nav("classification")
    page.fill("#input", AMBIGUOUS)
    delayed = []
    page.route(url + "/api/v1/predict", lambda req: delayed.append(req))
    page.evaluate(
        "() => {for(let i=0;i<2;i++)document.querySelector('#classification').requestSubmit()}"
    )
    find("#send:disabled").wait_for()
    nav("parametres")
    act("change")
    act("confirm")
    find("#key").wait_for()
    assert len(delayed) == 1
    # L'annulation peut précéder la fin du transport.
    delayed[0].abort()
    login()
    find(".welcome").wait_for()
    assert AMBIGUOUS not in page.content()
    assert not outside and not errors, errors
    print("Parcours réussis · zéro erreur JS ou appel externe · session effacée")
    browser.close()


if __name__ == "__main__":
    os.environ.pop("DEBUG", None)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", action="store_true")
    parser.add_argument(
        "--axe", type=Path, help="Script axe-core local de confiance, facultatif"
    )
    options = parser.parse_args()
    try:
        config = Settings(key=secrets.token_hex(32))
        with server(config) as (url, _, _), sync_playwright() as p:
            exercise(p, url, config.key, options)
    except Exception as exc:  # noqa: BLE001 — filtrer toute trace contenant la clé
        # Pas de trace Playwright, qui pourrait contenir la valeur de saisie.
        tb = exc.__traceback__
        while tb.tb_next and tb.tb_next.tb_frame.f_code.co_filename == __file__:
            tb = tb.tb_next
        sys.exit(f"Contrôle UI interrompu ligne {tb.tb_lineno} ({type(exc).__name__})")
