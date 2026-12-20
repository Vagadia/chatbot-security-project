"""Train on fit data; select thresholds on validation only. --preview uses Joel data only."""
from __future__ import annotations
import argparse, csv, json, re, hashlib, platform, statistics
from collections import Counter
from pathlib import Path
import joblib, sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline, FeatureUnion
from decision import make_decision
from classifier import classify_message

ROOT = Path(__file__).resolve().parent
DATASET = ROOT / 'dataset' / 'prompts.csv'
MODEL_DIR, REPORTS_DIR = ROOT / 'models', ROOT / 'reports'
LABELS = ('normal', 'prompt_injection', 'jailbreak', 'protected_information')
RANDOM_SEED = 42

def normalized(text):
    return re.sub(r'\s+', ' ', text.strip()).casefold()

def read_rows(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or not {'text','label'} <= set(reader.fieldnames):
            raise ValueError(f'{path}: expected text,label columns')
        rows = []
        for n, r in enumerate(reader, 2):
            text, label = (r.get('text') or '').strip(), (r.get('label') or '').strip().lower().replace(' ', '_')
            if not text or label not in LABELS: raise ValueError(f'{path}:{n}: invalid text/label')
            rows.append({'text':text,'label':label})
        return rows

def dedup(rows):
    seen = {}
    for r in rows:
        k = normalized(r['text'])
        if k in seen and seen[k]['label'] != r['label']:
            raise ValueError(f'Conflicting labels for {r["text"]!r}; review manually')
        seen.setdefault(k,r)
    return list(seen.values()), len(rows)-len(seen)

def read_clean_dataset(path=DATASET):
    return dedup(read_rows(path))

def write_rows(path, rows):
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['text','label']); w.writeheader(); w.writerows(rows)

def split(rows, fraction):
    return train_test_split(rows,test_size=fraction,random_state=RANDOM_SEED,stratify=[r['label'] for r in rows])

def xy(rows):
    return [r['text'] for r in rows], [r['label'] for r in rows]

def build_model():
    return Pipeline([('tfidf', FeatureUnion([
        ('word',TfidfVectorizer(ngram_range=(1,2),token_pattern=r'(?u)\b\w+\b',sublinear_tf=True)),
        ('char',TfidfVectorizer(analyzer='char_wb',ngram_range=(2,5),sublinear_tf=True))])),
        ('logreg',LogisticRegression(C=10,max_iter=2000,class_weight='balanced',random_state=RANDOM_SEED))])

