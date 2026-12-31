"""Exécuter le notebook de phase 2 et publier ses seuls résultats agrégés."""
import os
import sys
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
local = ROOT / ".jupyter-local"
local.mkdir(exist_ok=True, mode=0o700)
for variable in ("JUPYTER_RUNTIME_DIR", "MPLCONFIGDIR", "IPYTHONDIR", "JUPYTER_CONFIG_DIR"):
    os.environ[variable] = str(local / variable.lower())

import nbformat
from nbclient import NotebookClient
from traitlets.config import Config


def report(nb):
    sections = []
    for cell in nb.cells:
        if cell.cell_type == "markdown":
            sections.append(cell.source)
            continue
        for out in cell.outputs:
            if out.output_type == "stream" and out.name == "stderr":
                # Un premier lancement de Matplotlib peut annoncer son cache de polices.
                if "Matplotlib is building the font cache" in out.text:
                    continue
            if out.output_type != "display_data":
                raise ValueError("Sortie inattendue, vérifier la cellule " + cell.id)
            if "text/markdown" in out.data:
                sections.append(out.data["text/markdown"])
            elif "image/png" in out.data:
                name = out.metadata["phase2"]
                path = f"figures/phase2/{name}.png"
                assert (ROOT / "reports" / path).is_file()
                sections.append(f"![{name[3:].replace('_', ' ')}]({path})")
            else:
                raise ValueError("Sortie non reconnue")
    sections.append("""## Reproduire cette analyse

Depuis la racine de ReclaML avec Python 3.14 et l’archive originale disponible localement, utiliser un environnement isolé.

```bash
python3.14 -m venv .venv-eda
.venv-eda/bin/python -m pip install -r requirements-eda.txt
.venv-eda/bin/python scripts/run_eda.py
.venv-eda/bin/python -m jupyter lab notebooks/01_EDA_Preprocessing.ipynb
```

Le [notebook exécuté](../notebooks/01_EDA_Preprocessing.ipynb) contient les calculs et leurs sorties. Le [module de lecture](../scripts/eda_phase2.py) effectue le profilage. Le script de reproduction reconstruit ce document et les sept PNG à 300 ppp. Les données brutes ne sont ni extraites ni copiées dans les livrables.""")
    return "\n\n".join(sections) + "\n"


def main():
    path = ROOT / "notebooks/01_EDA_Preprocessing.ipynb"
    nb = nbformat.read(path, as_version=4)
    # Ne jamais journaliser les variables ou une ligne CSV en cas d'exception.
    def progress(cell, cell_index, **kwargs):
        if cell.cell_type == "code":
            print(f"Cellule {cell_index + 1}/{len(nb.cells)}", flush=True)
    # Un socket local court évite d'ouvrir des ports TCP et respecte la limite macOS.
    with chdir(ROOT), TemporaryDirectory(dir=".jupyter-local") as work:
        cfg = Config()
        cfg.KernelManager.transport = "ipc"
        cfg.KernelManager.ip = str(Path(work).relative_to(ROOT) / "kernel")
        client = NotebookClient(nb, config=cfg, timeout=900, kernel_name="python3",
                                record_timing=False, allow_errors=False)
        client.on_cell_start = progress
        try:
            client.execute(cwd=str(ROOT))
        except Exception as exc:
            sys.exit(f"Exécution interrompue ({type(exc).__name__}). Consulter la dernière cellule indiquée.")
    nbformat.validate(nb)
    nbformat.write(nb, path)
    text = report(nb)
    (ROOT / "reports/phase2_eda.md").write_text(text, encoding="utf-8")
    print("Notebook et rapport enregistrés.")


if __name__ == "__main__":
    main()
