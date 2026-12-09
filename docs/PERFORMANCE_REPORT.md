# Phase 8 performance report

## Organisation team listing

Measured the owner-facing Teams endpoint with the same Django test settings before and after the change. Each run used an in-memory SQLite database, one owner, a real DRF request, and a deterministic set of teams. Counts include tenant access checks, pagination and response serialization.

| Teams in response | Before | After |
| ---: | ---: | ---: |
| 1 | 6 SQL statements | 5 SQL statements |
| 20 | 44 SQL statements | 5 SQL statements |

The endpoint now annotates active member counts and prefetches manager links once per page. Organisation and team scope still use the same backend selectors. No new indexes or shared caches were introduced. The measurement demonstrates lower query counts. PostgreSQL response times and production throughput have not been benchmarked.

Run `python tests/organisation_query_count.py` from the repository root. The Phase 7 source is the baseline and the Phase 8 source provides the comparison. The included script uses only a disposable in-memory database.

## Frontend

The Vite production build succeeded. Account email screens use a separate lazy route. The existing chart bundle remains the largest JS chunk. The compact mobile Recalla Focus selector has more width for long labels. Browser viewport coverage uses Chromium. Physical-device behavior remains unverified.
