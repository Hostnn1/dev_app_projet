"""Tests de non-régression sur récits et étiquettes fictifs, sans ouvrir le ZIP."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import joblib
import numpy as np
from scipy.sparse import issparse
from sklearn.base import clone
from sklearn.feature_extraction.text import TfidfVectorizer

from scripts.phase3_ml import (BASE, LABELS, calibration, digest_pairs, estimator,
                               metrics, partitions, save_and_check, vectorize)
from scripts.phase3_search import folds, grid, paired_interval, pipeline
from scripts.run_phase3 import FICTIONS, predict_three
from src.preprocess import clean


class TestPhase3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.y = np.repeat(LABELS, 20).tolist()
        cls.x = [clean(short + " " + detail) + " fiction" + chr(97+i)
                 for short, detail in FICTIONS for i in range(20)]

    def test_partition_fingerprints(self):
        p = partitions(self.x, self.y)
        self.assertEqual([len(x) for x, _ in p.values()], [112, 24, 24])
        self.assertEqual(len(set().union(*(set(x) for x, _ in p.values()))), len(self.x))
        self.assertEqual(p, partitions(self.x, self.y))
        self.assertNotEqual(digest_pairs(self.x, self.y), digest_pairs(self.x[::-1], self.y))
        with self.assertRaises(ValueError):
            partitions([self.x[1]]+self.x[1:], self.y)

    def test_idf_and_sparse(self):
        v, a, b, _ = vectorize(["bank card", "bank loan"], ["hidden card"], dict(min_df=1))
        self.assertTrue(issparse(a) and issparse(b))
        self.assertNotIn("hidden", v.vocabulary_)
        self.assertAlmostEqual(v.idf_[v.vocabulary_["bank"]], 1)
        self.assertAlmostEqual(v.idf_[v.vocabulary_["loan"]], 1+np.log(3/2))
        self.assertEqual(b.nnz, 1)

    def test_no_heldout_token_in_folds(self):
        x = [text + " unique" + str(i) for i, text in enumerate(self.x)]
        for tr, val in folds().split(x, self.y):
            pipe = pipeline("SGD").set_params(tfidf__min_df=1)
            pipe.fit([x[i] for i in tr], [self.y[i] for i in tr])
            vocab = pipe["tfidf"].vocabulary_
            self.assertTrue(all("unique"+str(i) not in vocab for i in val))
            self.assertTrue(all("unique"+str(i) in vocab for i in tr))

    def test_profiles(self):
        for family in ("SGD", "LogisticRegression", "LinearSVC"):
            for profile in grid(family):
                model = clone(pipeline(family)).set_params(**{k: v[0] for k, v in profile.items()})
                self.assertEqual(model["tfidf"].ngram_range, profile["tfidf__ngram_range"][0])
                if family == "LinearSVC" and model["clf"].penalty == "l1":
                    self.assertFalse(model["clf"].dual)

    def test_metrics(self):
        predicted = [LABELS[0]]*len(self.y)
        report = metrics(self.y, predicted)
        self.assertEqual(report["accuracy"], 1/8)
        self.assertEqual(report["balanced_accuracy"], report["recall_macro"])
        self.assertAlmostEqual(report["f1_macro"], 2/9/8)
        self.assertEqual(sum(map(sum, report["matrix"])), len(self.y))
        self.assertTrue(np.allclose(np.sum(report["normalized"], axis=1), 1))
        self.assertEqual(paired_interval(self.y, predicted, predicted, draws=30), [0, 0])
        perfect = np.eye(8).repeat(20, axis=0)
        self.assertAlmostEqual(calibration(self.y, perfect)["ece"], 0)

    def test_roundtrip_api(self):
        v = TfidfVectorizer(**BASE)
        a = v.fit_transform(self.x)
        m = estimator("SGD").fit(a, self.y)
        self.assertEqual(list(m.classes_), LABELS)
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"candidate.joblib"
            save_and_check(path, v, m, a)
            v2, m2 = joblib.load(path)
            for short, _ in FICTIONS:
                top = predict_three(v2, m2, short)
                self.assertEqual(top, predict_three(v, m, short))
                self.assertEqual(len(set(label for label, _ in top)), 3)
                scores = [s for _, s in top]
                self.assertEqual(scores, sorted(scores, reverse=True))
                self.assertTrue(0 <= sum(scores) <= 1.000001)
            with self.assertRaises(ValueError):
                predict_three(v2, m2, "XXXX 1234")
