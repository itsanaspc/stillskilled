"""Original practice prompts. Nothing in this catalogue is executable by StillSkilled."""

CATALOGUE = {
    "Python": (
        (
            "Control flow",
            "Validate a checkout quantity",
            "On paper or in a local script, branch on a missing, zero, negative, and positive integer quantity. Decide which outcomes are errors.",
            "List four inputs and their expected outcomes, then verify the branch order.",
        ),
        (
            "Exceptions",
            "Handle a bad configuration value",
            "Write a local function that parses a supplied timeout string. Define what happens for blank, nonnumeric, and negative values.",
            "Provide three failing examples and one valid example with distinct outcomes.",
        ),
        (
            "Functions",
            "Remove shared state from a function",
            "Refactor a local function that collects messages in a mutable default argument. Provide a way for callers to supply their own list.",
            "Demonstrate two independent calls and one call supplying a list.",
        ),
    ),
    "JavaScript": (
        (
            "Closures",
            "Build two independent counters",
            "Write two invocations of a local counter factory. Interleave calls and record the values you expect before running them.",
            "Show that incrementing one counter leaves the other unchanged.",
        ),
        (
            "Promises",
            "Order a loading sequence",
            "Use a local promise that sometimes rejects to model a data load. Sketch where loading, success, and error state change.",
            "Explain why cleanup runs on both success and failure.",
        ),
        (
            "Modules",
            "Split a formatter into a module",
            "Extract a formatting helper from a local browser script into a module. Choose its public export and retain a private helper.",
            "Show the import and identify the dependency direction.",
        ),
    ),
    "SQL": (
        (
            "Joins",
            "Keep customers with zero orders",
            "Sketch two sample tables with three customers and two orders. Write a query listing every customer and their order count.",
            "Include a zero count and explain which column is counted.",
        ),
        (
            "SELECT",
            "Select a reproducible top three",
            "Use a fictional invoice table to select its three most recent invoices. Two rows share the same date.",
            "State the tie-breaker and predict the resulting order.",
        ),
        (
            "Aggregates",
            "Filter totals by group",
            "Using a toy attendance table, produce teams with at least three recorded visits after a chosen date.",
            "Explain which condition filters input rows and which filters groups.",
        ),
    ),
    "Linux": (
        (
            "Permissions",
            "Read a file mode",
            "Translate 640 and 750 into owner, group, and other permissions. Compare what execute means on a directory and a file.",
            "Write both symbolic modes and explain one directory example.",
        ),
        (
            "Permission changes",
            "Limit a local file to its owner",
            "In an authorized disposable directory, create a dummy note and use a permission change to grant owner read and write only.",
            "Read the resulting mode and explain why a recursive change was unnecessary.",
        ),
        (
            "File metadata",
            "Compare two scratch files",
            "Inspect file metadata for two harmless local files. Make a copy, then compare size, inode, and modification time.",
            "State which properties match and identify one likely difference.",
        ),
    ),
    "Networking": (
        (
            "DNS",
            "Explain a stale name lookup",
            "A fictional training site changes its address while some users still reach the previous service. Draw the resolution path.",
            "Point out one possible cache and where its TTL comes from.",
        ),
        (
            "Subnetting",
            "Plan two small test networks",
            "Divide a fictional documentation network into two equal subnets. Label the network address and usable hosts for each.",
            "Show the mask, broadcast address, and one valid host address.",
        ),
        (
            "Transport protocols",
            "Choose a transport trade-off",
            "Compare the requirements of a file transfer and a live audio feed. Sketch one consequence of lost data for each.",
            "Explain one reliability and latency trade-off without relying on protocol labels alone.",
        ),
    ),
    "Security Governance": (
        (
            "Control ownership",
            "Write an access-review control",
            "For a fictional organization, assign ownership and review frequency for access to billing reports.",
            "Specify the reviewer, evidence retained, and what happens to an exception.",
        ),
        (
            "Passwords",
            "Review a password policy",
            "Compare a short reused password with a unique passphrase in a hypothetical workplace. Draft guidance for adoption of a password manager.",
            "Provide two policy statements and explain the risk each addresses.",
        ),
        (
            "MFA",
            "Plan account recovery safeguards",
            "Design a staff MFA recovery checklist for a fictional help desk. Consider identity verification and notifying the account owner.",
            "Name a verifier, an audit record, and a safe escalation path.",
        ),
    ),
    "Git": (
        (
            "Branching",
            "Merge a local documentation update",
            "In a disposable local repository, make a README change on a branch and integrate it into the original branch.",
            "Identify both branch tips and explain whether the merge could fast-forward.",
        ),
        (
            "Working tree",
            "Separate staged and unstaged work",
            "In a scratch repository, stage one file, edit it again, and inspect what is staged and what is still in the working tree.",
            "Name the version that a commit would record and verify it.",
        ),
        (
            "Revert",
            "Undo a change with history intact",
            "Make two commits in a scratch repository and undo the second through a new commit.",
            "Show that the history still includes the original and the revert.",
        ),
    ),
    "HTML and CSS": (
        (
            "Flexbox",
            "Build a wrapping navigation row",
            "Create a local mock navigation with three buttons and two different viewport widths.",
            "Verify wrap behavior and preserve logical keyboard focus order.",
        ),
        (
            "Form labels",
            "Label a small account form",
            "Create a mock form with two text inputs, each with a correctly associated visible label.",
            "Activate each label with the pointer and verify it focuses its matching field.",
        ),
        (
            "Grid",
            "Lay out responsive cards",
            "Build a local grid of four cards that forms a single column on small screens and expands on wide screens.",
            "Check the narrow layout for horizontal overflow and compare reading order.",
        ),
    ),
    "Docker": (
        (
            "Containers",
            "Separate an image from runtime state",
            "Sketch an image and two containers created from it. Mark which objects change when one container writes a file.",
            "Explain which container sees that file and what happens when it is removed.",
        ),
        (
            "Volumes",
            "Plan a disposable persistence test",
            "Design a local experiment using a named volume to preserve a harmless counter file across two containers.",
            "Specify which lifecycle operation must preserve the file and how you would check it.",
        ),
        (
            "Dockerfile",
            "Improve dependency layer caching",
            "Review a fictional Dockerfile that copies all source before installing dependencies. Outline an ordering that better survives ordinary source edits.",
            "Explain which files should invalidate the dependency layer.",
        ),
    ),
    "REST API Design": (
        (
            "HTTP methods",
            "Model a task update contract",
            "Design operations for reading, replacing, and partially editing a fictional task.",
            "Choose methods and explain which repeat calls should have the same intended effect.",
        ),
        (
            "Status codes",
            "Represent a booking conflict",
            "Write a response contract for an attempted booking when the requested time is already reserved.",
            "State a status code and include a recovery hint without disclosing the existing booking's owner.",
        ),
        (
            "Conditional requests",
            "Prevent a lost update",
            "Two staff editors open the same fictional document. Sketch how a server-provided revision tag prevents the second save from overwriting the first.",
            "Describe two request sequences and the expected conflict response.",
        ),
    ),
    "Data Structures": (
        (
            "Sequences",
            "Choose a structure for undo history",
            "Model a text editor with insert, delete, and undo. Trace three changes followed by two undo actions.",
            "Explain why the removal order matters and show the final content.",
        ),
        (
            "Queues",
            "Simulate a work queue",
            "A printer receives four tasks while already processing one. Trace enqueue and dequeue operations including an empty queue.",
            "Preserve FIFO order and explain the empty-case behavior.",
        ),
        (
            "Heaps",
            "Keep the three smallest durations",
            "Process seven sample durations one at a time while keeping at most three candidates.",
            "Identify your invariant and demonstrate a discarded candidate.",
        ),
    ),
    "Software Testing": (
        (
            "Unit tests",
            "Test a refund boundary",
            "Define a fictional refund rule with a maximum amount. Choose cases below, at, and above the boundary.",
            "Show exactly one condition each case exercises and its expected outcome.",
        ),
        (
            "Parameterized tests",
            "Test several date inputs",
            "Turn a set of local parser checks into one parameterized test with valid, invalid, and leap-day cases.",
            "Ensure the failed input is identifiable from the test output.",
        ),
        (
            "Fixtures",
            "Keep test data independent",
            "Two local tests need an editable sample order. Design a fixture that creates an independent instance for each test.",
            "Show how the second test remains unaffected by the first test's mutation.",
        ),
    ),
    "Incident Response": (
        (
            "Triage",
            "Prioritize fictional alert reports",
            "Compare a reported missing laptop with a harmless failed print job and a suspected intercepted invoice. Assign an initial triage owner to each.",
            "Explain two pieces of information you would gather before escalating.",
        ),
        (
            "Response coordination",
            "Draft an incident handoff",
            "Create a handoff for fictional responders taking over a compromised account investigation.",
            "Include the last confirmed observation, outstanding decisions, and the next update owner.",
        ),
        (
            "Recovery",
            "Define service recovery checks",
            "For a paper ransomware scenario, outline how a team verifies a clean backup and restores an offline test service.",
            "Describe integrity checks and who approves restoring normal access.",
        ),
    ),
    "Threat Modelling": (
        (
            "Trust boundaries",
            "Draw a file-upload data flow",
            "Diagram how a hypothetical file upload moves between the browser, application, storage, and staff reviewer.",
            "Mark two trust boundaries and propose one defensive control per boundary.",
        ),
        (
            "Authorization",
            "Design access rules for shared notes",
            "Specify read and write permissions for owners and invited readers in a fictional notes app.",
            "Describe how the server links a record to its owner and list two denial tests.",
        ),
        (
            "Security logging",
            "Design a safe audit event",
            "Propose an audit record for updating roles in a hypothetical application. Include useful context without storing secrets or raw request data.",
            "List the fields and name two details deliberately omitted.",
        ),
    ),
    "PostgreSQL": (
        (
            "Transactions",
            "Keep a stock update atomic",
            "Outline a PostgreSQL transaction that records a purchase and adjusts fictional stock. Identify what should happen if either step fails.",
            "Explain which state another session should observe before commit and after rollback.",
        ),
        (
            "Constraints",
            "Protect a registration table",
            "Design a schema for attendees and events that prevents duplicate sign-ups and rejects sign-ups to nonexistent events.",
            "Name both constraints and provide one rejected sample row for each.",
        ),
        (
            "Isolation",
            "Compare two concurrent reads",
            "Draw a timeline where one session counts open tasks and another commits a new one. Predict the second count under read committed and repeatable read.",
            "Explain when each transaction sees its snapshot.",
        ),
    ),
}

SKILL_EDGES = (
    (
        "Threat Modelling",
        "Networking",
        True,
        "Networking fundamentals help when mapping trust boundaries for a security goal.",
    ),
    (
        "Threat Modelling",
        "REST API Design",
        True,
        "HTTP fundamentals support reviewing a web application's authorization boundaries.",
    ),
    (
        "Incident Response",
        "Linux",
        True,
        "Linux file permissions are useful background for host incident triage.",
    ),
    (
        "PostgreSQL",
        "SQL",
        False,
        "Basic SQL queries help when reviewing database transactions and constraints.",
    ),
)

TOPIC_EDGES = (
    ("Python", "Control flow", "Variables"),
    ("Python", "Functions", "Control flow"),
    ("SQL", "Joins", "SELECT"),
    ("Linux", "Permission changes", "Permissions"),
    ("REST API Design", "Conditional requests", "HTTP methods"),
)
