"""Créer ou renouveler la clé locale sans jamais l'imprimer."""

import argparse
import os
import re
import secrets
from pathlib import Path
from tempfile import NamedTemporaryFile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--rotate", action="store_true", help="Invalider l’ancienne clé locale au redémarrage"
    )
    args = parser.parse_args()
    path = Path(__file__).resolve().parents[1] / ".env"
    if path.is_symlink():
        raise SystemExit("Lien symbolique refusé pour le fichier de configuration.")
    if "API_KEY" in os.environ:
        if args.rotate:
            raise SystemExit("La variable du processus est prioritaire. Renouvelez-la à sa source.")
        print("Authentification par l’environnement du processus.")
        return
    os.umask(0o077)
    lines = path.read_text().splitlines(keepends=True) if path.exists() else []
    lines_with_key = [
        i for i, line in enumerate(lines) if re.match(r"^\s*(?:export\s+)?API_KEY\s*=", line)
    ]
    if len(lines_with_key) > 1:
        raise SystemExit("Définitions multiples de la clé. Vérifiez le fichier local.")
    if lines_with_key and not args.rotate and lines[lines_with_key[0]].split("=", 1)[1].strip():
        path.chmod(0o600)
        print("Clé locale existante conservée.")
        return
    entry = "API_KEY=" + secrets.token_hex(32) + "\n"
    if lines_with_key:
        lines[lines_with_key[0]] = entry
    else:
        lines.insert(0, entry)
    with NamedTemporaryFile(mode="w", dir=path.parent, prefix=".env.", delete=False) as f:
        f.writelines(lines)
    os.replace(f.name, path)
    print("Clé locale générée. Redémarrez le service pour la prendre en compte.")


if __name__ == "__main__":
    main()
