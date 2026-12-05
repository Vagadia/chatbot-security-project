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
