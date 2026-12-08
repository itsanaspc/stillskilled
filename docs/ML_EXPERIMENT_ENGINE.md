# Phase 6.3 experiment engine

Phase 6.3 adds an offline Scikit-learn experiment runner, a PostgreSQL lifecycle registry, signed numeric artifacts, and an account-scoped experimental prediction service. The application trains only in response to an explicit local operator command. The member interface still presents observed assessment performance and Phase 5's deterministic retention estimates.

1. Verify the Phase 6.1 source and signed Phase 6.2 prepared package against current research eligibility.
2. Rebuild the prepared assignments, compare predictor, label and grouping rows, and rerun readiness and leakage checks.
3. Fit the score persistence, training mean, elapsed-time and candidate estimators using training rows. Rank candidates on validation.
4. When validation clears the improvement and bias criteria, confirm the selected candidate once on the reserved final partition, alongside the baselines. Record evidence even if the candidate fails.
5. Store a signed report. A model is eligible for operator review only when confirmation passes. Eligible evaluation does not grant approval.
6. An approved model can predict within explicitly observed scope for an owned, eligible open assessment attempt.

The pipeline uses the existing training dependencies. Ordinary Django imports remain lightweight. A local command can check status and readiness before interactive authorization or numerical fitting. The real workspace currently has no eligible pairs. Its registry contains no approved models, and prediction is unavailable. [Training workflow](ML_MODEL_TRAINING.md) · [Lifecycle and registry](ML_MODEL_REGISTRY.md)
