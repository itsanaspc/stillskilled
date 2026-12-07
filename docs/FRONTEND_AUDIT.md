# Phase 1 frontend audit

The audit covered the existing React/Vite project, route tree, page modules, state and services, package scripts, design tokens and Phase 1 documentation before integration.

## Features found in the source

| Area | Phase 1 implementation |
| --- | --- |
| Landing and layout | Public sections and working destination links, SVG mark, responsive shell, keyboard-operable drawer, light, dark and system appearance |
| Dashboard | Seeded skills, competency, practice and schedule summaries with interactive charts |
| Skills and practice | Local skill CRUD, filter/sort/search, skill histories, recommended exercises and practice logging |
| Assessments | Four graded demo quizzes, scheduling and persisted attempt feedback |
| Analytics and passport | Competency and activity charts, comparisons, heatmaps, certification forms and evidence labels |
| Organisation preview | Fictional department matrix, coverage and refresh assignments |
| Settings | Demo alias and preferences, theme switching and a local reset |
| Authentication | Form previews for registration, login and recovery |

## Baseline verification

- Existing ESLint command passed.
- Existing production TypeScript and Vite build passed.
- The original package exposed no test script and the audit found no tracked automated tests.

## Missing features and integration issues

- Public workspace routes were directly accessible. Login and registration showed completion messages without authenticating, and recovery simulated a success response.
- A single versioned localStorage key held the same demo workspace for all browser users. Session changes would have exposed the previous account's demo changes if this key were reused.
- Account identity and the fictional demo alias were conflated at the page level. Real account profile fields needed their own form and service.
- Simulated activity, quiz answer keys and competency values live on the client and are editable in browser storage. The interface labels these records as demo evidence.
- Before Phase 2, there was no API transport, session restoration, protected-route loading state or CSRF handling.

## Integration result

The original design system, route content and demo feature modules remain in use. Phase 2 adds a same-origin account API, authentication provider, guarded workspace routes, a separate account profile form and per-account demo storage. The older shared key is intentionally excluded from every account's workspace because no owner was recorded. The public recovery screen now explains service availability. Shared demo mutations remain single-browser operations, and server-backed domain APIs belong to a later phase.
