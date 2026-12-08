# Phase 3.5 rebranding report

StillSkilled is the current product name. SkillExpiry appears here as the historical name of the same application.

## Reference audit

| Classification | References found and disposition |
| --- | --- |
| User-facing branding | Navigation and sidebar lockup and label, landing copy and old tagline, footer, login, profile copy, API client errors, and browser title. Updated to the new name or current capability wording. The other workspace screens use the shared shell. |
| Documentation | README, architecture, roadmap, security, API, and product scope documents now use StillSkilled. Examples retain literal setup identifiers wherever operators must type them. |
| Package metadata | The private npm package name is `stillskilled` in both manifests. The package description uses the new title. |
| Database and environment | `skillexpiry_db`, `skillexpiry_user`, and the `skillexpiry` Conda environment remain the installation identifiers. The database defaults, environment template, verification command, and documented commands keep those values. |
| Browser storage | `skillexpiry.public.theme` and `skillexpiry.demo.v2.<account UUID>` remain readable so existing themes and demo history stay available. |
| Authentication and security | `skillexpiry_session`, `skillexpiry_csrf`, `skillexpiry-session`, and `skillexpiry.auth-window` remain in use to retain incoming sessions, CSRF cookies, cross-tab session updates, and rate-limit windows. The cookie assertions and browser fixtures deliberately use their original identifiers. |
| Internal configuration | `SKILLEXPIRY_API_TARGET`, `SKILLEXPIRY_TEST_BROWSER_CHANNEL`, `SKILLEXPIRY_TEST_DB`, `SKILLEXPIRY_TEST_PREVIEW`, and `SKILLEXPIRY_TEST_PYTHON` remain supported so existing local scripts and test commands work. |
| Historical reference | The original name identifies the rebranding milestone. |

The audit covered repository source, assets, tests, documentation, build configuration, and the environment template. The private environment file and generated or dependency directories are outside the source audit.

## Implementation and verification

React uses centralized brand copy and light and dark SVG wordmarks. A shared compact SVG serves as the favicon and collapsed-sidebar mark. Vite adds the title, current-capability description, and social metadata to served and built HTML. The landing preview illustrates practice records, and the simulated assessment and organisation screens retain their demo labels.

The Django admin header, browser title, and index heading use the new name. Django modules, app labels, models, migration files, API routes, and response schemas retain their existing names and behavior. Compatibility uses the existing browser identifiers and requires no storage migration.

Regression coverage includes the existing authentication, profile, catalogue, practice, archive, and evidence flows, along with branding, responsive navigation, themes, and the legacy preference key. PostgreSQL verification uses read-only queries against the existing database.

## Results

| Check | Result |
| --- | --- |
| Django tests | 31 passed, including admin branding and session compatibility assertions |
| Chrome Playwright | 8 passed in development and 8 passed against the production preview |
| Ruff, ESLint, TypeScript, and Vite production build | Passed |
| Django system and migration checks | Passed, with no pending migrations or model changes |
| PostgreSQL 18.7 | Connected with the configured dedicated role. Read-only fingerprints matched before and after for 11 tables |
| Source audit and npm metadata | Remaining old-name references are the documented historical and compatibility identifiers. The manifest and lockfile agree |

The live practice and evidence tables were empty during the PostgreSQL comparison. The isolated suites exercised those creation and persistence flows. Social metadata is text-only for this local release.
