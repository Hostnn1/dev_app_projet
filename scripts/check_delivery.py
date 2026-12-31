"""Vérification publique du port publié. Ne jamais afficher la clé ni les corps."""
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.error import HTTPError
import subprocess, re, sys, json

class Direct(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

def compose(*cmd):
    return subprocess.check_output(["docker", "compose", *cmd]).strip()

def main():
    host = compose("port", "ingress", "8080").decode()
    assert re.fullmatch(r"127\.0\.0\.1:\d+", host)
    key = compose("exec","-T","app","cat","/run/secrets/api_key")
    assert re.fullmatch(rb"[0-9a-f]{64}", key)
    client = build_opener(ProxyHandler({}), Direct())
    def call(path, data=None, auth=True, status=200):
        headers = {"Content-Type":"application/json"}
        if auth:
            headers["X-API-Key"] = key.decode()
        req = Request("http://"+host+path, json.dumps(data).encode() if data else None,headers)
        try:
            res = client.open(req,timeout=135)
        except HTTPError as e:
            res = e
        with res:
            raw = res.read()
            assert res.status == status and raw and key not in raw, (path, res.status)
            if "application/json" in res.headers.get("Content-Type",""):
                return json.loads(raw)
    for path in ["/", "/docs", "/redoc", "/openapi.json", "/assets/app.js", "/health", "/ready"]:
        call(path, auth=False)
    assert call("/ready")["version"] == "32df0cd2539f"
    sample = "My mortgage lender charged me twice for my monthly mortgage payment."
    pred = "/api/v1/predict"
    call(pred, {"text":sample},False,401)
    call(pred, {"text":"x"},status=422)
    assert call(pred, {"text":sample})["category"] == "Prêt immobilier"
    assert len(call(pred+"/batch", {"texts":[sample,sample]})["results"]) == 2
    ask = lambda q: call("/api/v1/ask",{"question":q})
    reply = ask("Quel est le délai de remboursement après acceptation ?")
    assert reply["sources"][0]["section"] == "V3" and "7 jours ouvrés" in reply["answer"]
    if "--rag" in sys.argv:
        assert reply["mode"]=="rag" and reply["method"]=="semantic" and reply["generation_ms"]>0
    off = ask("Quelle sera la météo demain ?")
    assert off["mode"]=="abstention" and not off["sources"]
    print(host,"• UI, docs, santé, 401, 422, 200, prédiction, lot, V3, abstention OK •",reply["mode"])

if __name__ == "__main__":
    main()
