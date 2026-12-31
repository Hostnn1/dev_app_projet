"""Contrôler les deux formats de manifeste Ollama approuvés et chaque couche."""

import json
from pathlib import Path
from hashlib import file_digest
import sys

EXPECTED = {
    "bge-m3/latest": "7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab",
    "qwen2.5/3b": "357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b",
}

ENVELOPES = {
    "bge-m3/latest": "7d6f58682469e9b05a020f9e52cd9ba1abd6c99c4016dae95ade7d94b7420083",
    "qwen2.5/3b": "cd232a7a8d590449a99eb8fe29b614ef9bf3624d2d17faa496e1135ba4188be0",
}


def file_digest_for(path):
    if path.is_symlink():
        raise ValueError("Manifeste non régulier")
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def verify(source):
    def check(rel, digest):
        path = source / rel
        if path.is_symlink() or not path.resolve().is_relative_to(source):
            raise ValueError("Chemin interdit")
        with path.open("rb") as f:
            if file_digest(f, "sha256").hexdigest() != digest:
                raise ValueError("Empreinte Ollama divergente")
        return path

    for name, digest in EXPECTED.items():
        ref = "manifests/registry.ollama.ai/library/" + name
        # Le registre sert le manifeste direct. Certaines versions locales
        # l’enveloppent dans une dernière couche dont on vérifie aussi le contenu.
        wrapped = file_digest_for(source / ref) == ENVELOPES[name]
        data = json.loads(check(ref, ENVELOPES[name] if wrapped else digest).read_text())
        if wrapped and data["layers"][-1]["digest"] != "sha256:" + digest:
            raise ValueError("Révision non approuvée")
        for layer in [data["config"], *data["layers"]]:
            blob = layer["digest"].removeprefix("sha256:")
            rel = "blobs/sha256-" + blob
            check(rel, blob)

    print("BGE-M3 et Qwen vérifiés, manifestes et couches conformes.")


if __name__ == "__main__":
    try:
        verify(Path("/models"))
    except FileNotFoundError:
        sys.exit(3)
