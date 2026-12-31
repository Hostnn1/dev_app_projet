"""Intégration explicite, avec Ollama et les deux modèles réels, sans doublure."""

import unittest
from dataclasses import replace

import numpy as np

from src import rag, rag_index as idx, retrieval
from src.config import RagConfig
from src.schemas import QUESTION

CFG = RagConfig.load()


class Integration(unittest.TestCase):
    def test_bge(self):
        values = idx.embed(CFG, ["suivi du dossier", "ma plainte"], CFG.embed_timeout)
        self.assertEqual(values.shape, (2, 1024))
        np.testing.assert_allclose(np.linalg.norm(values, axis=1), 1, atol=1e-5)
        self.assertFalse(np.allclose(values[0], values[1]))

    def test_recherche(self):
        for method in ("semantic", "hybrid"):
            r = retrieval.rank(
                "Je veux arrêter mon forfait Plus, comment procéder ?",
                CFG,
                method,
                strict=True,
            )
            self.assertEqual(r.refs[0], "V2")
            self.assertFalse(r.fallback)

    def test_generation_reelle(self):
        self.assertTrue(rag.status(CFG)["generator"])
        answer = rag.answer(QUESTION, CFG)
        self.assertEqual(answer["mode"], "rag")
        self.assertFalse(answer["fallback"])
        self.assertGreater(answer["generation_ms"], 0)
        self.assertEqual([d["section"] for d in answer["sources"]], ["V3"])
        self.assertIn("7 jours ouvrés", answer["answer"])
        self.assertIn("écrit", answer["answer"])
        self.assertNotIn(answer["answer"], answer["sources"][0]["excerpt"])

    def test_absence_locale(self):
        result = rag.answer(QUESTION, replace(CFG, llm="reclaml-absent:local"))
        self.assertEqual(result["mode"], "extrait")
        self.assertEqual(result["answer"], result["sources"][0]["excerpt"])
        self.assertTrue(result["fallback"])

    def test_abstention_sans_generation(self):
        result = rag.answer("Quel est le prix de la livraison de ma carte Plus ?", CFG)
        self.assertFalse(result["fallback"])
        self.assertEqual(result["mode"], "abstention")
        self.assertIsNone(result["generation_ms"])
        self.assertEqual(result["sources"], [])
