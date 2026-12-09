# Security plan

StillSkilled retains the existing session, CSRF, and rate-limit identifiers during the rebrand. This keeps existing sessions and browser preferences usable. [Compatibility inventory](REBRANDING_REPORT.md)

## Active Phase 2 controls

- Django manages hashed passwords, server-side sessions, session rotation and logout invalidation. Registration enforces a 12-character minimum, common/numeric password checks and similarity checks.
- Session and CSRF cookies are HttpOnly and use SameSite=Lax. HTTPS mode enables Secure cookies, HTTPS redirects and HSTS. Development mode is intended for loopback HTTP.
- CSRF protection covers registration, login, logout and profile changes. Vite proxies the API on the same origin and the backend exposes no cross-origin API policy.
- Only active users can authenticate. Profile changes use an explicit allowlist and are derived from the session user. Public registration always creates an individual.
- The admin site requires an active Django staff superuser. It supports search, status and permissions. The PostgreSQL connection uses the dedicated non-superuser role.
- Registration and login use database-backed fixed-window counters. Login has separate source-address and normalized-email buckets. Admin login has its own source-address bucket. Identifiers are HMACed and updates are atomic. The current trusted address is `REMOTE_ADDR`.
- Runtime settings use an ignored `backend/.env` or process environment. The example contains empty secret and password values. API responses keep the credential failure generic and prevent caching.

## Current limits

Registration returns a conflict for an unavailable email, allowing an observer to distinguish registered addresses. Secure delivery and verification flows are still unavailable. Local demo records remain editable in browser storage and serve only as examples. The live workspace uses the authenticated API and stores its records in PostgreSQL.

## Phase 3 workspace controls

- Private skills and portfolio rows are scoped to the authenticated account. Practice and evidence selectors also enforce the ownership of the linked tracked skill.
- Cross-account detail requests return 404. A foreign or inactive resource submitted as a relation is rejected. Account and protected record fields are absent from write contracts and are rejected if submitted.
- Practice and catalogue writes retain Django session and CSRF validation. The server validates ranges, timestamps, and activity choices. PostgreSQL enforces relationships, scoped unique names, and numeric bounds.
- Evidence creation assigns the self-reported source on the server. Evidence and user records are view-only in admin. Only system catalogue and category administration permit edits through the platform admin.
- Demo examples remain separate from saved activity. An unavailable local demo snapshot does not block the signed-in user from accessing database-backed records.

The built-in limits cover application attempts. A future ingress should supply a trusted client address and add upstream abuse controls. Never accept a forwarded-client header from an untrusted request. Clean up expired rate windows and sessions on a regular schedule if the service is operated continuously.

## Phase 4 assessment controls

- Session authentication and CSRF cover assessment mutations. Owner-scoped queries cover the tracked skill, attempt, result and schedule. Catalogue routes expose current published versions. In-progress responses omit rubrics, answer keys and explanations.
- Starts, saves and submissions are rate-limited per account. The server controls expiry. Row locks serialize grading, and the grade, evidence and schedule update share a transaction.
- PostgreSQL protects published snapshots and assessment evidence provenance at the database boundary. Platform admin authoring is restricted to authorized staff. [Assessment security](ASSESSMENT_SECURITY.md) · [Validation plan](ASSESSMENT_VALIDATION_PLAN.md)

## Phase 5 retention controls

- Member queries reuse account-scoped tracked skills. Live reads use private cache headers and produce no writes. History and forecast for foreign tracks return 404. Responses omit assessment answer keys and practice notes.
- Authorized platform administrators can add validated configuration versions. PostgreSQL protects historical configuration and snapshot inputs. Ordered row locks and a unique UTC-day key protect concurrent snapshot generation.
- Retention indices are planning estimates. Profile evidence, measured assessment performance, practice and estimated retention remain separate.

## Phase 6.1 research and bank controls

