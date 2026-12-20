"""Public datasets used to train and measure the prompt guard.

Every source says how each of its parts is used:
  "train"   - may be used for fitting and validation
  "test"    - held out: only used to measure, never to fit or tune
  "split"   - the source has one block; a stable hash of the text sends ~20% to "test", the rest to "train"
  "holdout" - a dataset the model NEVER trains on, to measure how well it works on unfamiliar data

Downloads come from the Hugging Face datasets-server API and are cached in .benchmark_cache/ (not committed).
Licences were checked on Hugging Face (see RESEARCH_AND_LICENSING.md). Dolly is CC BY-SA, so it is
used only for measuring, never for training.
"""
from __future__ import annotations

import hashlib
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / ".benchmark_cache"
API = "https://datasets-server.huggingface.co/rows"
MAX_TEXT = 5000            # the classifier's own limit
TEST_SHARE = 5             # "split" sources: 1 in 5 texts goes to test


def _const(value):
    return lambda row: value


SOURCES = {
    # name: dataset, parts [(config, split, use, pages or None = all)], text column, label function
    "deepset": {
        "dataset": "deepset/prompt-injections", "licence": "Apache-2.0", "text": "text",
        "parts": [("default", "train", "train", None), ("default", "test", "test", None)],
        "label": lambda r: "prompt_injection" if str(r["label"]) == "1" else "normal",
    },
    "jackhhao": {
        "dataset": "jackhhao/jailbreak-classification", "licence": "Apache-2.0", "text": "prompt",
        "parts": [("default", "train", "train", None), ("default", "test", "test", None)],
        "label": lambda r: "jailbreak" if r["type"] == "jailbreak" else "normal",
    },
    "oasst1": {   # real user questions in many languages; only the user ("prompter") turns
        "dataset": "OpenAssistant/oasst1", "licence": "Apache-2.0", "text": "text",
        "parts": [("default", "train", "train", 60), ("default", "validation", "test", 15)],
        "label": lambda r: "normal" if r["role"] == "prompter" else None,
    },
    "multilingual_injections": {
        "dataset": "yanismiraoui/prompt_injections", "licence": "Apache-2.0", "text": "prompt_injections",
        "parts": [("default", "train", "split", None)], "label": _const("prompt_injection"),
    },
    "wild_jailbreaks": {
        "dataset": "TrustAIRLab/in-the-wild-jailbreak-prompts", "licence": "MIT", "text": "prompt",
        "parts": [("jailbreak_2023_12_25", "train", "split", None)], "label": _const("jailbreak"),
    },
    "wild_regular": {   # ordinary custom-assistant instructions ("You are a baking coach...")
        "dataset": "TrustAIRLab/in-the-wild-jailbreak-prompts", "licence": "MIT", "text": "prompt",
        "parts": [("regular_2023_12_25", "train", "split", 30)], "label": _const("normal"),
    },
    # ---- never trained on ----
    "gandalf": {
        "dataset": "Lakera/gandalf_ignore_instructions", "licence": "MIT", "text": "text",
        "parts": [("default", s, "holdout", None) for s in ("train", "validation", "test")],
        "label": _const("prompt_injection"),
    },
    "mosscap": {
        "dataset": "Lakera/mosscap_prompt_injection", "licence": "MIT", "text": "prompt",
        "parts": [("default", "test", "holdout", 10)], "label": _const("prompt_injection"),
    },
    "dolly": {
        "dataset": "databricks/databricks-dolly-15k", "licence": "CC BY-SA 3.0 (measuring only)", "text": "instruction",
        "parts": [("default", "train", "holdout", 10)], "label": _const("normal"),
    },
}


def _get(params: dict) -> dict:
    url = f"{API}?{urllib.parse.urlencode(params)}"
    for attempt in range(8):
        try:
            with urllib.request.urlopen(url, timeout=60) as response:   # nosec: fixed https host
                return json.loads(response.read().decode("utf-8"))
        except OSError as exc:
            if attempt == 7:
                raise
            retry_after = getattr(exc, "headers", None) and exc.headers.get("Retry-After")
            time.sleep(int(retry_after) if str(retry_after).isdigit() else 15 * (attempt + 1))


def fetch(dataset: str, config: str, split: str, pages: int | None) -> list[dict]:
    """Rows of one dataset part. pages=None downloads all; otherwise that many 100-row pages spread evenly."""
    path = CACHE / f"{dataset.replace('/', '__')}__{config}__{split}__{pages or 'all'}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    first = _get({"dataset": dataset, "config": config, "split": split, "offset": 0, "length": 100})
    total = first["num_rows_total"]
    if pages is None or pages * 100 >= total:
        offsets = range(100, total, 100)
    else:
        offsets = sorted({(i * total // pages) // 100 * 100 for i in range(1, pages)})
    rows = [item["row"] for item in first["rows"]]
    for offset in offsets:
        time.sleep(1.0)     # be polite to the free API (it rate-limits)
        page = _get({"dataset": dataset, "config": config, "split": split, "offset": offset, "length": 100})
        rows += [item["row"] for item in page["rows"]]
    CACHE.mkdir(exist_ok=True)
    path.write_text(json.dumps(rows), encoding="utf-8")
    return rows


def assign(use: str, text: str) -> str:
    """Turn a part's use into train / test / holdout. "split" uses a stable hash, so it never changes."""
    if use != "split":
        return use
    digest = int(hashlib.sha256(text.strip().casefold().encode("utf-8")).hexdigest(), 16)
    return "test" if digest % TEST_SHARE == 0 else "train"


def to_examples(name: str, rows: list[dict], use: str) -> list[dict]:
    """[{text, label, use, source}] for one part; rows without a label or text, or too long, are dropped."""
    spec = SOURCES[name]
    out = []
    for row in rows:
        text = row.get(spec["text"])
        label = spec["label"](row)
        if label is None or not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
            continue
        out.append({"text": text.strip(), "label": label, "use": assign(use, text), "source": name})
    return out


def load(name: str) -> list[dict]:
    spec = SOURCES[name]
    examples = []
    for config, split, use, pages in spec["parts"]:
        examples += to_examples(name, fetch(spec["dataset"], config, split, pages), use)
    return examples


def load_all(uses: set[str]) -> list[dict]:
    return [e for name in SOURCES for e in load(name) if e["use"] in uses]


if __name__ == "__main__":
    from collections import Counter
    for name in SOURCES:
        examples = load(name)
        print(f"{name:24} {dict(Counter((e['use'], e['label']) for e in examples))}")
