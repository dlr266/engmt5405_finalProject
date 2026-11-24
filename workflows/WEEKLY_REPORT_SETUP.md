
# Airbnb360 — Weekly Approved Report Setup

Owner: Person 5 — Kezia Mally Puteri

## Purpose
Send a weekly advisory email containing only human-approved Airbnb360 recommendations.

## Workflow
1. Schedule Trigger — Monday, 8:00 AM America/Chicago
2. HTTP Request — fetch approved analyses from /reports
3. Code — filter and format approved recommendations
4. SMTP — send the weekly HTML email

## Local setup
1. Install dependencies with `uv sync`.
2. Set a strong `AIRBNB360_REPORT_TOKEN`.
3. Start the server:
   `uv run python -m workflows.approved_report_server`
4. Import `workflows/airbnb360_weekly_n8n.json` into n8n.
5. Configure the HTTP endpoint and Header Auth credential.
6. Configure SMTP credentials and sender/recipient addresses.
7. Set the workflow timezone to America/Chicago.
8. Keep the workflow inactive until testing is complete.

For Docker Desktop on Mac, the HTTP endpoint can use:
`http://host.docker.internal:8765/reports`

The reporting server defaults to 127.0.0.1. Docker access may require setting AIRBNB360_REPORT_HOST to an accessible host interface. This can expose the service to other network interfaces; restrict network access and use only an appropriately secured environment.

## Approval safeguards
- Only records marked `human_approved` and `advisory_only` are included.
- Draft records are excluded.
- Empty approval queues produce no email.
- Recommendations are advisory only.
- No listing, property purchase, or financial account is modified.

## Local verification
- 203 tests passed and 1 XPASS in the project suite.
- HTTP endpoint returned 401 without credentials and 200 with valid credentials.
- Synthetic approved and draft records were tested.
- The formatter excluded the draft recommendation.
- A separate SMTP test email was delivered successfully.

## Limitations
- The scheduled end-to-end delivery has not yet been verified.
- n8n and the reporting server must remain running for scheduled execution.
- Credentials must be configured separately; do not store passwords or tokens in Git.
- The local demo configuration is not a production deployment.
