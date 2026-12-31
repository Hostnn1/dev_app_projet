"""Même traitement en apprentissage et en production."""
import re

def clean(text):
    # Un bloc contenant @ ne peut commencer qu’en début de mot. Éviter
    # les recherches répétées sur chaque suffixe d’une longue chaîne.
    text = re.sub(r"https?://\S+|(?<!\S)\S+@\S+", " ", text.lower())
    return " ".join(t for t in re.findall(r"[a-z]{2,}", text) if set(t) != {"x"})
