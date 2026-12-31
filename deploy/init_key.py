"""Initialisation exclusive dans un volume Docker privé et sans réseau."""
from pathlib import Path
import os
import secrets

root = Path("/run/secrets")
key = root / "api_key"
os.umask(0o077)
if not key.exists():
    with key.open("x") as stream:
        stream.write(secrets.token_hex(32))
    key.chmod(0o400)
    os.chown(key, 10001, 10001)
elif key.is_symlink() or key.stat().st_uid != 10001 or key.stat().st_mode & 0o077:
    raise SystemExit("Permissions du secret inattendues")
