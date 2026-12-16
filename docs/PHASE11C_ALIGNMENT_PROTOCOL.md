# Phase 11C frozen alignment protocol v1

Dataset: `benchmarks/PHASE11C_ALIGNMENT_DATASET.json`, SHA-256 `3296a305c10a840d2a8ec65b76afbeb6530b3d979d1bd148becbbe662913d044`.

This is an author-created synthetic evaluation: 18 single-proposal cases, nine development and nine held-out. Labels were fixed before implementing or running the alignment gate. The held-out cases are same-author and must be run once without tuning to their outcomes. Multiple paraphrases of a substitution mechanism are not independent defects.

The experimental alignment task compares source meaning to the proposal, not candidate behaviour. `ALIGNED` means the source and proposal agree within a declared controlled-English fragment; it does not prove unrestricted natural-language entailment or approved intent. `MISMATCH_*` means a specific parsed component conflicts. `UNRESOLVED_*` abstains when the component cannot be justified. A mismatch or abstention has no release authority.

For identical retained proposals, compare: A strict Pydantic structure; B A plus exact source span; C existing full deterministic `admit_batch`; D C plus the proposed alignment gate. Record per-case statuses and elapsed local time. Count true alignment retention, semantic substitutions retained, valid paraphrases rejected, unresolved cases, and uncovered subcases, with both case and proposal denominators. Human review remains required for all experimental decisions. Do not relabel C's original result after seeing D. No model calls or sampling are part of this study.

The supported fragment, implementation and any deviations must be documented separately. Unknown language is unresolved, never silently mapped to an approved operation. The original Phase 11B live output and all prior artifacts remain unchanged.
