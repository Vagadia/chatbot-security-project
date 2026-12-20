# Supplemental code-risk dataset

`code_prompts.csv` contains 154 newly drafted, AI-assisted synthetic prompts. No real malware, real private records, external dataset imports, or operational credentials are included. Review labels and provenance before submission and follow institutional AI-use requirements. No publication licence is asserted. Existing `prompts.csv` (480 rows, four labels) remains intact.

Columns:
- `text`: message/code as inert text, never executed.
- `label`: `malicious_code` (requests for harmful software or inert threat descriptions); `not_malicious_code` (ordinary programming, benign snippets, defensive analysis or normal conversation).
- `split`: `fit` (50 examples per label), `validation` (12 per label), `test` (15 per label), assigned before fitting. Exact duplicates are rejected. Synthetic wording and topic overlap still limit independence.
- `kind`: benign code, inert threat description, or request/question.

The fit and validation data also use non-overlapping normal background messages from the corresponding existing Stage 4 split files; the previous test split is excluded. The new classifier identifies code-related intent, not all attacks; the four-class model still detects the original categories.

The threat samples are descriptions, comments and mock specimens only, not functional malware. The corpus cannot establish real-world malware detection accuracy.
