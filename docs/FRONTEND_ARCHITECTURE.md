# Frontend architecture

StillSkilled uses React, TypeScript and React Router in declarative mode. Vite serves the local app, inserts brand metadata, and splits page modules by route. Tailwind CSS provides reset and utilities. CSS custom properties define the colour tokens for light and dark appearance. Lucide icons and Recharts charts share those tokens.

| Directory | Responsibility |
| --- | --- |
| `src/assets` | StillSkilled compact SVG mark and theme-specific wordmarks |
| `src/config` | Central product copy and logo references |
| `src/components` | Shared controls, dialogs, chart wrappers and content states |
| `src/layouts` | Public navigation and workspace shell |
| `src/pages` | Route-level composition and page interaction state |
| `src/features` | Skill forms and competency calculations |
| `src/hooks` and `src/context` | Demo state, mutation feedback and theme application |
| `src/services` | Async mock service, validation and versioned local persistence |
| `src/types` and `src/data` | Domain types and sample fixtures |
| `src/utils` | Calendar-date helpers |

## State and data flow

`DemoProvider` loads the workspace through `DemoService`. Components read the snapshot with `useDemo` and use `useDemoAction` for form submissions. Each mutation validates against current storage, writes a single complete snapshot and returns it to the provider. Skill removal clears associated practice, results and scheduled assessments in that same write. Calendar dates are stored as local YYYY-MM-DD dates.

The dashboard and analytics derive display values from the same skill, practice and result records. Filters and form state remain at the page or component level. The app offers a recovery reset when workspace storage cannot be read. Multiple open tabs may display different snapshots until reloaded. The local service assumes a single active user session and provides no transactional cross-tab access.

## Live API adapter

Live workspace pages consume typed services using the same-origin API client. `assessmentApi.ts` handles the assessment catalogue, attempts, results and schedule. The attempt page loads saved responses and uses the server time with a monotonic browser countdown. The grading API owns the rubric and the actual submission deadline. Browser-local answer keys are confined to the existing simulated quizzes on the demo route.

`retentionApi.ts` provides the retention read paths. Portfolio and Passport request the visible tracked IDs in one call. Shared panels show separate risk, evidence quality, assumptions and recommendations. Skill Detail and Analytics visualize real saved dates. The forecast shows three modeled horizons. Chart values are also available as text. Sample retention remains in Demo Analytics.
