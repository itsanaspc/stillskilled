# Multi-tenancy security

- Session-authenticated and CSRF-protected organization endpoints use the authenticated account as the principal. The route UUID must resolve to an active membership, except the owner's archived summary and the user's limited pending memberships in the workspace directory.
- Mutations use allowlisted fields and validate tenant ownership of member, team, job role and requirement IDs. Tenant, creator, score and membership state are set by the server. Role changes and identity confirmation have dedicated endpoints.
- Organisation-level authorization and per-team scope are applied to detail reads, assignment writes, dashboard calculations, report rows and exports. An unassigned manager has access to their own membership and organisation-wide requirements but no unrelated team members.
- Transactional row locks serialize changes within each organisation. PostgreSQL also enforces one owner, an active-owner invariant at transaction commit, immutable tenant identity and requirement history, and selected cross-table ownership constraints.
- Invitation secrets have 256 bits of randomness. Only SHA-256 digests persist. Links use a browser fragment and submit the token over an authenticated CSRF-protected POST. Acceptance consumes the invitation under a row lock and creates a pending membership. Claim attempts are rate-limited per account. Creation is also rate-limited.
- An administrator must verify identity independently before confirming a claim. Until then the recipient receives only the organisation name and type, membership role and pending status. The confirm action and the account that performed it are audited.
- Personal evidence grants reference existing graded results. A grant must belong to the membership account. Reports resolve grants live and do not export answers, protected question content or other private workspace data. No organisation request enters Recalla's provider context.
- CSV downloads require an authorized, CSRF-protected POST. Export data is computed on demand, text fields are neutralized for common spreadsheet formulas, filenames are fixed, and an export event records the actor, tenant, report kind and time.
- All organisation responses use private no-store caching. Removing a member revokes evidence grants, cancels assignments and removes team and job links. Archived organisations retain the owner and audit history.

Database triggers supplement the Django policy. Access to PostgreSQL itself must be restricted to trusted services and operators. Maintain HTTPS, secret rotation, database backups, audit review and incident response as part of deployment.

[Membership permissions](ORGANISATION_PERMISSIONS.md) · [Evidence privacy](ORGANISATION_PRIVACY.md)
