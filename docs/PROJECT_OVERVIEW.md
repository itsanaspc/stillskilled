# Project overview

**StillSkilled – Intelligent Skill Retention and Competency Management Platform**

**You learned it. Can you still do it?**

StillSkilled is an intelligent competency management platform designed to help individuals and organisations track professional skills, evaluate proficiency, identify potential skill deterioration and recommend timely practice to maintain competency.

The current workspace supports skill tracking, practice logs, self-reported proficiency, and dated evidence. Predictive analytics, server-graded assessments, and operational organisation management are planned capabilities.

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

Self-reported levels and practice activity are independent from assessed competency. Demo quizzes, simulated analytics, sample certifications, and the organisation preview use separate browser-local records. Server-graded assessment evidence, email, notifications, and data sharing are future capabilities.
