# Retention engine

Phase 5 adds an experimental relative retention index to the StillSkilled workspace. The Django retention module consumes existing snapshots of published assessments, their linked competency evidence, recorded practice and reassessment preferences. The original assessment and practice records stay under their existing applications.

The calculation module implements the pure model and forecasts. Selectors load source records in batches. The engine produces current views, explanations and copied snapshot inputs. Recommendations are stateless and recomputed from current evidence. The React workspace shows the same read-only decision on Dashboard, My Skills, Skill Detail, Analytics, Competency Passport and Upcoming reassessments.

## Capturing history

Live queries calculate at request time. They do not save snapshots, grades, or recommendations. Run these commands from the repository root with the existing Conda environment active.

```powershell
python backend/manage.py refresh_retention --dry-run
python backend/manage.py refresh_retention
python backend/manage.py refresh_retention --user <account-uuid> --skill <catalogue-skill-id> --batch-size 100
```

Only active tracked skills are refreshed. Each successful write captures the first snapshot for that skill on that UTC day, including an unknown state if evidence is insufficient. A matching daily row is skipped on reruns, including after a new config or assessment on the same day. Live views reflect the change immediately. Processing is transactional per batch and the command resumes at unwritten rows on a later run.

Use Windows Task Scheduler to run the active Conda Python executable with arguments `backend/manage.py refresh_retention` and set the working directory to the repository root. The scheduler process must have the existing local environment settings and database access. No service scheduler is bundled. Historical charts show recorded refresh days only. Old entries keep their recorded inputs even if the source evidence is later removed.

See [model assumptions](RETENTION_MODEL.md), [evidence policy](RETENTION_EVIDENCE_POLICY.md), [recommendations](RECOMMENDATION_ENGINE.md) and [endpoint contracts](API_SPECIFICATION.md).
