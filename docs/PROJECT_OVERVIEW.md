# Project overview

**StillSkilled – Intelligent Skill Retention and Competency Management Platform**

**You learned it. Can you still do it?**

StillSkilled is an intelligent competency management platform designed to help individuals and organisations track professional skills, evaluate proficiency, identify potential skill deterioration and recommend timely practice to maintain competency.

The current workspace supports skill tracking, practice logs, self-reported proficiency, timed server-graded assessments, dated evidence and experimental retention estimates. Organisation workspaces support teams, versioned competency requirements and member-controlled evidence sharing. Calibrated predictions remain a planned capability.

## Phase 1 scope

| Area | Local demo capabilities |
| --- | --- |
| Landing | Skill decay explanation, product features, workflow and use cases |
| Personal overview | Skill counts, latest demonstrated scores, refresh queue, recent practice, score trend, risk distribution and upcoming assessments |
| Skills | Portfolio search, category and risk filters, sorting, CRUD and skill-specific evidence |
| Assessments | Available, scheduled and completed views, four quizzes, scheduling and answer feedback |
| Practice Centre | Skill-specific recommendations, practice logging and a filterable history |
| Analytics | Weekly competency, practice frequency, assessment performance, risk distribution, skill comparison and a heatmap |
| Competency Passport | Portfolio scores, assessment history, certification tracking and evidence labels |
| Organisation | Fictional competency matrix, employee coverage and refresh counts with departmental filtering |
| Settings | Demo alias, appearance, notification and privacy preferences and reset |
| Authentication UI | Validated login, signup and recovery form previews |

The workspace starts with Python, Linux, SQL, Networking, Penetration testing, Git, JavaScript, Cloud computing, Incident response and Data analysis. Seed dates are generated relative to the local calendar when first loaded or reset.

## Phase 3 scope

Accounts, portfolios, practice records, and self-reported evidence persist in PostgreSQL. The system catalogue starts with 54 skills across nine categories. Users choose which entries to track or create private custom skills. Dashboard and analytics totals derive from the signed-in account's actual practice records.

## Phase 4 scope

Members can complete timed assessments for tracked catalogue skills, review scored attempts and schedule reassessment. The dashboard, analytics, skill details and passport show account-specific results and provenance.

Self-reported levels and practice activity are independent from recorded assessment performance. Assessment evidence links to the original result and rubric. Demo quizzes, simulated analytics and sample certifications use separate browser-local records. Email, notifications, and data sharing are future capabilities.
