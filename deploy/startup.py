"""Du lancement d'un processus Uvicorn à /ready. Même protocole sous Linux et macOS."""

import json, os, socket, subprocess, time, sys, secrets
from urllib.request import build_opener, ProxyHandler

opener = build_opener(ProxyHandler({}))
values = []
for i in range(5):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = dict(os.environ, API_KEY=secrets.token_hex(32), RECLAML_MODEL="logistic")
    t = time.perf_counter()
    child = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "src.api:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--no-access-log",
            "--log-level",
            "critical",
        ],
        env=env,
        stdout=subprocess.DEVNULL,
    )
    try:
        while child.poll() is None and time.perf_counter() - t < 15:
            try:
                with opener.open(f"http://127.0.0.1:{port}/ready", timeout=0.3) as r:
                    if json.load(r)["version"] == "32df0cd2539f":
                        values.append(1000 * (time.perf_counter() - t))
                        break
            except OSError:
                time.sleep(0.01)
        else:
            raise RuntimeError("Démarrage impossible")
    finally:
        child.terminate()
        child.wait(timeout=8)
print(json.dumps(values))
