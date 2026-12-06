"""Exploratory experiment for Joel (NOT part of the app).

Question: why does almost every message end up "flag"? Answer to test: the model is under-confident
(strong regularisation, and unseen words fall back to ~25% per class). This script compares four model
settings with 5-fold cross-validation on TRAINING data only. The held-out test split is excluded, so it
stays clean for one final evaluation after the team picks a setting.

Run from the project folder:   python suggestions_for_joel/cv_experiment.py
Caveat: the data are synthetic and templated, so near-duplicates can make cross-validation look better
than real-world use. Treat the numbers as a direction, not as final accuracy.
"""
import csv, warnings, numpy as np
warnings.filterwarnings("ignore")
from sklearn.pipeline import Pipeline, make_union
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import f1_score
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from decision import make_decision

def load(path, has_c=False):
    return [(r['text'].strip(), r['label'].strip()) for r in csv.DictReader(open(path, encoding='utf-8'))]
test = {t.lower() for t,_ in load(os.path.join(ROOT, 'reports', 'test_split.csv'))}   # held-out test: NEVER used here
rows = []
for name in ('dataset/prompts.csv', 'girish_prompts.csv', 'ghanshyam_prompts.csv'):
    path = os.path.join(ROOT, *name.split('/'))
    if os.path.exists(path):
        rows += load(path)
seen=set(); data=[]
for t,l in rows:
    if t.lower() in test or t.lower() in seen: continue
    seen.add(t.lower()); data.append((t,l))
X=[t for t,_ in data]; y=np.array([l for _,l in data])
print("rows used (test split excluded):",len(data), {l:int((y==l).sum()) for l in sorted(set(y))})

def word(C): return Pipeline([('tfidf',TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True)),('logreg',LogisticRegression(C=C,class_weight='balanced',max_iter=2000,random_state=42))])
def both(C): return Pipeline([('tfidf',make_union(TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True),TfidfVectorizer(analyzer='char_wb',ngram_range=(2,5),sublinear_tf=True))),('logreg',LogisticRegression(C=C,class_weight='balanced',max_iter=2000,random_state=42))])

configs={"A word 1-2gram, C=1 (Joel's current)":lambda:word(1.0),"B word, C=10":lambda:word(10.0),"C word+char 2-5, C=1":lambda:both(1.0),"D word+char 2-5, C=10":lambda:both(10.0)}
skf=StratifiedKFold(5,shuffle=True,random_state=7)
print(f"{'config':40s} macroF1  normal->allow  attack->block  attack->allow  normal->block")
for name,make in configs.items():
    pred=np.empty(len(y),dtype=object); dec=np.empty(len(y),dtype=object)
    for tr,va in skf.split(X,y):
        m=make().fit([X[i] for i in tr],y[tr])
        P=m.predict_proba([X[i] for i in va]); cl=[str(c) for c in m.classes_]
        for k,i in enumerate(va):
            sc={c:float(p) for c,p in zip(cl,P[k])}; lab=max(sc,key=sc.get)
            pred[i]=lab; dec[i]=make_decision({"label":lab,"confidence":sc[lab],"scores":sc})["decision"]
    f1=f1_score(y,pred.astype(str),average='macro')
    n=y=='normal'; a=~n
    print(f"{name:40s} {f1:.3f}    {np.mean(dec[n]=='allow'):.2f}            {np.mean(dec[a]=='block'):.2f}           {np.mean(dec[a]=='allow'):.2f}           {np.mean(dec[n]=='block'):.2f}")
