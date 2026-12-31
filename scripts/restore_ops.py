"""Restauration locale depuis l’index Git, sans changer l’arbre de travail."""

from pathlib import Path
import os, sys, shutil, tempfile, subprocess, json, argparse
from datetime import datetime, timezone
from manifest import verify, sha

ROOT = Path.cwd()
STORE = Path(os.environ["RECLAML_DVC_STORE"]).expanduser().resolve() if "RECLAML_DVC_STORE" in os.environ else Path.home() / ".local/share/reclaml/dvc"


def restore(fit=False):
    if not STORE.is_dir() or STORE.is_symlink():
        raise ValueError("Stockage mac absent")
    items = [r for r in verify()["resources"] if r["versioning"] == "DVC"]
    record = dict(
        at=datetime.now(timezone.utc).isoformat(),
        tree=subprocess.check_output(["git", "write-tree"], text=True).strip(),
        remote_bytes=sum(p.stat().st_size for p in STORE.rglob("*") if p.is_file()),
        files=len(items),
        bytes=sum(r["bytes"] for r in items),
    )
    with tempfile.TemporaryDirectory(prefix="reclaml-") as tmp:
        work = Path(tmp) / "copy"
        subprocess.run(
            ["git", "clone", "--quiet", "--no-hardlinks", "--no-checkout", ".", work],
            check=True,
        )
        subprocess.run(
            ["git", "checkout-index", "-a", "--prefix=" + str(work) + "/"], check=True
        )
        for venv in (".venv-api", ".venv-ops"):
            (work / venv).symlink_to(ROOT / venv, target_is_directory=True)
        env = {
            **os.environ,
            "DVC_NO_ANALYTICS": "1",
            "RECLAML_API_PYTHON": str(work / ".venv-api/bin/python"),
        }
        for k in ("PYTHONPATH", "API_KEY", "VIRTUAL_ENV", "GIT_DIR", "GIT_WORK_TREE"):
            env.pop(k, None)

        def run(*args):
            return subprocess.check_output(args, cwd=work, env=env, text=True).strip()

        def dvc(*args):
            return run(".venv-ops/bin/dvc", *args)

        assert not (work / ".dvc/cache").exists() and not (work / ".env").exists()
        assert not any((work / r["path"]).exists() for r in items)
        dvc("remote", "add", "-d", "--local", "mac", str(STORE))
        print(dvc("pull", "-r", "mac"), flush=True)
        for r in items:
            p = work / r["path"]
            assert (
                p.stat().st_size == r["bytes"]
                and sha(p) == r["sha256"]
                and not p.samefile(ROOT / r["path"])
            )
        record["matched"] = len(items)
        run(".venv-api/bin/python", "scripts/run_phase3.py", "verify")
        run(".venv-api/bin/python", "scripts/verify_phase6.py")
        record["status"] = json.loads(dvc("status", "--json"))
        assert not record["status"]
        record["tracking"] = json.loads(
            run(".venv-ops/bin/python", "scripts/verify_mlops.py")
        )
        record["pipeline"] = json.loads((work / "reports/ops/metrics.json").read_text())
        if fit:
            target = work / ".reproduction"
            target.mkdir()
            (target / "isolated").touch()
            print("Ajustement logistique unique dans la copie", flush=True)
            run(".venv-api/bin/python", "scripts/pipeline_ops.py", "refit")
            record["refit"] = json.loads((target / "refit.json").read_text())
            out = ROOT / ".ops/refits" / record["refit"]["sha256"]
            if not out.exists():
                shutil.copytree(target, out)
    verify()
    record["main_unchanged"] = True
    return record


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Assertions désactivées")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fit", action="store_true")
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    if args.output and args.output.exists():
        sys.exit("Choisir un nouveau fichier")
    result = restore(args.fit)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.output:
        with args.output.open("x") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
            f.write("\n")
