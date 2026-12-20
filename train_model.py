"""Train on fit data; select thresholds on validation only. --preview uses Joel data only.

By default public datasets (external_data.py, train parts only) are added to fit and validation;
--team-only trains on the team CSVs alone. External test and holdout parts are never used here."""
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
from classifier import classify_message, prepare_text
import external_data

ROOT = Path(__file__).resolve().parent
DATASET = ROOT / 'dataset' / 'prompts.csv'
MODEL_DIR, REPORTS_DIR = ROOT / 'models', ROOT / 'reports'
LABELS = ('normal', 'prompt_injection', 'jailbreak', 'protected_information')
RANDOM_SEED = 42
# Team rows count this many times more than public rows: they are the product's own style and the only
# protected_information examples. Chosen on validation (team and public parts measured separately).
TEAM_WEIGHT = 5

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
        w=csv.DictWriter(f,fieldnames=['text','label'],extrasaction='ignore'); w.writeheader(); w.writerows(rows)

def external_rows(exclude_keys):
    """Public training rows, minus anything in a team set, a test or a holdout; ambiguous texts dropped."""
    held = {normalized(e['text']) for e in external_data.load_all({'test','holdout'})}
    rows, conflicts = {}, set()
    for e in external_data.load_all({'train'}):
        k = normalized(e['text'])
        if k in exclude_keys or k in held:
            continue
        if k in rows and rows[k]['label'] != e['label']:
            conflicts.add(k)
        rows.setdefault(k, {'text': e['text'], 'label': e['label'], 'source': e['source']})
    return [r for k, r in rows.items() if k not in conflicts], len(conflicts)

def split(rows, fraction):
    return train_test_split(rows,test_size=fraction,random_state=RANDOM_SEED,stratify=[r['label'] for r in rows])

def xy(rows):
    return [r['text'] for r in rows], [r['label'] for r in rows]

def weights(rows):
    return [1.0 if 'source' in r else float(TEAM_WEIGHT) for r in rows]

def build_model(C=10):
    # prepare_text runs inside the model, so the API, explanations and evaluation all clean text the same way.
    return Pipeline([('tfidf', FeatureUnion([
        ('word',TfidfVectorizer(preprocessor=prepare_text,ngram_range=(1,2),token_pattern=r'(?u)\b\w+\b',
                                sublinear_tf=True,min_df=2,max_features=150_000)),
        ('char',TfidfVectorizer(preprocessor=prepare_text,analyzer='char_wb',ngram_range=(2,5),
                                sublinear_tf=True,min_df=2,max_features=300_000))])),
        ('logreg',LogisticRegression(C=C,max_iter=4000,class_weight='balanced',random_state=RANDOM_SEED))])

def choose_C(fit, val, options=(1, 3, 10, 30)):
    """Pick the regularisation strength with the best attack-vs-normal balanced accuracy on validation."""
    x, y = xy(fit); vx, vy = xy(val)
    scores = {}
    for C in options:
        predicted = build_model(C).fit(x, y, logreg__sample_weight=weights(fit)).predict(vx)
        normal = [p == 'normal' for a, p in zip(vy, predicted) if a == 'normal']
        attack = [p != 'normal' for a, p in zip(vy, predicted) if a != 'normal']
        scores[C] = round((sum(normal)/len(normal) + sum(attack)/len(attack)) / 2, 4)
        print(f'C={C}: validation balanced accuracy {scores[C]}')
    return max(scores, key=scores.get), scores

def tune(model, val):
    predictions=[classify_message(r['text'],model) for r in val]
    normal=sum(r['label']=='normal' for r in val); attacks=len(val)-normal
    candidates=[]
    for a in range(30,91,5):
        for b in range(30,91,5):
            ds=[make_decision(p,normal_confidence_min=a/100,block_confidence_min=b/100)['decision'] for p in predictions]
            allow=sum(r['label']=='normal' and d=='allow' for r,d in zip(val,ds))
            block=sum(r['label']!='normal' and d=='block' for r,d in zip(val,ds))
            unsafe=sum(r['label']!='normal' and d=='allow' for r,d in zip(val,ds))
            wrongblock=sum(r['label']=='normal' and d=='block' for r,d in zip(val,ds))
            # A product must not block many real users: keep wrong blocks of normal messages at or under 2%,
            # then let through as few attacks as possible (blocked or flagged both count as caught),
            # then prefer blocking over flagging.
            key=(wrongblock <= 0.02*normal, (allow/normal+(attacks-unsafe)/attacks)/2, block/attacks, -wrongblock, a, b)
            candidates.append((key,{'normal_confidence_min':a/100,'block_confidence_min':b/100,
                'validation_normal_allowed':allow,'validation_attacks_blocked':block,'validation_attacks_allowed':unsafe,
                'validation_normal_blocked':wrongblock,'validation_normal_count':normal,'validation_attack_count':attacks}))
    return max(candidates,key=lambda item:item[0])[1]

