# Phase 8 security audit report

## Scope

Reviewed the local StillSkilled application, its Django authentication and account email paths, organisation authorization and report scopes, Recalla provider boundaries, Vite private-file handling, platform settings and dependency inventories. Used defensive code review, regression tests and disposable database verification. The applicable categories come from the [OWASP Top 10:2025](https://owasp.org/projects/top-ten) and [OWASP API Security Top 10:2023](https://api-security.owasp.org/editions/2023/en/0x11-t10/).

## Findings and verification

The [findings register](SECURITY_FINDINGS.md) lists the confirmed configuration and resource controls, remediation, verification evidence and the open sign-up enumeration risk. Limits, session and email behavior appear in the [account security guide](ACCOUNT_SECURITY.md). Deployment dependencies and exact verification commands appear in the [production checklist](PRODUCTION_READINESS_CHECKLIST.md).

Tenant verification exercised two organisations and separate accounts, scoped manager access, owner transfer, revoked memberships and invitations, report and CSV authorization, and withdrawal of evidence. The PostgreSQL 18.7 smoke exercised concurrent single-use claims, an explicit cross-tenant relationship guard and transactional ownership transfer. The temporary schema was removed.

Recalla's provider keys remain server-side. Cloud preferences, quotas, timeouts, duplicate turn protection and assessment restrictions were exercised by the existing tests. The endpoint selection and redirect policy are controlled by server configuration. The browser renders a small Markdown subset as text and links come from separately validated references. Organisation screens retain personal context only. The review did not attempt offensive prompt exploitation.

## Scans and residual risks

The npm and Python advisory scanners reported zero known vulnerabilities in the scanned inventories. A local credential scanner checks configured values without printing them, common token patterns, ignored artifact paths, the Git index, reachable history and reflogs, and built frontend files. Pattern-based scanning cannot establish that all private material is absent.

A Gemini key and model were configured. Live generation was skipped because free-tier billing could not be verified against the zero-cost budget. No real SMTP delivery or end-to-end hosting behavior was verified. OWASP ZAP was unavailable, and authenticated DAST, physical-device testing and production load testing were outside the completed verification. See the [performance report](PERFORMANCE_REPORT.md).

## Verification results

| Check | Result |
| --- | --- |
| Django | 158 passed |
| Playwright development and production preview | 25 passed in each |
| PostgreSQL 18.7 | Tenant concurrency and isolation smoke passed. Synthetic schema removed. |
| Local migration | `accounts.0002_user_verified_email` applied. Migration checks passed. |
| Ruff lint and format, ESLint, TypeScript, Vite build, Django system checks and pip check | Passed |
| Django deployment check | Completed with W005 and W021. Subdomain HSTS and preload require the hosting decision. |
| npm audit and pip-audit | Zero reported advisories. Python inventoried 23 packages with no skips. |
| Credential scan | Zero indicators across the workspace, index, 622 historical/reflog blobs and 49 build files. |

The optional Ruff security rules flagged three disposable password fixtures and the Recalla HTTP request sink. The sink review found server-validated provider endpoints, disabled redirects and no ordinary-user URL inputs. These static flags did not establish a vulnerability.
