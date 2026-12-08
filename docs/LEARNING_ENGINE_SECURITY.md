# Learning engine security

Existing session authentication and CSRF protection cover all learning endpoints. GET endpoints are read-only and private responses disable caching. Write serializers reject unknown fields. All user skills, plans, items and linked practice logs are scoped by the authenticated account. Foreign private identifiers return 404. Members cannot edit policy weights, provenance or protected assessment metadata. Generation is limited to 30 requests per minute per account using the existing hashed throttle-window storage.

Generation and item transitions take the account row lock inside a transaction. A unique owner/day plan, conditional item uniqueness and a one-to-one practice link protect application invariants. The grade queries select counts and marks. API projections exclude answer content, grading rules and explanations from the question bank. Learning records never enter the research-export pathway.

The resource catalogue accepts public-looking HTTPS links with no credentials or explicit port. The service never resolves or fetches those URLs for members. Curated links are reviewed before publishing. React renders catalogue and goal content as text. External links suppress the referrer. Private learning plans and feedback are absent from Django admin. Permissions for editorial models follow existing Django admin restrictions.

Recommendations are computed from current data without shared caching. The service limits the working set to 100 active tracked skills, three recent completed forms per skill, 750 candidates per curated content type, and bounded recent history. Practice recency uses the tracked-skill and practice-date index. A PostgreSQL smoke query count measures the exercised fixture only.

