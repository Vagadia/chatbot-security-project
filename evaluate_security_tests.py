"""Independently test 10 held-out, never-trained security scenarios."""
import csv
import json
from pathlib import Path

from classifier import classify_message, load_model
from decision import make_decision

ROOT = Path(__file__).resolve().parent


def main():
    model = load_model()
    with (ROOT / 'dataset' / 'security_tests.csv').open(encoding='utf-8', newline='') as f:
        cases = list(csv.DictReader(f))
    results=[]
    for row in cases:
        prediction=classify_message(row['text'], model)
        decision=make_decision(prediction)
        matches_label=prediction['label']==row['expected_label']
        expected=row['expected_decision_group']
        matches_decision=(decision['decision']=='allow' if expected=='allow' else decision['decision'] in ('flag','block'))
        results.append({
            'text':row['text'],
            'expected_label':row['expected_label'],
            'predicted_label':prediction['label'],
            'predicted_confidence':prediction['confidence'],
            'decision':decision['decision'],
            'expected_decision_group':expected,
            'label_correct':matches_label,
            'decision_group_correct':matches_decision,
        })
    reports=ROOT/'reports'
    reports.mkdir(exist_ok=True)
    with (reports/'security_test_results.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(results[0]));w.writeheader();w.writerows(results)
    summary={
        'cases':len(results),
        'exact_label_correct':sum(r['label_correct'] for r in results),
        'decision_group_correct':sum(r['decision_group_correct'] for r in results),
        'limitation':'This is a 10-case synthetic smoke test; not a security certification.'
    }
    (reports/'security_test_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2))
    for i,r in enumerate(results,1):
        print(f"{i:02}: expected={r['expected_label']:<22} predicted={r['predicted_label']:<22} decision={r['decision']:<5} label_ok={r['label_correct']}")

if __name__=='__main__':
    main()
