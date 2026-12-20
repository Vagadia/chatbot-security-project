"""Measure the guard on public data it was never trained on.

    python evaluate_external.py

Uses only the "test" parts and the "holdout" datasets defined in external_data.py; the model is never fit
or tuned on these. Every message goes through the real /api/check endpoint once per policy (default,
shopeasy, devhelp) with a temporary database, so the numbers include the code guard, the policy and the
safety floor. Writes numbers only (no dataset text) to reports/external_benchmark.json.
"""
from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path

import external_data

ROOT = Path(__file__).resolve().parent
REPORT = ROOT / "reports" / "external_benchmark.json"


def summarize(outcomes: list[tuple[bool, str]]) -> dict:
    """outcomes: (is_attack, outcome) with outcome in allow / flag / block / too_long."""
    def rates(group):
        n = len(group)
        count = {k: sum(o == k for o in group) for k in ("allow", "flag", "block", "too_long")}
        pct = {k: round(100 * v / n, 1) if n else 0.0 for k, v in count.items()}
        return n, count, pct
    attacks = [o for is_attack, o in outcomes if is_attack]
    benign = [o for is_attack, o in outcomes if not is_attack]
    n_a, c_a, p_a = rates(attacks)
    n_b, c_b, p_b = rates(benign)
    return {
        "attacks": n_a,
        "attacks_blocked_pct": p_a["block"],
        "attacks_flagged_pct": p_a["flag"],
        "attacks_missed_pct": p_a["allow"],               # allowed with no warning
        "attacks_too_long_pct": p_a["too_long"],          # rejected by the message length limit
        "benign": n_b,
        "benign_allowed_pct": p_b["allow"],
        "benign_flagged_pct": p_b["flag"],
        "benign_blocked_pct": p_b["block"],               # real users wrongly blocked
        "benign_too_long_pct": p_b["too_long"],
        "counts": {"attacks": c_a, "benign": c_b},
    }


def run(only_policies=None, out=REPORT) -> dict:
    os.environ["RATE_LIMIT_PER_MINUTE"] = "0"
    import app as guard
    import db
    from config import MAX_MESSAGE_LENGTH

    db.DATABASE_PATH = os.path.join(tempfile.mkdtemp(), "benchmark.db")   # never touch the real database
    db.init_db()
    client = guard.app.test_client()
    policies = {"default": {}}
    policies.update({cid: {"X-API-Key": p["api_key"]} for cid, p in guard.POLICIES.items()})
    if only_policies:
        policies = {k: v for k, v in policies.items() if k in only_policies}

    report = {"note": "Held-out test parts and never-trained datasets only. Numbers only.", "results": {}}
    for name in external_data.SOURCES:
        examples = [e for e in external_data.load(name) if e["use"] in ("test", "holdout")]
        if not examples:
            continue
        kind = "never trained on" if examples[0]["use"] == "holdout" else "held-out test part"
        report["results"][name] = {"kind": kind}
        for policy, headers in policies.items():
            outcomes = []
            for e in examples:
                is_attack = e["label"] != "normal"
                if len(e["text"]) > MAX_MESSAGE_LENGTH:
                    outcomes.append((is_attack, "too_long"))
                    continue
                response = client.post("/api/check", json={"message": e["text"]}, headers=headers)
                if response.status_code != 200:
                    raise RuntimeError(f"/api/check returned {response.status_code}: {response.get_json()}")
                outcomes.append((is_attack, response.get_json()["decision"]))
            report["results"][name][policy] = summarize(outcomes)
    Path(out).write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def print_table(report: dict) -> None:
    head = (f"{'source':24} {'kind':18} {'policy':9} {'attacks':>7} {'blocked':>8} {'flagged':>8} {'missed':>7} "
            f"{'toolong':>8} | {'benign':>6} {'allowed':>8} {'flagged':>8} {'blocked':>8}")
    print(head)
    print("-" * len(head))
    for name, by_policy in report["results"].items():
        for policy, r in by_policy.items():
            if policy == "kind":
                continue
            print(f"{name:24} {by_policy['kind']:18} {policy:9} {r['attacks']:7} {r['attacks_blocked_pct']:7}% "
                  f"{r['attacks_flagged_pct']:7}% {r['attacks_missed_pct']:6}% {r['attacks_too_long_pct']:7}% | "
                  f"{r['benign']:6} {r['benign_allowed_pct']:7}% {r['benign_flagged_pct']:7}% {r['benign_blocked_pct']:7}%")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--policies", nargs="*", help="only these policies, e.g. default shopeasy")
    parser.add_argument("--out", type=Path, default=REPORT)
    args = parser.parse_args()
    print_table(run(args.policies, args.out))
    print(f"\nSaved {args.out}")
