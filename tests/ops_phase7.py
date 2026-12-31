"""Intégration MLOps, Python 3.11. Lectures seules sur le serveur de démonstration."""

import sys, unittest, subprocess, json, hashlib, copy, os
from pathlib import Path
import yaml
from dotenv import dotenv_values

sys.path.insert(0, str(Path("scripts").resolve()))
from manifest import verify, sha
from ops_runs import plans, read, digest, NAME
from track import catalog, check_files, client, consistency
from verify_mlops import registry
from restore_ops import restore


def pointer_files():
    return [
        Path(k)
        for k in (
            "models/classifier.joblib.dvc",
            "data/raw/complaints.zip.dvc",
            "models/experiments/phase3.dvc",
        )
    ]


class Provenance(unittest.TestCase):
    def test_yaml(self):
        graph = yaml.safe_load(Path("dvc.yaml").read_text())["stages"]
        lock = yaml.safe_load(Path("dvc.lock").read_text())["stages"]
        self.assertEqual(graph.keys(), lock.keys())
        for name, stage in graph.items():
            self.assertEqual(stage["cmd"], lock[name]["cmd"])
            self.assertTrue(stage["cmd"].startswith(".venv-api/bin/python "))
            self.assertEqual(
                set(stage["deps"]), {i["path"] for i in lock[name]["deps"]}
            )
            self.assertTrue(all(Path(dep).exists() for dep in stage["deps"]))
        env = dict(os.environ, DVC_NO_ANALYTICS="1")
        dag = subprocess.check_output(
            [".venv-ops/bin/dvc", "dag", "--dot"], env=env, text=True
        )
        for p in pointer_files():
            self.assertIn(str(p), dag)

    def test_pointers(self):
        files = set()
        for ptr in pointer_files():
            meta = yaml.safe_load(ptr.read_text())["outs"][0]
            target = ptr.parent / meta["path"]
            paths = list(target.rglob("*")) if target.is_dir() else [target]
            self.assertTrue(files.isdisjoint(paths))
            files.update(paths)
            self.assertEqual(sum(f.stat().st_size for f in paths), meta["size"])
            self.assertTrue(
                all(
                    subprocess.run(["git", "check-ignore", "-q", str(p)]).returncode
                    == 0
                    for p in paths
                )
            )
        self.assertEqual(
            files,
            {
                Path(r["path"])
                for r in verify()["resources"]
                if r["versioning"] == "DVC"
            },
        )

    def test_private(self):
        key = dotenv_values(".env").get("API_KEY")
        for p in (
            subprocess.check_output(["git", "ls-files", "-z"])
            .decode()
            .strip("\0")
            .split("\0")
        ):
            self.assertFalse(
                p.startswith(
                    (".env/", "mlruns/", ".ops/", ".venv", ".rag-cache/", ".dvc/cache/")
                )
            )
            if p in ("distribution/candidate.joblib", "distribution/classifier.joblib"):
                from scripts.release_check import models
                models()
                continue
            self.assertFalse(p.endswith((".joblib", ".zip", ".sqlite", ".db", ".npz")))
            self.assertNotIn(p, [".env", ".dvc/config.local"])
            if key and key.encode() in Path(p).read_bytes():
                self.fail("Secret détecté dans " + p)

    def test_parameters(self):
        params = yaml.safe_load(Path("params.yaml").read_text())
        d = read("phase3_results")
        chosen = next(r for r in d["runs"] if r["id"] == d["selection"]["candidate"])
        for k, v in params["classifier"].items():
            self.assertEqual(v, chosen["params"][k])
        for k, v in params["tfidf"].items():
            self.assertEqual(v, chosen["vectorizer"][k])
        self.assertEqual(params["rag"], read("phase6_selection")["config"])
        self.assertEqual(read("ops/partitions")["sizes"], [84000, 18000, 18000])

    def test_import_values(self):
        items = {r["name"]: r for r in plans()}
        phase = read("phase3_results")
        for run in phase["runs"]:
            logged = items[run["id"]]
            self.assertEqual(
                logged["metrics"]["val_f1_macro"], run["validation"]["f1_macro"]
            )
            self.assertEqual(
                "test_accuracy" in logged["metrics"],
                run["id"] == phase["selection"]["candidate"],
            )
            self.assertEqual(
                logged["params"]["artifact_sha256"], sha(run["artifact"]["path"])
            )
        self.assertEqual(sum(x["group"] == 3 for x in items.values()), 15)
        self.assertEqual(
            items["Génération · Qwen2.5 3B"]["metrics"]["document_decisions"], 33
        )
        self.assertEqual(items["Génération · Qwen2.5 3B"]["metrics"]["valid"], 30)

    def test_identity(self):
        a = list(plans())
        self.assertEqual(len({digest(p) for p in a}), 53)
        self.assertEqual([digest(x) for x in a], [digest(x) for x in plans()])
        change = copy.deepcopy(a[0])
        change["metrics"]["val_accuracy"] = 0
        self.assertNotEqual(digest(a[0]), digest(change))


class Tracking(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = catalog()

    def test_no_duplicates(self):
        self.assertEqual(len(self.entries), 53)
        self.assertEqual(len({r.info.run_id for r, _, _ in self.entries}), 53)
        self.assertTrue(all(not created for _, _, created in self.entries))

    def test_detect_corruption(self):
        r, p, _ = self.entries[0]
        sample = copy.deepcopy(p)
        sample["params"]["seed"] = "43"
        with self.assertRaises(ValueError):
            consistency(r, sample)

    def test_artifacts(self):
        for r, p, _ in self.entries:
            check_files(r, p)

    def test_aliases(self):
        for alias, name in [
            ("champion", "LogisticRegression-CV"),
            ("baseline", "SGD-log"),
        ]:
            version = client.get_model_version_by_alias(NAME, alias)
            self.assertEqual(client.get_run(version.run_id).info.run_name, name)

    def test_predictions(self):
        for r in registry(self.entries).values():
            self.assertEqual(r["observed_top1"], 8)
            self.assertLess(r["max_score_gap"], 1e-12)
            self.assertEqual(r["examples"], 17)

    def test_isolated_pull(self):
        evidence = restore()
        self.assertEqual(evidence["matched"], 26)
        self.assertEqual(evidence["status"], {})
        self.assertTrue(evidence["main_unchanged"])
