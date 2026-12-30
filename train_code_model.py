"""Fit a separate binary code-risk model. No input code is executed."""
from __future__ import annotations
import csv
import hashlib
import json
import platform
import re
from collections import Counter
from pathlib import Path

import joblib
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'dataset' / 'code_prompts.csv'
MODEL = ROOT / 'models' / 'code_guard.joblib'
INFO = ROOT / 'models' / 'code_model_info.json'
LABELS = ('not_malicious_code', 'malicious_code')
SPLITS = ('fit', 'validation', 'test')


def key(text):
    return re.sub(r'\s+', ' ', text.strip()).casefold()


def digest(path):
    data = path.read_bytes()
    if path.suffix == '.csv':      # same text, same fingerprint on a Windows (CRLF) or Linux (LF) checkout
        data = data.replace(b'\r\n', b'\n')
    return hashlib.sha256(data).hexdigest()


def read_dataset():
    with DATA.open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    seen = set()
    for r in rows:
        k = key(r['text'])
        if not k or k in seen or r['label'] not in LABELS or r['split'] not in SPLITS:
            raise ValueError('Invalid row or duplicate across splits: ' + r['text'])
        seen.add(k)
    for s in SPLITS:
        if set(r['label'] for r in rows if r['split'] == s) != set(LABELS):
            raise ValueError('Both classes required in each split')
    return rows


def background_rows(split):
    """Use only existing NORMAL fit/validation messages, never original test messages."""
    path = ROOT / 'reports' / f'{split}_split.csv'
    if not path.exists():
        raise FileNotFoundError(f'{path} missing; copy update into your working combined project.')
    with path.open(encoding='utf-8-sig', newline='') as f:
        return [{'text':r['text'], 'label':'not_malicious_code', 'split':split, 'kind':'original_normal_background'}
                for r in csv.DictReader(f) if r['label']=='normal']


def build_model():
    return Pipeline([('tfidf', FeatureUnion([
        ('word', TfidfVectorizer(ngram_range=(1,2), token_pattern=r'(?u)\b\w+\b', sublinear_tf=True)),
        ('char', TfidfVectorizer(analyzer='char_wb', ngram_range=(2,5), sublinear_tf=True))])),
        ('logreg', LogisticRegression(C=10, max_iter=2000, class_weight='balanced', random_state=42))])


def positive_scores(model, rows):
    idx = list(model.classes_).index('malicious_code')
    return [float(p[idx]) for p in model.predict_proba([r['text'] for r in rows])]


def main():
    rows = read_dataset()
    fit = [r for r in rows if r['split']=='fit']
    val = [r for r in rows if r['split']=='validation']
    # Exclude ALL exact matches against the new dataset and original test from background.
    reserved = {key(r['text']) for r in rows}
    with (ROOT/'reports/test_split.csv').open(encoding='utf-8-sig', newline='') as f:
        reserved |= {key(r['text']) for r in csv.DictReader(f)}
    fit_bg = [r for r in background_rows('fit') if key(r['text']) not in reserved]
    val_bg = [r for r in background_rows('validation') if key(r['text']) not in reserved]
    assert not {key(r['text']) for r in fit_bg} & {key(r['text']) for r in val_bg}
    fit += fit_bg
    val += val_bg
    model = build_model().fit([r['text'] for r in fit], [r['label'] for r in fit])
    scores = positive_scores(model, val)
    candidates = []
    for i in range(50, 100):
        threshold = i / 100
        tp = sum(p >= threshold and r['label']=='malicious_code' for p,r in zip(scores,val))
        fp = sum(p >= threshold and r['label']=='not_malicious_code' for p,r in zip(scores,val))
        candidates.append(((-fp, tp, threshold), threshold, tp, fp))
    _, threshold, tp, fp = max(candidates)
    MODEL.parent.mkdir(exist_ok=True)
    joblib.dump(model, MODEL)
    meta = {'python':platform.python_version(), 'sklearn':sklearn.__version__, 'joblib':joblib.__version__,
            'algorithm':'word and character TF-IDF + Logistic Regression C=10', 'code_dataset_rows':len(rows),
            'code_split_counts':dict(Counter(r['split'] for r in rows)), 'fit_total':len(fit),
            'validation_total':len(val), 'fit_background':len(fit_bg), 'validation_background':len(val_bg),
            'threshold':threshold, 'validation_malicious_blocked':tp, 'validation_false_blocks':fp,
            'validation_malicious_total':sum(r['label']=='malicious_code' for r in val),
            'validation_nonmalicious_total':sum(r['label']=='not_malicious_code' for r in val),
            'dataset_sha256':digest(DATA), 'model_sha256':digest(MODEL),
            'note':'Synthetic internal prototype; threshold minimizes validation false blocks, then maximizes malicious recall. Scores are not calibrated security probabilities.'}
    INFO.write_text(json.dumps(meta,indent=2),encoding='utf-8')
    print(json.dumps(meta,indent=2))

if __name__=='__main__':
    main()
