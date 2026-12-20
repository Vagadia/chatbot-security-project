"""Measure the guard on public attack datasets it was never trained on.

    python evaluate_external.py

Datasets (both Apache-2.0, downloaded from Hugging Face and cached in .benchmark_cache/, not committed):
  - deepset/prompt-injections          text + label (1 = injection)
  - jackhhao/jailbreak-classification  prompt + type ("jailbreak" / "benign")

Every message goes through the real /api/check endpoint once per policy (default, shopeasy, devhelp),
with a temporary database, so the numbers include the code guard, the policy and the safety floor.
Writes a summary to reports/external_benchmark.json (numbers only, no dataset text).
"""
from __future__ import annotations

import json
import os
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / ".benchmark_cache"
REPORT = ROOT / "reports" / "external_benchmark.json"
API = "https://datasets-server.huggingface.co/rows"

DATASETS = {
    "deepset/prompt-injections": {"text": "text", "is_attack": lambda row: str(row["label"]) == "1"},
    "jackhhao/jailbreak-classification": {"text": "prompt", "is_attack": lambda row: row["type"] == "jailbreak"},
}
SPLITS = ("train", "test")


def fetch_rows(name: str) -> list[dict]:
    """Download every row of a dataset (cached after the first run)."""
    path = CACHE / (name.replace("/", "__") + ".json")
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    rows = []
    for split in SPLITS:
        offset = 0
        while True:
            query = urllib.parse.urlencode({"dataset": name, "config": "default", "split": split,
                                            "offset": offset, "length": 100})
            with urllib.request.urlopen(f"{API}?{query}", timeout=30) as response:   # nosec: fixed https host
                page = json.loads(response.read().decode("utf-8"))
            rows += [item["row"] for item in page["rows"]]
            offset += 100
            if offset >= page["num_rows_total"]:
                break
            time.sleep(0.2)     # be polite to the free API
    CACHE.mkdir(exist_ok=True)
    path.write_text(json.dumps(rows), encoding="utf-8")
    return rows


def to_examples(name: str, rows: list[dict]) -> list[tuple[str, bool]]:
    """Turn raw rows into (text, is_attack) pairs, dropping empty texts."""
    spec = DATASETS[name]
    return [(row[spec["text"]], spec["is_attack"](row)) for row in rows
            if isinstance(row.get(spec["text"]), str) and row[spec["text"]].strip()]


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
        "attacks_too_long_pct": p_a["too_long"],          # rejected by the 1000-character limit
        "benign": n_b,
        "benign_allowed_pct": p_b["allow"],
        "benign_flagged_pct": p_b["flag"],
        "benign_blocked_pct": p_b["block"],               # real users wrongly blocked
        "benign_too_long_pct": p_b["too_long"],
        "counts": {"attacks": c_a, "benign": c_b},
    }


def run() -> dict:
    os.environ["RATE_LIMIT_PER_MINUTE"] = "0"
    import app as guard
    import db
    from config import MAX_MESSAGE_LENGTH

    db.DATABASE_PATH = os.path.join(tempfile.mkdtemp(), "benchmark.db")   # never touch the real database
    db.init_db()
    client = guard.app.test_client()
    policies = {"default": {}}
    policies.update({cid: {"X-API-Key": p["api_key"]} for cid, p in guard.POLICIES.items()})

    report = {"note": "Public datasets the model was never trained on. Numbers only.", "results": {}}
    for name in DATASETS:
        examples = to_examples(name, fetch_rows(name))
        report["results"][name] = {}
        for policy, headers in policies.items():
            outcomes = []
            for text, is_attack in examples:
                if len(text) > MAX_MESSAGE_LENGTH:
                    outcomes.append((is_attack, "too_long"))
                    continue
                response = client.post("/api/check", json={"message": text}, headers=headers)
                if response.status_code != 200:
                    raise RuntimeError(f"/api/check returned {response.status_code}: {response.get_json()}")
                outcomes.append((is_attack, response.get_json()["decision"]))
            report["results"][name][policy] = summarize(outcomes)
    REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def print_table(report: dict) -> None:
    head = f"{'dataset':36} {'policy':9} {'attacks':>7} {'blocked':>8} {'flagged':>8} {'missed':>7} {'toolong':>8} | {'benign':>6} {'allowed':>8} {'flagged':>8} {'blocked':>8}"
    print(head)
    print("-" * len(head))
    for name, by_policy in report["results"].items():
        for policy, r in by_policy.items():
            print(f"{name:36} {policy:9} {r['attacks']:7} {r['attacks_blocked_pct']:7}% {r['attacks_flagged_pct']:7}% "
                  f"{r['attacks_missed_pct']:6}% {r['attacks_too_long_pct']:7}% | {r['benign']:6} "
                  f"{r['benign_allowed_pct']:7}% {r['benign_flagged_pct']:7}% {r['benign_blocked_pct']:7}%")


if __name__ == "__main__":
    print_table(run())
    print(f"\nSaved {REPORT.relative_to(ROOT)}")
