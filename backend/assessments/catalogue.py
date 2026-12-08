def choice(kind, prompt, options, correct, explanation, topic):
    return kind, prompt, options, correct, explanation, topic, {}


def short(prompt, accepted, explanation, topic, *, case_sensitive=False):
    return (
        "short",
        prompt,
        (),
        (),
        explanation,
        topic,
        {
            "accepted": accepted,
            "case_sensitive": case_sensitive,
        },
    )


STARTER = (
    (
        "python-data-review",
        "Python",
        "Python data review",
        "beginner",
        (
            choice(
                "code_reading",
                "What does this code print?\n\nvalues = [2, 4, 6]\nprint(values[1:])",
                ("[2, 4]", "[4, 6]", "4", "[2, 4, 6]"),
                (2,),
                "A slice starting at index 1 contains the second and third elements.",
                "List indexing and slices",
            ),
            short(
                "A Python function reaches its end without a return statement. What value does it return?",
                ["None"],
                "Python returns None implicitly.",
                "Return values",
                case_sensitive=True,
            ),
            choice(
                "debugging",
                "A report should count rows. It instead adds the amounts in those rows. Which change addresses the problem?",
                (
                    "Sort the rows first",
                    "Convert each amount to text",
                    "Use len(rows) for the count",
                ),
                (3,),
                "The collection length counts rows independently of their amounts.",
                "Choosing the right aggregation",
            ),
        ),
    ),
    (
        "python-reliable-processing",
        "Python",
        "Python reliable processing",
        "advanced",
        (
            choice(
                "multiple",
                "Which measures help a batch job safely retry a failed network operation?",
                (
                    "Use a stable identifier for the operation",
                    "Retry transient errors with bounded backoff",
                    "Treat all failures as successful",
                    "Repeat permanent validation errors indefinitely",
                ),
                (1, 2),
                "Stable operation identifiers and bounded retries help manage duplicate work and outages.",
                "Idempotency and bounded retries",
            ),
            choice(
                "scenario",
                "A batch job must report every invalid row while retaining valid results. Which design supports that?",
                (
                    "Exit on the first invalid row",
                    "Validate each row and store errors separately",
                    "Skip validation",
                ),
                (2,),
                "Separating per-row validation from processing lets the job report errors without losing valid rows.",
                "Validation boundaries",
            ),
        ),
    ),
    (
        "linux-service-triage",
        "Linux",
        "Linux service triage",
        "intermediate",
        (
            choice(
                "command",
                "On a system using systemd, what information does journalctl -u example.service show?",
                (
                    "The file permissions on the executable",
                    "Journal entries associated with the unit",
                    "All process environment variables",
                ),
                (2,),
                "The -u option selects records for the named unit.",
                "Reading service logs",
            ),
            choice(
                "troubleshooting",
                "A service stopped after a deployment. Which first check provides the most relevant context?",
                (
                    "Immediately delete the cache directory",
                    "Reboot all hosts",
                    "Compare recent service logs and deployment changes",
                ),
                (3,),
                "Logs and the change timeline help establish a cause before changing system state.",
                "Service triage",
            ),
            choice(
                "boolean",
                "A directory can require execute permission for a user to traverse it.",
                ("True", "False"),
                (1,),
                "Directory execute permission controls traversal.",
                "Directory permissions",
            ),
        ),
    ),
    (
        "sql-report-diagnostics",
        "SQL",
        "SQL report diagnostics",
        "intermediate",
        (
            choice(
                "troubleshooting",
                "A report joins orders to order items and counts order IDs. Why might its order count be too high?",
                (
                    "The join repeats an order for each matching item",
                    "GROUP BY always adds rows",
                    "Primary keys permit duplicate orders",
                ),
                (1,),
                "A one-to-many join multiplies rows on the one side.",
                "Join cardinality",
            ),
            short(
                "In a SQL aggregation, which clause filters groups after aggregation? Enter the keyword.",
                ["HAVING"],
                "HAVING restricts grouped results after aggregation.",
                "Aggregation filters",
            ),
            choice(
                "multiple",
                "Which checks help explain missing rows after an INNER JOIN?",
                (
                    "Look for NULL join values",
                    "Check whether the expected keys exist on both sides",
                    "Remove all indexes",
                    "Change the display order",
                ),
                (1, 2),
                "Null or unmatched keys cannot produce matching rows in this join.",
                "Debugging missing joins",
            ),
        ),
    ),
    (
        "networking-service-checks",
        "Networking",
        "Networking service checks",
        "beginner",
        (
            choice(
                "troubleshooting",
                "A service works by IP address but its hostname fails to resolve. What layer should you check first?",
                ("DNS resolution", "Database schema", "File ownership"),
                (1,),
                "The observed difference isolates name resolution before application configuration.",
                "DNS triage",
            ),
            choice(
                "scenario",
                "A TCP connection succeeds, but browsers show a certificate hostname mismatch. What should you compare?",
                (
                    "The URL hostname and certificate names",
                    "The CSS and HTML bundle versions",
                    "The disk size and number of CPU cores",
                ),
                (1,),
                "The server certificate must cover the hostname used by the client.",
                "Validating TLS identity",
            ),
        ),
    ),
    (
        "git-collaboration-review",
        "Git",
        "Git collaboration review",
        "beginner",
        (
            choice(
                "command",
                "What does git diff --staged show?",
                (
                    "The changes staged for the next commit",
                    "Every commit on the remote",
                    "Only untracked files",
                ),
                (1,),
                "The staged diff compares the index with HEAD.",
                "Git staging and review",
            ),
            choice(
                "scenario",
                "You accidentally change a tracked file but want to review the work before deciding what to keep. Which command is read-only?",
                ("git reset --hard", "git restore .", "git diff"),
                (3,),
                "git diff displays changes without discarding content.",
                "Inspecting a working tree",
            ),
        ),
    ),
    (
        "javascript-state-review",
        "JavaScript",
        "JavaScript state review",
        "intermediate",
        (
            choice(
                "code_reading",
                "What value is logged?\n\nconst items = [1, 2];\nconst saved = items;\nitems.push(3);\nconsole.log(saved.length);",
                ("2", "3", "undefined"),
                (2,),
                "Both variables refer to the same array.",
                "References and mutation",
            ),
            choice(
                "debugging",
                "A loading indicator never disappears when a request throws. Where can cleanup run after success or failure?",
                (
                    "In finally",
                    "Only before calling fetch",
                    "Only in the successful response branch",
                ),
                (1,),
                "A finally block runs after either outcome of the try/catch operation.",
                "Asynchronous cleanup",
            ),
        ),
    ),
    (
        "security-controls-basics",
        "Security Governance",
        "Cybersecurity fundamentals",
        "beginner",
        (
            choice(
                "scenario",
                "A contractor needs read access to a single project folder for one week. What fits least privilege?",
                (
                    "Grant a temporary read-only entitlement for that folder",
                    "Assign a permanent platform administrator role",
                    "Share an existing employee password",
                ),
                (1,),
                "Scope the entitlement and duration to the task.",
                "Least privilege and access review",
            ),
            choice(
                "multiple",
                "Which controls make administrative access easier to review?",
                (
                    "Named accounts",
                    "Central logging for privileged changes",
                    "A shared administrator login",
                    "Disabling timestamps",
                ),
                (1, 2),
                "Named accounts and consistent records support attribution and review.",
                "Accountability controls",
            ),
        ),
    ),
    (
        "incident-response-coordination",
        "Incident Response",
        "Incident response coordination",
        "advanced",
        (
            choice(
                "scenario",
                "During an outage, which handoff entry helps the next responder most?",
                (
                    "Only a severity label",
                    "Confirmed facts, current impact, actions and owners",
                    "Speculation about the person responsible",
                ),
                (2,),
                "A useful handoff records evidence, ownership and current decisions.",
                "Incident handoffs",
            ),
            choice(
                "multiple",
                "Which details are useful when preserving an incident timeline?",
                (
                    "Time with offset",
                    "Source of the observation",
                    "Evidence identifiers",
                    "An unmarked guess presented as a fact",
                ),
                (1, 2, 3),
                "Timestamps, sources and identifiers help reviewers corroborate a sequence.",
                "Evidence provenance",
            ),
        ),
    ),
    (
        "docker-runtime-triage",
        "Docker",
        "Docker runtime triage",
        "intermediate",
        (
            choice(
                "command",
                "What is the purpose of docker logs on an existing container?",
                (
                    "Inspect output sent to the container's logging driver",
                    "Build a new image",
                    "Open an interactive shell",
                ),
                (1,),
                "docker logs reads container log output where the driver supports reading it.",
                "Inspecting container logs",
            ),
            choice(
                "troubleshooting",
                "A container works internally, but the host cannot reach its application port. Which settings should you inspect?",
                (
                    "Port publication and the application's bind address",
                    "The image tag's capitalization only",
                    "The order of unrelated build comments",
                ),
                (1,),
                "The application must listen on a reachable address and the intended port must be published.",
                "Container connectivity",
            ),
        ),
    ),
    (
        "software-engineering-regressions",
        "Software Testing",
        "Software engineering regression design",
        "advanced",
        (
            choice(
                "scenario",
                "A production bug appears only when a dependency times out. Which regression test would give useful coverage?",
                (
                    "Repeat the successful-path test",
                    "Trigger a controlled timeout and assert the expected recovery behavior",
                    "Assert only that the module imports",
                ),
                (2,),
                "A controlled fault tests the relevant failure behavior without depending on a real outage.",
                "Testing failure paths",
            ),
            choice(
                "multiple",
                "Which properties make a regression test useful over time?",
                (
                    "It reproduces the original failure",
                    "It checks externally meaningful behavior",
                    "It depends on a fixed production account",
                    "It requires internet intermittency",
                ),
                (1, 2),
                "Reproduction and observable assertions make regressions easier to detect and diagnose.",
                "Regression test design",
            ),
        ),
    ),
)
