"""Captures de la véritable interface locale dans un profil Chrome temporaire."""

import csv
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:5001"
OUT = Path("reports/screenshots/phase7")
with Path("reports/mlflow_runs.csv").open() as f:
    rows = {r["name"]: r for r in csv.DictReader(f)}


def exercise(page):
    page.set_default_timeout(6000)
    page.route(
        "**/*",
        lambda r: r.continue_() if r.request.url.startswith(BASE + "/") else r.abort(),
    )

    def label(name):
        return page.get_by_text(name, exact=True).first

    def go(path):
        page.goto(BASE + "/#/" + path)
        page.wait_for_timeout(1100)

    def snap(name):
        page.mouse.move(12, 6)
        page.wait_for_timeout(500)
        text = page.locator("body").inner_text()
        assert all(
            token not in text
            for token in ("/Users/", "API_KEY=", "X-API-Key:", "Error loading")
        )
        print(name, flush=True)
        page.screenshot(path=OUT / (name + ".png"))

    def columns(names):
        label("Columns").click()
        for name in ["Dataset", "Source", "Models", *names]:
            page.get_by_placeholder("Search columns").fill(name)
            page.wait_for_timeout(250)
            page.get_by_text(name, exact=True).last.click()
        page.keyboard.press("Escape")
        page.mouse.click(888, 87)

    go("experiments")
    page.mouse.click(1523, 36)
    label("Model training").click()
    page.wait_for_timeout(450)
    go("experiments")
    exp = {}
    for name in {r["experiment"] for r in rows.values()}:
        exp[name] = (
            page.get_by_role("link", name=name, exact=True)
            .get_attribute("href")
            .split("/")[-1]
        )
    snap("01_experiences")

    def route(name):
        return "experiments/" + exp[rows[name]["experiment"]] + "/runs"

    def run(name):
        go(route(name) + "/" + rows[name]["run_id"])

    lr = "LogisticRegression-CV"
    go(route(lr))
    columns(["val_accuracy", "val_f1_macro", "fit_s", "inference_ms", "tfidf_features"])
    snap("02_classification")
    for name in (lr, "SGD-CV", "LogisticRegression"):
        node = label(name)
        node.scroll_into_view_if_needed()
        y = node.bounding_box()["y"]
        page.mouse.click(238, y + 8)
        page.wait_for_timeout(300)
    label("Compare").click()
    page.wait_for_timeout(1000)
    snap("03_comparaison")
    run(lr)
    snap("04_metriques")
    page.get_by_placeholder("Search parameters").first.scroll_into_view_if_needed()
    page.mouse.move(1350, 861)
    page.mouse.wheel(0, 425)
    page.wait_for_timeout(400)
    page.get_by_text("C", exact=True).last.scroll_into_view_if_needed()
    snap("05_parametres")
    label("Artifacts").click()
    page.wait_for_timeout(650)
    label("figures").click()
    page.wait_for_timeout(250)
    label("05_confusion_brute.png").click()
    page.wait_for_timeout(600)
    snap("06_artefacts")
    go("models/ReclaML_Classifier")
    page.get_by_text("champion").first.wait_for()
    snap("07_registre")
    page.get_by_text("Version 2").first.click()
    page.wait_for_timeout(750)
    snap("08_champion")
    name = "Recherche · semantic"
    go(route(name))
    columns(
        [
            "test_hit1",
            "test_hit3",
            "test_recall3",
            "test_rr",
            "test_exact",
            "test_abstention",
        ]
    )
    snap("09_recherches")
    run(name)
    snap("10_semantique")
    run("Génération · Qwen2.5 3B")
    snap("11_generation")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_page(
            viewport={"width": 1560, "height": 990},
            locale="fr-FR",
            device_scale_factor=1.5,
        )
        exercise(page)
        browser.close()
