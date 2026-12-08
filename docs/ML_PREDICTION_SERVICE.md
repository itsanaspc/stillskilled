# Experimental assessment score prediction

`GET /api/v1/me/skills/{id}/assessment-prediction/` is an authenticated, owner-scoped read with optional `attempt` ID. Foreign skills and attempts return 404. It accepts no feature payload or model path and is rate limited by account.

The default response has status `unavailable`, a reason, and a null prediction. When a model is approved and valid, prediction also requires a currently consenting member, an owned open assessment attempt on an active tracked system skill, and an earlier, suitable comparable graded result. The cutoff is the follow-up attempt's start. The service includes practice records only where their activity, entry and last edit predate that cutoff. The baseline must have completed at least a day earlier.

The model's observed training scope must include the exact assessment version, grader, difficulty and catalogue skill. The elapsed time and baseline score must be within the observed ranges for that scope. A successful response separates the raw regression score from the value bounded to 0–100 for presentation, and labels the model experimental. No confidence percentage or interval is invented.

The existing Phase 5 retention and recommendation routes continue to work even if prediction is unavailable. No UI displays an active model. Assessment results, retention estimates and predicted assessment scores remain separate concepts. [Model limitations](ML_MODEL_EVALUATION.md)
