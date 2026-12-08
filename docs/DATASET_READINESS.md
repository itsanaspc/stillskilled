# Dataset readiness and export operations

Run from the repository root with the existing Conda environment:

```powershell
python backend/manage.py ml_data_readiness
python backend/manage.py ml_data_readiness --skill 1
python backend/manage.py export_ml_dataset --dry-run
python backend/manage.py export_ml_dataset --output .research-exports/pilot-001
python backend/manage.py export_ml_dataset --check .research-exports/pilot-001
```

Readiness includes aggregate participation, completed attempts during current opt-in periods, eligible pairs and represented participants, skill and difficulty coverage, time gap, question overlap, missing practice rates and exclusions. An observation can be excluded before grouping. A valid first result becomes a possible baseline and counts under no prior suitable attempt. Exclusion totals therefore describe pipeline decisions and do not count distinct people. Missing-data rates use eligible pairs as the denominator. Null rates mean there were zero pairs.

The output directory must be new and directly under the repository's ignored `.research-exports` directory. Export files are created only by the operator command. Dry-run creates no files. The manifest identifies policy versions and summarizes the same eligibility decisions as the report. No automatic API or admin export is available. Platform admin exposes an aggregate readiness view.

Use an empty report to record insufficient data, not to invent records or declare a minimum universally sufficient sample size. Opt-in selection, survivorship of completed repeat attempts, question reuse and incomplete practice reporting can all affect the dataset. Default live verification runs aggregate and dry-run commands. Temporary synthetic engineering checks never enter an operator's research export. [Consent and deletion procedures](RESEARCH_CONSENT_POLICY.md)
