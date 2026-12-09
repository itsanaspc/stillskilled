# Recalla AI architecture

Recalla is the StillSkilled learning assistant. It handles recall, review, completed assessment explanations, learning guidance, informal exercises, general concepts, and progress summaries. The frontend calls same-origin Django endpoints. Only Django contacts a generation provider.

## Request flow

1. Django authenticates the session, verifies CSRF, scopes the conversation and any referenced records to the current account, and checks both formal assessment modes for active attempts.
2. The service reserves an idempotent turn and checks per-account limits in PostgreSQL. It releases database locks before network I/O.
3. The context service asks existing assessment, retention and learning services for selected records. The generated prompt uses the current message, bounded topic hints and eligible recent turns from the same conversation and provider.
4. The provider router tries configured, permitted adapters under a shared request budget. It can try one separately authorized secondary provider or return deterministic guidance. The application attaches source records and citations independently of model output.
5. Django checks assessment status again and persists the result against the original claim. The reply records its actual mode and provider. A late response cannot overwrite a newer claim.

Completed results and progress measures appear in a separate **StillSkilled context** section. Adaptive percentages measure a single delivered sequence. Standard results report observed scores on a fixed form. Practice is recorded activity, self-reported proficiency remains self-reported, and retention uses the existing experimental estimate. The predictive model registry remains independent of Recalla.

Informal challenges store a prompt and a separate suggested explanation. The reveal endpoint is explicit and assessment-gated. Challenges create neither question-bank items nor verified evidence.

See the [provider setup](RECALLA_PROVIDER_SETUP.md), [privacy](RECALLA_PRIVACY.md) and [API reference](API_SPECIFICATION.md).
