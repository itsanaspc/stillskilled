# Learning resource catalogue

Run `python backend/manage.py seed_learning` after the existing skill and expanded assessment seeds. This adds missing entries and preserves existing editorial edits and deactivations.

The Phase 6.4 starter catalogue contains 45 reading resources and 45 original practical activities, three of each for every subject. The subjects are Python, JavaScript, SQL, Linux, Computer Networking, Cybersecurity Fundamentals, Git and GitHub, HTML and CSS, Docker, REST APIs, Data Structures, Software Engineering, Incident Response, Web Application Security and Database Management. The mappings reuse the existing assessment-bank skills such as Security Governance, Software Testing, Threat Modelling and PostgreSQL.

The 45 seeded public provider pages were checked against their topic on 8 December 2026. The recorded URL and provider are in `backend/learning/resource_links.py`. Examples include [Python's control flow guide](https://docs.python.org/3/tutorial/controlflow.html), [MDN's HTTP status reference](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status), and [NIST's incident response publication](https://csrc.nist.gov/pubs/sp/800/61/r3/final). Verification is an editorial source check. Estimated minutes are planning estimates. Availability and access requirements can change. Newly entered or unverified resources stay out of recommendations until editorial review.

The application stores original activity instructions and completion criteria without executing work. Security exercises use hypothetical defensive scenarios. Links open directly with referrer suppression. The application does not fetch learning pages during use.

