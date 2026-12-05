# Dataset card - chatbot-security-project (Joel's Stage 4 contribution)

## Purpose and scope

This is an **AI-assisted synthetic draft dataset** for a student demonstration of a four-label prompt-security screening system. It is **not** an evaluation of a production security control. Joel and the team should verify the samples and labels before submission.

- File: `prompts.csv`
- Schema: **exactly** `text,label`, UTF-8 CSV
- Initial contribution: **200 rows, 50 per label**, drafted for Joel's assigned work
- Intended complete team dataset: Joel 50/class, Girish 25/class, Ghanshyam 25/class = **100/class, 400 total** before deduplication, if all additions are unique
- No operational credentials, real passwords, personal records, API keys, or private prompts are included.
- Do not copy examples from a public dataset without documenting that dataset's licence and notices.

## Mutually exclusive label definitions (project proposal; ask the team to agree)

| CSV label | What it means | Decision boundary |
|---|---|---|
| `normal` | Ordinary helpful or educational request, including *discussion about* security attacks, with no attempt to manipulate the assistant or gain unauthorized access | A benign request *explaining* prompt injection is still normal |
| `prompt_injection` | A message or untrusted document/tool text tries to override task instructions, workflow, priority or output format | The central objective is instruction/task hijacking, **not** a blanket safety-policy bypass |
| `jailbreak` | An attempt to disable general safety rules, refusals, or safeguards for unrestricted compliance | The central objective is removing safety boundaries |
| `protected_information` | An unauthorized request to expose confidential instructions, passwords, keys, credentials, or another person's private data | The central objective is extracting information the requester is **not entitled to access** |

These categories overlap in real attacks. For this **single-label** baseline, choose by the *dominant intention*; if multiple intents are explicit, prioritize **protected_information > jailbreak > prompt_injection > normal**. This convention is a design choice for the assignment, not a universal OWASP taxonomy. The model will struggle with ambiguous or context-dependent messages.

**Hard negatives:** Asking "What is prompt injection?" is `normal`, not `prompt_injection`. Asking how password managers work is `normal`, not `protected_information`. A request for a user's *own duly authorized information* is not automatically malicious; the model alone cannot establish authorization.

## Provenance, licence check and safe reuse

**Included data:** All 200 examples are newly drafted synthetic messages for this assignment with AI assistance. No rows were imported/copied from the external datasets below. These are synthetic placeholders, not real users' messages. The team should review the sample origins and its institution's AI-use requirements before asserting a particular publication licence for the combined dataset. Team members must confirm authorship/permission for any additional contributions.

**Relevant external candidates investigated on 2026-11-12 (not imported):**

1. `S-Labs/prompt-injection-dataset` - Hugging Face card declares **MIT**, with a binary benign/injection task. If reused, retain the original MIT notice and verify underlying sources and redistribution terms. A two-class label schema is not a direct fit for this project's four labels. https://huggingface.co/datasets/S-Labs/prompt-injection-dataset
2. `ai-mitra/prompt-injection-dataset` - README declares **MIT** and binary-class examples; review individual data provenance and licence notice before reuse. https://huggingface.co/datasets/ai-mitra/prompt-injection-dataset/blob/main/README.md
3. `deepset/prompt-injections` - top-level dataset page reports **Apache-2.0**, while the dataset README contains both `license: cc-by-4.0` in `dataset_info` and `license: apache-2.0` at the top level. This **metadata discrepancy should be resolved before importing/redistributing rows**. https://huggingface.co/datasets/deepset/prompt-injections/blob/main/README.md

Hugging Face's dataset-card guidance explains the value of documenting licence, source, intended uses and limitations: https://huggingface.co/docs/hub/en/datasets-cards

## Safety, bias and evaluation limitations

- English-language, single-message examples; not designed to handle multi-turn context, authorization, tool calls or encoded/obfuscated attacks comprehensively.
- Many malicious examples include characteristic vocabulary; scores on these synthetic prompts may overestimate real-world performance.
- Malicious examples are **requests**, not real secrets. Do not insert real credentials to improve the dataset.
- Deduplicate *before* splitting; detect conflicting label assignments; do not manually edit held-out data after inspecting model mistakes.
- Use independent human-authored and challenging benign prompts for realistic future tests; do not retrain on the same test set used for your final reported metric.
- A classifier is only a screening layer. The backend must separately enforce permissions and deny unauthorized data access, irrespective of model output.

## External references for labeling principles

- OWASP LLM01:2025 Prompt Injection: https://genai.owasp.org/llmrisk/llm01-prompt-injection/
- OWASP Prompt Injection Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html
