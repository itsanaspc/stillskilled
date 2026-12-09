# Phase 8 security findings

Severity is qualitative and local to this review. Findings below use code inspection and defensive regression checks.

| ID | Severity | Component and evidence | Impact | Remediation and verification |
| --- | --- | --- | --- | --- |
| SS-08-01 | Medium | Vite's previous private-file policy listed backend and research paths. It omitted ignored QA and test output directories. | Anyone able to reach a development server could be served sensitive build or test artifacts present under its root. | Centralised the private directory list and applied deny rules to Vite development and preview. Browser checks assert 403 and no-store for representative private artifact paths. |
| SS-08-02 | Medium | The configured Django body limit applied when loading the buffered body. API parsers could use the streaming request path. | Large API writes could consume memory before serializer field limits ran. | Buffer API mutation requests through Django's body limit before parsing. The regression test verifies a 413 and no-store for an oversized synthetic login body. A proxy must also enforce an ingress cap. |
| SS-08-03 | Low | Production relied on the local settings module and operator convention for explicit host and email settings. | A risky environment configuration could be accepted when preparing a public instance. | Added a production settings module that forces secure cookie and HTTPS settings, rejects wildcard hosts and invalid trusted origins, and requires HTTPS frontend links plus TLS SMTP for enabled account email. Ran Django deployment checks against this profile. |
| SS-08-04 | Low, open | Registration returns a distinct 409 for an existing email, as covered by the existing sign-up contract. | A rate-limited client can distinguish registered addresses during sign-up. | Preserved the existing registration contract. The new recovery endpoint uses a generic response. Revisit sign-up as part of a verified-email onboarding rollout. |

Security logging now records safe event categories for failed authentication, rate limits, verification and recovery, and Recalla provider failures. Organisation permission changes, invitations, exports and sharing already have tenant audit entries.

No critical or high-severity application finding was confirmed in this targeted review. Synchronous recovery mail can produce timing differences. SMTP and hosting controls require separate verification. [Audit scope](SECURITY_AUDIT_REPORT.md)
