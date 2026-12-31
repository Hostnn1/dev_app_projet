"""Audit sans affichage des valeurs. Lecture de l’index ou de l’archive extraite."""
from pathlib import Path
import hashlib
import json
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MODEL_PATHS = ("models/classifier.joblib", "models/experiments/phase3/candidate.joblib")
DENY = re.compile(
    rb"(?i)(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[\w]{40,}|sk-[\w-]{35,}|"
    rb"(?-i:AKIA[A-Z0-9]{16})|-----BEGIN [A-Z ]*PRIVATE KEY-----|/Users/[\w. -]+/|"
    rb"[A-Z]:\\+Users\\+[^\\]+\\+|/home/[\w. -]+/|"
    rb"(?:api_key|x-api-key|password|authorization|secret|token)[\"']?\s*[:=]\s*[\"']?(?:bearer )?[A-Za-z0-9._/-]{20,})"
)

def require(check, path):
    if not check:
        raise SystemExit("Contrôle refusé pour " + str(path))

def models(install=False):
    lines = (ROOT / "deploy/models.sha256").read_text().splitlines()
    require(len(lines) == 2, "manifeste")
    for rel, line in zip(MODEL_PATHS, lines, strict=True):
        sha, target = line.split()
        require(target == rel and sha in (ROOT / "src/ml_service.py").read_text(), rel)
        src = ROOT / "distribution" / Path(rel).name
        require(not src.is_symlink() and hashlib.sha256(src.read_bytes()).hexdigest() == sha, rel)
        if install:
            dest = ROOT / rel
            require(dest.resolve() == dest, rel)
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                with dest.open("xb") as f:
                    f.write(src.read_bytes())
            require(hashlib.sha256(dest.read_bytes()).hexdigest() == sha, rel)

def scan():
    index = (ROOT / ".git").exists()
    if index:
        paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")[:-1]
    else:
        paths = [f.relative_to(ROOT).as_posix() for f in ROOT.rglob("*") if f.is_file()]
    approved = {"distribution/" + Path(f).name for f in MODEL_PATHS}
    require(approved.issubset(paths), "distribution")
    for rel in paths:
        f = ROOT / rel
        require(not f.is_symlink() and not set(f.parts[len(ROOT.parts):]).intersection(
            {".env.docker", ".ops", ".rag-cache", ".codex", ".git", "mlruns", "mlartifacts", "__pycache__"}), rel)
        require(not re.search(r"(^|/)(\.env(?!\.example$)|\.venv|\.DS_Store|id_rsa|AGENTS.md|GUIDE_CODEX|\.dvc/(tmp|cache|config\.local))|\.(zip|tar|sqlite3?|db|pem|key|log|pyc|pkl|npz)$", rel, re.I), rel)
        require(not rel.startswith("data/") or rel.endswith(".dvc"), rel)
        require(not rel.endswith(".joblib") or rel in approved, rel)
        raw = f.read_bytes()
        if index:
            require(raw == subprocess.check_output(["git","show",":"+rel],cwd=ROOT), rel)
        if f.suffix in {".png", ".woff2", ".jpg", ".joblib"}:
            continue
        require(not DENY.search(raw), rel)
        if f.suffix == ".ipynb":
            for c in json.loads(raw)["cells"]:
                for o in c.get("outputs", []):
                    require(o["output_type"] != "error", rel)
                    require(not DENY.search(json.dumps(o,ensure_ascii=False).encode()), rel)
    print(len(paths), "fichiers contrôlés. Deux modèles conformes.")

if __name__ == "__main__":
    models("--install" in sys.argv)
    if "--scan" in sys.argv:
        scan()
