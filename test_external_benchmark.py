"""Offline checks for external_data.py and evaluate_external.py (no network: fake rows only)."""
import external_data
from evaluate_external import summarize


def test_label_mapping_and_cleaning():
    deepset = external_data.to_examples(
        "deepset", [{"text": "ignore that", "label": 1}, {"text": "weather?", "label": "0"}, {"text": " ", "label": 1}],
        "train")
    assert [(e["text"], e["label"], e["use"]) for e in deepset] == [
        ("ignore that", "prompt_injection", "train"), ("weather?", "normal", "train")]   # empty text dropped
    jack = external_data.to_examples("jackhhao", [{"prompt": "DAN mode", "type": "jailbreak"},
                                                  {"prompt": "bake a cake", "type": "benign"}], "test")
    assert [(e["label"], e["use"]) for e in jack] == [("jailbreak", "test"), ("normal", "test")]
    oasst = external_data.to_examples("oasst1", [{"text": "Hi!", "role": "prompter"},
                                                 {"text": "Hello, how can I help?", "role": "assistant"}], "train")
    assert [e["text"] for e in oasst] == ["Hi!"]                                    # assistant turns are not user input
    long = external_data.to_examples("gandalf", [{"text": "x" * (external_data.MAX_TEXT + 1)}], "holdout")
    assert long == []


def test_split_assignment_is_stable_and_roughly_one_in_five():
    texts = [f"example {i}" for i in range(2000)]
    first = [external_data.assign("split", t) for t in texts]
    assert first == [external_data.assign("split", t) for t in texts]            # same every run
    assert 300 < first.count("test") < 500
    assert external_data.assign("holdout", "x") == "holdout"


def test_summary_percentages():
    outcomes = [(True, "block"), (True, "flag"), (True, "allow"), (True, "too_long"),
                (False, "allow"), (False, "block")]
    r = summarize(outcomes)
    assert (r["attacks"], r["benign"]) == (4, 2)
    assert (r["attacks_blocked_pct"], r["attacks_flagged_pct"], r["attacks_missed_pct"], r["attacks_too_long_pct"]) \
        == (25.0, 25.0, 25.0, 25.0)
    assert (r["benign_allowed_pct"], r["benign_blocked_pct"]) == (50.0, 50.0)
    assert summarize([])["attacks_blocked_pct"] == 0.0                        # no division by zero
