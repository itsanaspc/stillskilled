# Account security

StillSkilled uses Django sessions, PBKDF2 password hashing and Django password validation. Django rotates the session on sign-in and invalidates it on logout. Writes require CSRF verification. Login errors use a shared message and rate limits apply by connection address and normalized account identity. Registration still returns an explicit conflict for an existing email to support the current sign-up flow.

## Verification and recovery

Account email defaults to disabled. Sign in and request a verification link from **Settings**. Recovery is available from **Forgot password?** only for active ordinary accounts with a verified email and usable password. Platform administrators use their operational recovery process. Existing accounts start unverified.

Both flows use Django's keyed, timestamped token mechanism with a one-hour lifetime and purpose separation. Links place the account ID and token in the browser fragment. The browser submits them in a CSRF-protected POST. Confirmation locks the account row and invalidates the token after successful use. A password reset updates the session authentication hash and invalidates existing sessions when next used. Request responses are generic for eligible and ineligible accounts. Synchronous SMTP may introduce observable timing differences.

Email is read-only in the self-service profile. A privileged change through the account model clears the previous verified address. Ordinary members continue to follow independent administrator confirmation for organisation invitations.

## Mail configuration

- Local development can use `ACCOUNT_EMAIL_MODE=console`, `ACCOUNT_FRONTEND_ORIGIN=http://localhost:5173` and an explicit `ACCOUNT_FROM_EMAIL`. Console mail displays complete links in the private developer console. Use disposable accounts and keep those logs private.
- Tests use Django in-memory mail. Automated checks cover expiry, replay, generic responses, CSRF, password validation, throttling, and session invalidation.
- Production may enable `ACCOUNT_EMAIL_MODE=smtp` only with HTTPS link origin, an approved sender, and working TLS SMTP. Leave it disabled until delivery and mailbox ownership are validated in the target environment. Application audit logs record event categories and omit addresses, tokens and message bodies.