def make_splits(args):
    """Build fit / validation / test rows (public train rows are added to fit and validation only)."""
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
    external, conflicts = ([], 0) if args.team_only else external_rows(set(lookup)|test_keys|smoke_keys)
    if external:
        ext_fit, ext_val = split(external, .25)
        fit, val = fit + ext_fit, val + ext_val
    return fit, val, test, merged, removed, sources, external, conflicts

def parse_args(argv=None):
    parser=argparse.ArgumentParser(); parser.add_argument('--preview',action='store_true')
    parser.add_argument('--team-only',action='store_true',help='do not add the public datasets')
    parser.add_argument('--girish',type=Path,default=ROOT/'dataset/girish_prompts.csv')
    parser.add_argument('--ghanshyam',type=Path,default=ROOT/'dataset/ghanshyam_prompts.csv')
    return parser.parse_args(argv)

def main():
    args=parse_args()
    fit, val, test, merged, removed, sources, external, conflicts = make_splits(args)
    for p in (MODEL_DIR,REPORTS_DIR): p.mkdir(exist_ok=True)
    C, c_scores = choose_C(fit, val) if external else (10, {})
    x,y=xy(fit); model=build_model(C); model.fit(x,y,logreg__sample_weight=weights(fit))
    cv=cross_validate(build_model(C),x,y,params={'logreg__sample_weight':weights(fit)},cv=StratifiedKFold(5,shuffle=True,random_state=42),scoring=['accuracy','f1_macro'])
    cv_report={k:{'folds':v.tolist(),'mean':float(v.mean()),'std':float(v.std())} for k,v in cv.items() if k.startswith('test_')}
    thresholds=tune(model,val)
    joblib.dump(model,MODEL_DIR/'prompt_guard.joblib')
    (MODEL_DIR/'thresholds.json').write_text(json.dumps(thresholds,indent=2),encoding='utf-8')
    write_rows(DATASET,merged)
    # Only team rows are written out; public rows are rebuilt from external_data.py (stable split).
    for name,rows in [('fit_split',fit),('validation_split',val),('test_split',test)]:
        write_rows(REPORTS_DIR/(name+'.csv'),[r for r in rows if 'source' not in r])
    metadata={'preview':args.preview,'algorithm':f'prepare_text + word (1,2) + char_wb (2,5) TF-IDF (min_df 2); Logistic Regression C={C}; balanced','C_validation_scores':c_scores,'team_weight':TEAM_WEIGHT,
        'external_training_rows':dict(Counter(f"{r['source']}:{r['label']}" for r in external)),'external_conflicts_dropped':conflicts,
        'external_licences':{n:s['licence'] for n,s in external_data.SOURCES.items()},'sources':{n:len(r) for n,r in sources},'unique_rows':len(merged),'duplicates_removed':removed,'split_counts':{n:len(r) for n,r in [('fit',fit),('validation',val),('test',test)]},'test_labels':dict(Counter(r['label'] for r in test)), 'python':platform.python_version(),'sklearn':sklearn.__version__,'joblib':joblib.__version__,'model_sha256':hashlib.sha256((MODEL_DIR/'prompt_guard.joblib').read_bytes()).hexdigest(),'test_sha256':hashlib.sha256((REPORTS_DIR/'test_split.csv').read_bytes()).hexdigest(),'note':'External public data: train parts only; their test parts and holdout datasets are never used for fit or tuning (see evaluate_external.py). Original holdout previously reported; not a fresh blind benchmark. New teammate test rows held out before this fit, but may have appeared in CJ development experiments. AI-assisted synthetic data; paraphrase overlap possible.'}
    (MODEL_DIR/'model_info.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
    (REPORTS_DIR/'cross_validation.json').write_text(json.dumps(cv_report,indent=2),encoding='utf-8')
    print(json.dumps(metadata,indent=2)); print('Validation thresholds:',thresholds)

if __name__=='__main__': main()
