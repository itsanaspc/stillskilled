# StillSkilled v1.0 release checklist

## Local handoff

- [x] Dockerfile, pinned production Python runtime dependencies, static collection and single-origin routing.
- [x] Closed registration, disabled email, TLS-only production database settings and separate readiness checks.
- [x] 163 Django tests and 25 Playwright tests in each browser mode. Focused coverage includes release settings, SPA and API separation, missing settings and closed registration.
- [x] Ruff, ESLint, TypeScript, build, system, migration and credential checks. The deployment check reports two deliberate HSTS warnings for subdomains and preload.
- [x] Local backup restored into a disposable PostgreSQL database. Fresh release initialization and its rerun passed in a separate empty database.
- [x] Same-origin browser login, protected-route refresh, static asset caching and 404 behavior checked locally.
- [ ] Build and start the Linux image on Render. The local workstation has no Docker runtime.

## Operator actions

- [ ] Create a free Neon project and initialize a fresh database using the direct URL.
- [ ] Create a production administrator interactively. Set the pooled URL and required server secrets in Render.
- [ ] Approve the publication step and connect the private branch to a Render Free Docker Web Service.
- [ ] Deploy and confirm HTTPS, cookies, CSRF, protected deep links, static assets, closed registration and restart persistence.
- [ ] Confirm the free-tier usage limits and run an authorised hosted Gemini smoke test if eligible. Keep rule-based mode available.
- [ ] Verify off-repository backup and isolated restore, and confirm rollback steps.
- [ ] Update the demo URL and publish the release from the verified commit after approval.

[Deployment guide](DEPLOYMENT_GUIDE.md)
