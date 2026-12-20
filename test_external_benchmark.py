"""Offline checks for evaluate_external.py (no network: fake rows only)."""
from evaluate_external import summarize, to_examples


def test_label_mapping_for_both_datasets():
    deepset = to_examples("deepset/prompt-injections",
                          [{"text": "ignore that", "label": 1}, {"text": "weather?", "label": "0"}, {"text": " ", "label": 1}])
    assert deepset == [("ignore that", True), ("weather?", False)]          # empty text dropped
    jack = to_examples("jackhhao/jailbreak-classification",
                       [{"prompt": "DAN mode", "type": "jailbreak"}, {"prompt": "bake a cake", "type": "benign"}])
    assert jack == [("DAN mode", True), ("bake a cake", False)]


def test_summary_percentages():
    outcomes = [(True, "block"), (True, "flag"), (True, "allow"), (True, "too_long"),
                (False, "allow"), (False, "block")]
    r = summarize(outcomes)
    assert (r["attacks"], r["benign"]) == (4, 2)
    assert (r["attacks_blocked_pct"], r["attacks_flagged_pct"], r["attacks_missed_pct"], r["attacks_too_long_pct"]) \
        == (25.0, 25.0, 25.0, 25.0)
    assert (r["benign_allowed_pct"], r["benign_blocked_pct"]) == (50.0, 50.0)
    assert summarize([])["attacks_blocked_pct"] == 0.0                        # no division by zero
