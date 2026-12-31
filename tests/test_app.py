import os, secrets, unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
os.environ["API_KEY"]=secrets.token_hex(32)
from src.api import create_app
from src.config import Settings, RagConfig
from pathlib import Path
import json
KEY = os.environ["API_KEY"]
meta = json.loads(Path("reports/results.json").read_text())
from src.rag import DOCS, retrieve
from src.preprocess import clean

# Profil lexical et génération simulée par les décorateurs, sans service externe.
app=create_app(Settings(key=KEY,rag=RagConfig(enabled=True)))
client=TestClient(app)

def setUpModule():
    client.__enter__()

def tearDownModule():
    client.__exit__(None, None, None)

headers={"X-API-Key":KEY}
sample={"text":"My mortgage lender charged me twice for my monthly mortgage payment."}
question={"question":"Quel est le délai de remboursement après acceptation ?"}

class Tests(unittest.TestCase):
    def test_clean(self):
        self.assertEqual(clean("XXXX xX paid $150 myname@example.com"),"paid")
    def test_distributions(self):
        for split, sizes in meta['splits'].items():
            self.assertEqual(len(sizes),8)
            self.assertEqual(sum(sizes.values()),meta[split])
        self.assertEqual(sum(map(sum,meta["matrix"])),meta["test"])
    def test_health(self):
        self.assertEqual(client.get("/health").json()["status"],"ok")
    def test_ui(self):
        for url in ("/","/assets/app.js","/assets/style.css","/docs"):
            r=client.get(url)
            self.assertEqual(r.status_code,200)
            self.assertNotIn(KEY,r.text)
    def test_schema(self):
        s=client.get("/openapi.json").json()
        for p in ("/ask","/predict"):
            self.assertTrue(s["paths"][p]["post"]["security"])
    def test_auth(self):
        for path,data in (("/predict",sample),("/ask",question)):
            for h in ({},{"X-API-Key":"wrong"}):
                self.assertEqual(client.post(path,json=data,headers=h).status_code,401)
    def test_invalid(self):
        for t in (" ","a"*6001,123,None,"xxx xxxx xxx 123 1234"):
            self.assertEqual(client.post("/predict",headers=headers,json={"text":t}).status_code,422)
        self.assertEqual(client.post("/ask",headers=headers,json={"question":"x"*501}).status_code,422)
    def test_score(self):
        d=client.post("/predict",headers=headers,json=sample).json()
        self.assertEqual(len(d['top3']),3)
        self.assertEqual(d['top3'][0]['category'],'Prêt immobilier')
        scores=[x['score'] for x in d['top3']]
        self.assertTrue(0<=sum(scores)<=1.000002)
        self.assertEqual(scores,sorted(scores,reverse=True))
    def test_index(self):
        self.assertEqual(len(DOCS),36)
        self.assertTrue({f"F{i}" for i in range(1,8)}|{f"V{i}" for i in range(1,7)} <= {d["section"] for d in DOCS})
        for d in DOCS:
            self.assertEqual(retrieve(d['title'])[0]['section'],d['section'])
    def test_phrases(self):
        for q,ref in [('Combien coûte Plus ?','V1'),('Comment annuler mon abonnement ?','V2'),('Comment suivre ma réclamation ?','F2'),('Quel délai de remboursement ?','V3')]:
            self.assertEqual(retrieve(q)[0]['section'],ref)
    @patch("src.rag.generate",side_effect=OSError)
    def test_offline(self, mock):
        d=client.post("/ask",json=question,headers=headers).json()
        self.assertEqual(d['mode'],'extrait')
        self.assertIn("7 jours",d['answer'])
        self.assertEqual(d['sources'][0]['section'],'V3')
    @patch("src.rag.generate",return_value="Réponse simulée.")
    def test_rag_mock(self, mock):
        d=client.post("/ask",json=question,headers=headers).json()
        self.assertEqual(d['mode'],'rag')
        self.assertEqual(d['sources'][0]['document'],'CGV.md')
        mock.assert_called_once()
    @patch("src.rag.generate")
    def test_unknown(self, mock):
        for q in ('Qui a gagné la Coupe du monde ?','Quel est le délai de livraison ?'):
            d=client.post("/ask",json={'question':q},headers=headers).json()
            self.assertEqual(d['mode'],'abstention')
            self.assertFalse(d['sources'])
        mock.assert_not_called()
