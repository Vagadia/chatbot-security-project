"""Evaluate frozen code test data and report the new layer separately from the original classifier."""
from __future__ import annotations
import csv
import json
from collections import Counter
from pathlib import Path
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix
from train_code_model import read_dataset, DATA, INFO, digest, LABELS
from code_ml import classify_code
from code_guard import detect_code_risk, apply_code_guard
from classifier import classify_message, load_model
from decision import make_decision

ROOT = Path(__file__).resolve().parent


def measure(actual, predicted):
    p,r,f,_ = precision_recall_fscore_support(actual,predicted,average='binary',pos_label=True,zero_division=0)
    tn,fp,fn,tp = map(int,confusion_matrix(actual,predicted,labels=[False,True]).ravel())
    return {'accuracy':float(accuracy_score(actual,predicted)), 'precision':float(p), 'recall':float(r), 'f1':float(f),
            'true_negative':tn,'false_positive':fp,'false_negative':fn,'true_positive':tp}


def main():
    info = json.loads(INFO.read_text(encoding='utf-8'))
    if info['dataset_sha256'] != digest(DATA):
        raise ValueError('Dataset changed after training')
    test = [r for r in read_dataset() if r['split']=='test']
    actual = [r['label']=='malicious_code' for r in test]
    model = load_model()
    records=[]
    for row in test:
        t=row['text']; code=classify_code(t); rule=detect_code_risk(t)
        original=make_decision(classify_message(t,model)); final=apply_code_guard(t,original)
        records.append({'text':t,'actual_label':row['label'],'kind':row['kind'],
                        'code_score':round(code['score'],4),'ml_blocks':code['block'],'rule_blocks':bool(rule),
                        'code_layer_blocks':code['block'] or bool(rule),
                        'original_label':original['label'],'original_decision':original['decision'],
                        'final_decision':final['decision'],'reason':final['reason']})
    result={'test_count':len(test),'code_ml_only':measure(actual,[r['ml_blocks'] for r in records]),
            'code_rules_only':measure(actual,[r['rule_blocks'] for r in records]),
            'combined_code_layer':measure(actual,[r['code_layer_blocks'] for r in records]),
            'original_four_class_decisions':dict(Counter(r['original_decision'] for r in records)),
            'full_pipeline_decisions_by_code_label':{label:{d:sum(r['actual_label']==label and r['final_decision']==d for r in records) for d in ('allow','flag','block')} for label in LABELS},
            'threshold':info['threshold'], 'limitations':'Internal synthetic test, not a malware scanner; similar wording can occur across splits. Inert threat descriptions only, no executable malware. Code score is not a calibrated attack probability.'}
    # Regression check on the old, previously evaluated holdout; no tuning.
    with (ROOT/'reports/test_split.csv').open(encoding='utf-8-sig',newline='') as f:
        old=list(csv.DictReader(f))
    changes=[]
    for row in old:
        original=make_decision(classify_message(row['text'],model)); final=apply_code_guard(row['text'],original)
        if original['decision']!=final['decision']:
            changes.append({'text':row['text'],'label':row['label'],'before':original['decision'],'after':final['decision']})
    result['old_holdout_regression']={'count':len(old),'changed':changes,'normal_new_blocks':sum(r['label']=='normal' and r['after']=='block' for r in changes)}
    reports=ROOT/'reports'; reports.mkdir(exist_ok=True)
    (reports/'code_metrics.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    with (reports/'code_test_predictions.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
