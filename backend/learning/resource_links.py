from datetime import date

REVIEWED_ON = date(2026, 12, 8)

LINKS = {
    "Python": (
        ("Python", "https://docs.python.org/3/tutorial/controlflow.html"),
        ("Python", "https://docs.python.org/3/tutorial/errors.html"),
        ("Python", "https://docs.python.org/3/library/functions.html"),
    ),
    "JavaScript": (
        ("MDN", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Closures"),
        (
            "MDN",
            "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise",
        ),
        ("MDN", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Modules"),
    ),
    "SQL": (
        ("PostgreSQL", "https://www.postgresql.org/docs/current/tutorial-join.html"),
        ("PostgreSQL", "https://www.postgresql.org/docs/current/tutorial-select.html"),
        ("PostgreSQL", "https://www.postgresql.org/docs/current/tutorial-agg.html"),
    ),
    "Linux": (
        ("Linux man-pages", "https://www.man7.org/linux/man-pages/man7/inode.7.html"),
        ("Linux man-pages", "https://man7.org/linux/man-pages/man1/chmod.1.html"),
        ("Linux man-pages", "https://man7.org/linux/man-pages/man1/stat.1.html"),
    ),
    "Networking": (
        ("Cloudflare", "https://www.cloudflare.com/learning/dns/what-is-dns/"),
        ("Cloudflare", "https://www.cloudflare.com/learning/network-layer/what-is-a-subnet/"),
        ("Cloudflare", "https://www.cloudflare.com/learning/ddos/glossary/tcp-ip/"),
    ),
    "Security Governance": (
        ("NIST", "https://www.nist.gov/cyberframework"),
        ("NIST", "https://pages.nist.gov/800-63-4/sp800-63b.html"),
        (
            "OWASP",
            "https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html",
        ),
    ),
    "Git": (
        ("Git", "https://git-scm.com/book/en/v2/Git-Branching-Basic-Branching-and-Merging"),
        ("Git", "https://git-scm.com/docs/git-status"),
        ("Git", "https://git-scm.com/docs/git-revert"),
    ),
    "HTML and CSS": (
        (
            "MDN",
            "https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/CSS_layout/Flexbox",
        ),
        ("MDN", "https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/label"),
        ("MDN", "https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_grid_layout"),
    ),
    "Docker": (
        ("Docker", "https://docs.docker.com/learn/content/what-is-a-container/"),
        ("Docker", "https://docs.docker.com/engine/storage/volumes/"),
        ("Docker", "https://docs.docker.com/reference/dockerfile/"),
    ),
    "REST API Design": (
        ("MDN", "https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Methods"),
        ("MDN", "https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status"),
        ("MDN", "https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Conditional_requests"),
    ),
    "Data Structures": (
        ("Python", "https://docs.python.org/3/tutorial/datastructures.html"),
        ("Python", "https://docs.python.org/3/library/collections.html"),
        ("Python", "https://docs.python.org/3/library/heapq.html"),
    ),
    "Software Testing": (
        ("Python", "https://docs.python.org/3/library/unittest.html"),
        ("pytest", "https://docs.pytest.org/en/stable/how-to/parametrize.html"),
        ("pytest", "https://docs.pytest.org/en/stable/how-to/fixtures.html"),
    ),
    "Incident Response": (
        ("NIST", "https://csrc.nist.gov/pubs/sp/800/61/r3/final"),
        ("NCSC", "https://www.ncsc.gov.uk/collection/incident-management"),
        (
            "NIST",
            "https://www.nist.gov/publications/data-integrity-recovering-ransomware-and-other-destructive-events",
        ),
    ),
    "Threat Modelling": (
        ("OWASP", "https://community.owasp.org/Threat_Modeling"),
        ("OWASP", "https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html"),
        ("OWASP", "https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html"),
    ),
    "PostgreSQL": (
        ("PostgreSQL", "https://www.postgresql.org/docs/current/tutorial-transactions.html"),
        ("PostgreSQL", "https://www.postgresql.org/docs/current/ddl-constraints.html"),
        ("PostgreSQL", "https://www.postgresql.org/docs/current/transaction-iso.html"),
    ),
}
