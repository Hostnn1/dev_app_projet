"""Entrée du conteneur. La clé est lue en mémoire, hors configuration Docker."""
from pathlib import Path
import os
import uvicorn

if __name__ == "__main__":
    os.environ["API_KEY"] = Path("/run/secrets/api_key").read_text().strip()
    from src.api import app

    del os.environ["API_KEY"]
    uvicorn.run(app, host="0.0.0.0", port=8000, access_log=False,
                proxy_headers=False, log_level="critical")