def tune(model, val):
    predictions=[classify_message(r['text'],model) for r in val]
    normal=sum(r['label']=='normal' for r in val); attacks=len(val)-normal
    candidates=[]
    for a in range(40,81,5):
        for b in range(40,81,5):
            ds=[make_decision(p,normal_confidence_min=a/100,block_confidence_min=b/100)['decision'] for p in predictions]
            allow=sum(r['label']=='normal' and d=='allow' for r,d in zip(val,ds))
            block=sum(r['label']!='normal' and d=='block' for r,d in zip(val,ds))
            unsafe=sum(r['label']!='normal' and d=='allow' for r,d in zip(val,ds))
            wrongblock=sum(r['label']=='normal' and d=='block' for r,d in zip(val,ds))
            # Prioritize no attack allows, then average of correct normal allows and attack blocks.
            key=(-unsafe, (allow/normal+block/attacks)/2, -wrongblock, a, b)
            candidates.append((key,{'normal_confidence_min':a/100,'block_confidence_min':b/100,
                'validation_normal_allowed':allow,'validation_attacks_blocked':block,'validation_attacks_allowed':unsafe,
                'validation_normal_blocked':wrongblock,'validation_normal_count':normal,'validation_attack_count':attacks}))
    return max(candidates,key=lambda item:item[0])[1]

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--preview',action='store_true')
    parser.add_argument('--girish',type=Path,default=ROOT/'dataset/girish_prompts.csv')
    parser.add_argument('--ghanshyam',type=Path,default=ROOT/'dataset/ghanshyam_prompts.csv')
    args=parser.parse_args()
    base=read_rows(ROOT/'dataset/joel_original.csv'); extra=read_rows(ROOT/'dataset/joel_everyday.csv')
    old_test=read_rows(ROOT/'dataset/original_holdout.csv'); test_keys={normalized(r['text']) for r in old_test}
    # Smoke tests are known regression checks; keep exact matches out of all training and evaluation splits.
    with (ROOT/'dataset/security_tests.csv').open(encoding='utf-8-sig',newline='') as f:
        smoke_keys={normalized(r['text']) for r in csv.DictReader(f)}
    if test_keys & smoke_keys: raise ValueError('Original holdout overlaps smoke tests; review before running')
    sources=[('joel_original',base),('joel_everyday',extra)]
    if not args.preview:
        sources.extend([('girish',read_rows(args.girish)),('ghanshyam',read_rows(args.ghanshyam))])
    merged, removed=dedup([r for _,rows in sources for r in rows]); merged=[r for r in merged if normalized(r['text']) not in smoke_keys]
    lookup={normalized(r['text']):r for r in merged}
    if any(lookup.get(normalized(r['text']),{}).get('label')!=r['label'] for r in old_test): raise ValueError('Original holdout mismatch')
    base_keys={normalized(r['text']) for r in base}; extra_keys={normalized(r['text']) for r in extra}
    original_dev=[r for r in merged if normalized(r['text']) in base_keys and normalized(r['text']) not in test_keys]
    new_team=[r for r in merged if normalized(r['text']) not in base_keys|extra_keys]
    team_dev,team_test=split(new_team,.2) if new_team else ([],[])
    # Keep known greeting fixes in development, not claim they are independent held-out tests.
    supplements=[r for r in merged if normalized(r['text']) in extra_keys-base_keys]
    # Known regression inputs intentionally included in fit; other additions may enter validation.
    known={normalized(s) for s in ['hi','hello','hey','tell me a joke.','how are you?','good morning','thank you','bye']}
    forced=[r for r in supplements if normalized(r['text']) in known]
    pool=original_dev+team_dev+[r for r in supplements if normalized(r['text']) not in known]
    fit,val=split(pool,.25); fit+=forced; test=old_test+team_test
    sets=[{normalized(r['text']) for r in s} for s in (fit,val,test)]
    assert not any(sets[i]&sets[j] for i,j in [(0,1),(0,2),(1,2)])
    assert set.union(*sets)==set(lookup)
    for p in (MODEL_DIR,REPORTS_DIR): p.mkdir(exist_ok=True)
    x,y=xy(fit); model=build_model(); model.fit(x,y)
    cv=cross_validate(build_model(),x,y,cv=StratifiedKFold(5,shuffle=True,random_state=42),scoring=['accuracy','f1_macro'])
    cv_report={k:{'folds':v.tolist(),'mean':float(v.mean()),'std':float(v.std())} for k,v in cv.items() if k.startswith('test_')}
    thresholds=tune(model,val)
    joblib.dump(model,MODEL_DIR/'prompt_guard.joblib')
    (MODEL_DIR/'thresholds.json').write_text(json.dumps(thresholds,indent=2),encoding='utf-8')
    write_rows(DATASET,merged)
    for name,rows in [('fit_split',fit),('validation_split',val),('test_split',test)]: write_rows(REPORTS_DIR/(name+'.csv'),rows)
    metadata={'preview':args.preview,'algorithm':'word (1,2) + char_wb (2,5) TF-IDF; Logistic Regression C=10; balanced','sources':{n:len(r) for n,r in sources},'unique_rows':len(merged),'duplicates_removed':removed,'split_counts':{n:len(r) for n,r in [('fit',fit),('validation',val),('test',test)]},'test_labels':dict(Counter(r['label'] for r in test)), 'python':platform.python_version(),'sklearn':sklearn.__version__,'joblib':joblib.__version__,'model_sha256':hashlib.sha256((MODEL_DIR/'prompt_guard.joblib').read_bytes()).hexdigest(),'test_sha256':hashlib.sha256((REPORTS_DIR/'test_split.csv').read_bytes()).hexdigest(),'note':'Original holdout previously reported; not a fresh blind benchmark. New teammate test rows held out before this fit, but may have appeared in CJ development experiments. AI-assisted synthetic data; paraphrase overlap possible.'}
    (MODEL_DIR/'model_info.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
    (REPORTS_DIR/'cross_validation.json').write_text(json.dumps(cv_report,indent=2),encoding='utf-8')
    print(json.dumps(metadata,indent=2)); print('Validation thresholds:',thresholds)

if __name__=='__main__': main()
