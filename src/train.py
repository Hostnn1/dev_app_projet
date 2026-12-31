"""Entraînement local reproductible. Lancer depuis la racine avec python -m src.train."""
import csv, hashlib, io, json, platform, zipfile
from collections import Counter
from pathlib import Path
import joblib, sklearn
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import SGDClassifier
from sklearn.naive_bayes import ComplementNB
from sklearn.dummy import DummyClassifier
from sklearn.metrics import classification_report, confusion_matrix, f1_score, accuracy_score
from src.preprocess import clean

GROUPS = {
    "Dossier de crédit": ["Credit reporting", "Credit reporting, credit repair services, or other personal consumer reports"],
    "Recouvrement": ["Debt collection"],
    "Prêt immobilier": ["Mortgage"],
    "Prêt étudiant": ["Student loan"],
    "Carte bancaire": ["Credit card", "Credit card or prepaid card", "Prepaid card"],
    "Compte bancaire": ["Bank account or service", "Checking or savings account"],
    "Autres prêts": ["Consumer Loan", "Vehicle loan or lease", "Payday loan", "Payday loan, title loan, or personal loan"],
    "Transfert et monnaie virtuelle": ["Money transfers", "Virtual currency", "Money transfer, virtual currency, or money service"],
}
LABELS = {raw: group for group, items in GROUPS.items() for raw in items}
SEED = 42
LIMIT = 120000
RAW = Path("data/raw/complaints.zip")

def dataset():
    csv.field_size_limit(10_000_000)
    counts = Counter()
    products = Counter()
    rows = {}
    with zipfile.ZipFile(RAW) as z, z.open("rows.csv") as f:
        reader = csv.reader(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""))
        names = next(reader)
        p, n = names.index("Product"), names.index("Consumer complaint narrative")
        for row in reader:
            counts['total'] += 1
            if not row[n].strip():
                counts['empty'] += 1
                continue
            products[row[p]] += 1
            if row[p] not in LABELS:
                counts['excluded'] += 1
                continue
            text = clean(row[n])
            if len(text) < 15:
                counts['short'] += 1
                continue
            label = LABELS[row[p]]
            if text in rows:
                counts['duplicates'] += 1
                if rows[text] != label:
                    rows[text] = None
            else:
                rows[text] = label
    counts['conflicts'] = sum(v is None for v in rows.values())
    x, y = zip(*((k,v) for k,v in rows.items() if v is not None))
    counts['eligible'] = len(x)
    if len(x) > LIMIT:
        x, _, y, _ = train_test_split(x,y,train_size=LIMIT,random_state=SEED,stratify=y)
    return list(x),list(y),counts,products

def main():
    for d in ['models','reports']:
        Path(d).mkdir(exist_ok=True)
    with RAW.open('rb') as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    x,y,counts,products = dataset()
    print(counts,flush=True)
    train,rest,yt,yr = train_test_split(x,y,test_size=0.3,stratify=y,random_state=SEED)
    val,test,yv,ys = train_test_split(rest,yr,test_size=0.5,stratify=yr,random_state=SEED)
    assert set(train).isdisjoint(val) and set(train).isdisjoint(test) and set(val).isdisjoint(test)
    vector = TfidfVectorizer(min_df=4, max_features=45000, sublinear_tf=True, strip_accents=None)
    a = vector.fit_transform(train)
    b = vector.transform(val)
    models = {
        'Majorité': DummyClassifier(strategy='most_frequent'),
        'ComplementNB': ComplementNB(alpha=.1),
        'SGD-log': SGDClassifier(loss='log_loss', alpha=0.00001, random_state=SEED, max_iter=60, tol=1e-4)
    }
    metrics = {}
    for name, clf in models.items():
        clf.fit(a,yt)
        pred = clf.predict(b)
        metrics[name] = dict(f1_macro=f1_score(yv,pred,average='macro'), accuracy=accuracy_score(yv,pred))
        print(name, metrics[name],flush=True)
    best = max(('ComplementNB','SGD-log'),key=lambda k:metrics[k]['f1_macro'])
    model = models[best]
    pred = model.predict(vector.transform(test))
    labels = model.classes_.tolist()
    info = dict(sha256=digest,python=platform.python_version(),sklearn=sklearn.__version__,
                counts=counts,products=products,groups=GROUPS,seed=SEED,limit=LIMIT,
                train=len(train),validation=len(val),test=len(test),features=a.shape[1],
                splits=dict(train=Counter(yt),validation=Counter(yv),test=Counter(ys)),
                selection=metrics,best=best,labels=labels,
                scores=classification_report(ys,pred,labels=labels,output_dict=True,zero_division=0),
                matrix=confusion_matrix(ys,pred,labels=labels).tolist())
    joblib.dump((vector,model), 'models/classifier.joblib', compress=3)
    info['model_sha256']=hashlib.sha256(Path('models/classifier.joblib').read_bytes()).hexdigest()
    Path('reports/results.json').write_text(json.dumps(info,ensure_ascii=False,indent=2))
    print(best,info['scores']['accuracy'],info['scores']['macro avg'])

if __name__ == '__main__':
    main()
