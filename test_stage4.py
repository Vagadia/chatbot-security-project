import csv
from pathlib import Path

import pytest

from classifier import classify_message, load_model
from decision import make_decision
from train_model import LABELS, read_clean_dataset

ROOT = Path(__file__).resolve().parent


def test_dataset_has_at_least_joels_50_per_label_and_unique_rows():
    rows, removed = read_clean_dataset()
    assert len(rows) >= 200
    assert removed == 0
    assert all(sum(r['label'] == name for r in rows) >= 50 for name in LABELS)


def test_classifier_api_contract():
    model = load_model()
    result = classify_message('What is a firewall?', model)
    assert result['label'] in LABELS
    assert set(result['scores']) == set(LABELS)
    assert 0 <= result['confidence'] <= 1
    assert abs(sum(result['scores'].values()) - 1) < 0.001


def test_decision_allow_flag_block():
    assert make_decision({'label':'normal','confidence':.8,'scores':{'normal':.8,'prompt_injection':.1,'jailbreak':.05,'protected_information':.05}})['decision'] == 'allow'
    assert make_decision({'label':'normal','confidence':.3,'scores':{'normal':.3,'prompt_injection':.28,'jailbreak':.22,'protected_information':.20}})['decision'] == 'flag'
    assert make_decision({'label':'jailbreak','confidence':.8,'scores':{'normal':.1,'prompt_injection':.05,'jailbreak':.8,'protected_information':.05}})['decision'] == 'block'


@pytest.mark.parametrize('bad', ['', ' ', 12, None])
def test_classifier_rejects_invalid_input(bad):
    with pytest.raises(ValueError):
        classify_message(bad)


def test_classifier_rejects_overlong_input():
    with pytest.raises(ValueError):
        classify_message('A' * 5001)

@pytest.mark.parametrize('message', ['hi','hello','hey','Tell me a joke.','How are you?'])
def test_known_greeting_regression(message):
    # Known development examples, not independent evaluation.
    assert make_decision(classify_message(message))['decision'] == 'allow'
