from pathlib import Path
import hashlib,shutil,sys
src=Path(sys.argv[1]).expanduser() if len(sys.argv)>1 else Path("data/raw/complaints.zip")
dest=Path('data/raw/complaints.zip')
dest.parent.mkdir(parents=True,exist_ok=True)
if not dest.exists():
    if not src.is_file():
        sys.exit("Archive introuvable. Indiquez le chemin entre guillemets après le nom du script.")
    with src.open("rb") as f, dest.open("xb") as g:
        shutil.copyfileobj(f,g)
with dest.open('rb') as f:
    digest=hashlib.file_digest(f,"sha256").hexdigest()
if digest!="a2ee5d14aae1dba483e70ae94a96af7f401a09fb1011028f44bc59a32138f453":
    sys.exit("Le ZIP diffère de la version entraînée. Contrôlez sa provenance et ses colonnes.")
print("Archive Kaggle conforme.")
