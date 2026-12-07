# Authentication flow

1. The frontend requests `GET /api/v1/me/` at startup. A valid session restores the profile. An anonymous visitor is taken to login when opening a workspace route. Temporary API failures show a retry screen.
2. Before any mutation the frontend fetches `GET /api/v1/auth/csrf/`. Django supplies an HttpOnly CSRF cookie and returns a masked token in the JSON body.
3. Registration and login submit JSON and the masked token in `X-CSRFToken`. Django validates CSRF on anonymous requests, validates credentials or password policy and establishes a server-side session. Django rotates the CSRF secret on login and flushes a previous session when switching accounts.
4. The frontend retains the account response in memory. A successful login or registration returns to the requested workspace path. The account UUID determines a separate local demo snapshot.
5. The settings form PATCHes only the authenticated account's profile. The API rejects all privilege fields. The fictional demo alias stays in the local demo snapshot.
6. Logout uses a protected POST and invalidates the server session. The frontend clears its in-memory identity and notifies other tabs to recheck their session.

Django cookies use HttpOnly and SameSite=Lax. HTTPS settings enable the Secure cookie attribute. Credentials and API tokens are absent from browser localStorage. The CSRF token is fetched when needed and retained only for the request. The public landing theme setting and account-specific demo snapshots are browser-local.

Email verification and password recovery are unavailable until there is a delivery system and a tested token lifecycle.
