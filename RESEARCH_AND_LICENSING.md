# Research and licensing notes - Stage 4 (reviewed November 12, 2026)

## What established sources say

**OWASP LLM01:2025:** Prompt injection can be direct or embedded in untrusted documents, web pages and tool outputs. Jailbreaking is a related case intended to disregard safety rules. Real systems require multiple defenses; one model cannot guarantee complete protection.  
Source: https://genai.owasp.org/llmrisk/llm01-prompt-injection/

**OWASP prevention cheat sheet:** Keep untrusted content separate from trusted instructions, enforce permissions for tools and actions, apply output validation, and require human approval of high-risk actions. Screening classifiers are useful but insufficient by themselves.  
Source: https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html

**scikit-learn documentation:** `train_test_split(..., stratify=y, random_state=42)` provides a repeatable class-stratified split; `confusion_matrix` uses **true label rows** and **predicted label columns**. The class-wise precision/recall/F1 report helps inspect weaknesses that overall accuracy hides.  
Sources: https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.train_test_split.html and https://scikit-learn.org/stable/modules/generated/sklearn.metrics.confusion_matrix.html

**Hugging Face documentation:** Dataset cards should document source, licence, intended use and limitations. A top-level licence tag does not remove the need to verify source content and attribution obligations.  
Source: https://huggingface.co/docs/hub/en/datasets-cards

## Dataset licence verification table (no external data copied)

| Candidate | Licence statement found | Decision and reason |
|---|---|---|
| `S-Labs/prompt-injection-dataset` | MIT on dataset page/README | Potential supplementary binary data; NOT imported. Obtain and preserve original notice and audit underlying sources first. https://huggingface.co/datasets/S-Labs/prompt-injection-dataset |
| `ai-mitra/prompt-injection-dataset` | MIT metadata/README | Potential supplementary binary data; NOT imported. Review provenance/permissions first. https://huggingface.co/datasets/ai-mitra/prompt-injection-dataset/blob/main/README.md |
| `deepset/prompt-injections` | Page: Apache-2.0; README has Apache-2.0 and an inner CC-BY-4.0 entry | **Ambiguous metadata**: avoid copying until licensing is clarified by dataset owner. https://huggingface.co/datasets/deepset/prompt-injections/blob/main/README.md |

**Selected approach:** Use newly drafted AI-assisted synthetic data only in the first version. This reduces personal-data and third-party dataset licensing concerns. It does **not** automatically establish an open-source licence for the combined project: the group must approve its redistribution terms, document any outside content and comply with university AI-use rules. Each contributor should check their messages before upload.

## Research-informed design tradeoffs

1. **Single-label taxonomy:** Four categories are an assignment requirement, but real attacks overlap. We document a consistent, proposed priority rule. This should be agreed with Girish and Ghanshyam.
2. **Model:** TF-IDF word/bigram features plus class-balanced Logistic Regression follow the assignment and train quickly without a GPU.
3. **Training fairness:** Drop exact normalized duplicates before splitting; use a reproducible 80/20 stratified split; put vectorization inside the training pipeline to prevent feature leakage.
4. **Evaluation:** Report per-class precision/recall/F1, 4x4 confusion matrix, normal->attack FPR and attack->normal FNR, plus representative errors. A synthetic test estimate is not real-world protection.
5. **Defense in depth:** Independent authorization, rate limits, safe logging, input length checks, and restricted tool permissions belong to Girish's server. The classifier's `allow` is not a right to access protected resources.
6. **Upgrade path:** Collect independent realistic benign examples and adversarial edge cases. Review labels by multiple people, separate paraphrase families between splits, and calibrate decision thresholds only on a separate validation set. Then re-evaluate on an untouched test set.

## Public datasets used from December 2026 (model v2)

The trained model (`models/prompt_guard.joblib`) now also learns from public datasets. They are downloaded by
`external_data.py` into `.benchmark_cache/` (not committed); no dataset text is stored in this repository.
Licences were read from each dataset's Hugging Face page on 2026-12-20. Re-check them before any commercial release.

| Source (Hugging Face) | Licence | Used for |
|---|---|---|
| deepset/prompt-injections | Apache-2.0 | training (train split); measuring (test split) |
| jackhhao/jailbreak-classification | Apache-2.0 | training (train split); measuring (test split) |
| OpenAssistant/oasst1 (user turns only) | Apache-2.0 | training (train sample); measuring (validation sample) |
| yanismiraoui/prompt_injections | Apache-2.0 | training (80%); measuring (20%, fixed by text hash) |
| TrustAIRLab/in-the-wild-jailbreak-prompts | MIT | training (80%); measuring (20%, fixed by text hash) |
| Lakera/gandalf_ignore_instructions | MIT | measuring only (never trained on) |
| Lakera/mosscap_prompt_injection | MIT | measuring only (never trained on) |
| databricks/databricks-dolly-15k | CC BY-SA 3.0 | measuring only (never trained on, so share-alike does not reach the model) |

Attribution: the model was trained in part on the datasets above; their authors are credited here as the
Apache-2.0 and MIT licences require. Some public jailbreak prompts contain offensive text; they are used only
as examples of attacks.

## Tried and rejected: Llama Prompt Guard 2 (2026-12-30)

Meta's `meta-llama/Llama-Prompt-Guard-2-86M` (Llama 4 Community License, gated) was tested as a second detector
next to model v2 (flag at 0.50, block at 0.90, fixed before measuring). On the held-out public data it cut missed
jailbreaks (jackhhao 10.2% -> 2.4%, in-the-wild 14.1% -> 6.8%) but did not change deepset (35.0%) and raised
harmless role-play prompts wrongly blocked from 6.2% to 42.5%. It treats any "you are now X" instruction as an
attack, while this project labels role-play as normal. It was removed; the results are kept in
`reports/external_benchmark_prompt_guard2.json`.
