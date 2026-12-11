# tools/verify/review_eval/

Past changes of this project as review cases, to try how well a reviewer finds this project's
own bugs: `cases.toml` (incidents that shipped a bug, and controls that stayed clean),
`bundle.py` (what a reviewer is handed for a case) and `runs.toml` (each replay, case by
case).

A new case is one more `[[case]]` in `cases.toml`, whose head says what each field means; new
cases get a held-out draw of their own ([docs/REVIEW_EVAL.md](../../../docs/REVIEW_EVAL.md),
"Tuning and held-out cases").

Read [docs/REVIEW_EVAL.md](../../../docs/REVIEW_EVAL.md) before making bundles or scoring a
replay; the rules a reviewer goes by are in [docs/REVIEW.md](../../../docs/REVIEW.md).
