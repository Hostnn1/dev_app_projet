"""Cas fictifs en mémoire pour les conventions de comptage de la phase 2."""
import csv
import io
import unittest
import zipfile

from scripts.eda_phase2 import TEXT, scan


def archive(rows):
    raw = io.StringIO(newline="")
    writer = csv.writer(raw)
    writer.writerow(["Complaint ID", "Date received", "Date sent to company",
                     "Product", TEXT, "Tags"])
    for key, product, narrative, tags in rows:
        writer.writerow([key, "01/01/2020", "01/02/2020", product, narrative, tags])
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        z.writestr("rows.csv", raw.getvalue())
    stream.seek(0)
    return stream


class TestEDA(unittest.TestCase):
    def test_multiline_and_missing(self):
        data = archive([
            (1, "Mortgage", "  ", ""),
            (2, "Other financial service", "A fictional request for support", "N/A"),
            (3, "Mortgage", "XXXX $12", ""),
            (4, "Mortgage", "My mortgage\npayment is late", "N/A"),
        ])
        stats, lengths, texts, labels = scan(data)
        self.assertEqual(stats["counts"], dict(total=4, empty=1, excluded=1,
                         short=1, duplicates=0, conflicts=0, eligible=1))
        self.assertEqual((stats["missing"]["Tags"], stats["na"]["Tags"]), (2, 2))
        self.assertEqual(len(lengths["raw_chars"]), 3)
        self.assertEqual(texts, ["my mortgage payment is late"])
        self.assertEqual(labels, ["Prêt immobilier"])

    def test_normalized_conflict_removes_whole_group(self):
        text = "Please review the payment"
        data = archive([(1, "Credit card", text, ""),
                        (2, "Mortgage", text.upper(), ""),
                        (3, "Credit card", text + " XXXX", "")])
        stats, _, texts, _ = scan(data)
        self.assertEqual(stats["repeats"][1]["extra"], 0)
        self.assertEqual(stats["counts"]["duplicates"], 2)
        self.assertEqual(stats["counts"]["conflicts"], 1)
        self.assertEqual(stats["repeats"][2]["rows_multi_family"], 3)
        self.assertEqual(texts, [])

    def test_different_products_same_family_and_exact_threshold(self):
        text = "my card payment"
        self.assertEqual(len(text), 15)
        data = archive([(1, "Credit card", text, ""),
                        (2, "Credit card", text, ""),
                        (3, "Prepaid card", text, "")])
        stats, _, texts, labels = scan(data)
        self.assertEqual(stats["quality"], dict(full=0, without_id=1, id=0))
        self.assertEqual(stats["repeats"][2]["multi_product"], 1)
        self.assertEqual(stats["counts"]["conflicts"], 0)
        self.assertEqual(texts, [text])
        self.assertEqual(labels, ["Carte bancaire"])