- Published answers and grading rules remain on the server. PostgreSQL protects locked questions, their options and published membership. Vite development and preview deny direct reads of backend source and the private export folder.
- Consent writes use session authentication, CSRF, the current policy and the caller's account. Research admin can review events and view aggregate counts. The API exposes neither export files nor participant-level readiness.
- Explicit management commands write pseudonymized features and labels only to a new ignored export directory. Custodians check package integrity and consent invalidations before use. Withdrawals and erasure mark older copies for deletion. [Research consent](RESEARCH_CONSENT_POLICY.md) · [Dataset operations](DATASET_READINESS.md)

## Phase 6.2 preparation controls

- Local commands verify policies, consent invalidation and file integrity, then match rows to the authorized database cohort. Recomputed hashes alone cannot authorize changed records.
- Reports suppress small distribution cells. Predictor files omit identifiers and follow-up data. Prepared packages have a signed manifest and require the original source to be revalidated before reuse.
- Commands accept only bounded CSV and JSON in the private export location. Preparation writes only on explicit operator request. Invalidation and deletion rules apply to both source and derived packages. [Pipeline security](ML_PIPELINE_SECURITY.md)

## Phase 6.3 experimental model controls

- Persistent training and registry changes require explicit local platform administrator authorization. Admin browser access is read-only and aggregate. Ordinary members cannot start experiments or load named artifacts.
- Inference checks account ownership, active consent, cutoff, baseline, trained scope and live model approval. The artifact format is bounded numeric JSON authenticated by an installation signature and a registry checksum. No untrusted object deserialization runs.
- Registry access rechecks the privacy marker. Withdrawal blocks approval and prediction, including when older artifact copies still exist. Holdout uniqueness prevents repeat confirmation within a protocol. [Model security](ML_MODEL_SECURITY.md) · [Invalidation](ML_MODEL_INVALIDATION.md)

## Future controls

- Establish account recovery, email verification, delivery abuse protections and admin MFA.
- Authorize organisation operations through membership and explicit object scope. Cover boundaries with integration tests.
- Evaluate question validity and define appeals, correction and review policies before using assessments in consequential decisions.
- Define data retention, exports, deletion, consent, audit events and backup practices before wider deployment.

## Phase 6.4 learning privacy

Learning plans and feedback are private account data for operational personalization. Learning APIs use existing session authentication, CSRF protection, database-backed generation throttling and explicit ownership checks. The topic API projects marks and topic metadata while excluding question answers and answer keys. Provider links are editorial, HTTPS-only and opened without a referrer. Resource admin excludes private plan records. See [Learning engine security](LEARNING_ENGINE_SECURITY.md).


## Recalla AI boundary

Recalla uses Django-only provider secrets, explicit provider-specific opt-in, authenticated and CSRF-protected writes, and separate PostgreSQL quotas and concurrency controls. Users can delete chat history. Completed account facts and review links are assembled server-side. Active assessments suspend new replies and informal exercise reveals. The browser displays model output as restricted Markdown text. See [Recalla security](RECALLA_SECURITY.md) and [Recalla privacy](RECALLA_PRIVACY.md).

## Phase 7 tenant controls

The organisation app uses tenant-scoped membership authorization, role policies, object filters and PostgreSQL relationship guards. Invitation claims are single-use and require independent identity confirmation before activation. Reports use current evidence grants and no-store responses. CSV cells that could be interpreted as formulas are neutralized and export work is audited. Recalla, research records and personal practice data remain account-scoped.

[Multi-tenancy security](MULTI_TENANCY_SECURITY.md) · [Organisation privacy](ORGANISATION_PRIVACY.md)

## Phase 8 controls

The production settings profile forces HTTPS and secure cookies. Trusted hostnames and HTTPS CSRF origins are checked at startup. Account email is disabled by default and needs separate TLS SMTP configuration for production. Password recovery uses verified addresses, one-hour single-use links and session invalidation.

API writes enforce the application body limit. Vite development and preview deny private artifact paths. Authentication, rate-limit, account-email and Recalla provider events use operational logging without credential values or request text. Tenant audit events continue to cover permission and evidence changes.

[Findings](SECURITY_FINDINGS.md) · [Account security](ACCOUNT_SECURITY.md) · [Production checks](PRODUCTION_READINESS_CHECKLIST.md)
