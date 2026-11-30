# Airbnb360 — Weekly Approved Report Setup

Owner: Person 5 — Kezia Mally Puteri

## Purpose
Send a weekly advisory email containing only human-approved Airbnb360 recommendations.

## Workflow
1. Schedule Trigger — Monday, 8:00 AM America/Chicago
2. HTTP Request — fetch approved analyses from `/reports`
3. Code — filter and format approved recommendations
4. SMTP — send the weekly HTML email

## Local setup

1. Install dependencies with `uv sync`.
2. Generate a strong `AIRBNB360_REPORT_TOKEN`.
3. Start the Python server:
   `uv run python -m workflows.approved_report_server`
4. Import `workflows/airbnb360_weekly_n8n.json` into n8n.
5. Configure the HTTP endpoint and authentication using one of the methods below.
6. Configure SMTP credentials and sender/recipient addresses.
7. Set the workflow timezone to `America/Chicago`.
8. Keep the workflow inactive until testing is complete.

For Docker Desktop on Mac, the HTTP endpoint can use:

`http://host.docker.internal:8765/reports`

The reporting server defaults to `127.0.0.1`. Docker access may require setting `AIRBNB360_REPORT_HOST` to an accessible host interface. For example, `0.0.0.0` binds to all interfaces and should be used only in a controlled local testing environment with appropriate network restrictions.

## n8n environment variables

The exported workflow references four environment variables:

| Variable | Purpose |
|---|---|
| `AIRBNB360_REPORT_URL` | URL of the approved report endpoint |
| `AIRBNB360_REPORT_TOKEN` | Bearer token used for HTTP authentication |
| `AIRBNB360_REPORT_FROM` | Sender email address |
| `AIRBNB360_REPORT_TO` | Recipient email address |

These variables must be configured in the environment where n8n runs, such as its Docker container.

Setting variables in the Mac terminal alone does not automatically make them available inside an existing Docker container.

The bearer token configured in n8n must match the token used by the Python reporting server.

Do not commit actual tokens, passwords, or other credentials to GitHub.

## n8n 2.x compatibility

n8n 2.x introduced stricter defaults for access to environment variables in workflow nodes.

The environment-variable-based workflow may require the following self-hosted configuration:

`N8N_BLOCK_ENV_ACCESS_IN_NODE=false`

This setting allows workflow nodes to access environment variables, but it relaxes a security restriction.

For local testing and safer credential management, the alternative configuration below is recommended.

## Alternative: n8n stored credentials

Instead of using the four environment-variable expressions, the imported workflow can be configured directly in the n8n interface.

### HTTP Request node

Configure:

- Method: `GET`
- URL: `http://host.docker.internal:8765/reports`
- Authentication: Generic Credential Type
- Generic Auth Type: Header Auth
- Header name: `Authorization`
- Header value: `Bearer <matching-server-token>`

Store the authorization value in the Header Auth credential, not directly in the workflow JSON.

Remove or disable any duplicate manually configured Authorization header.

### SMTP node

Configure:

- Credential: SMTP credential stored securely in n8n
- From Email: authorized sender address
- To Email: authorized recipient address
- Subject: `{{ $json.subject }}`
- Email Format: HTML
- HTML: `{{ $json.html }}`

The SMTP credential must be configured separately for each n8n installation.

With this alternative, the original `$env` expressions are replaced by node-level configuration and credential references. The n8n environment-access security restriction can remain enabled.

## Approval safeguards

- Only records marked `human_approved` and `advisory_only` are included.
- Draft and unapproved records are excluded.
- Empty approval queues produce no email.
- Recommendations are advisory only.
- No listing, property purchase, or financial account is modified.

## Local verification

- 233 project tests passed locally on the updated main branch.
- The HTTP endpoint returned 401 without valid authentication and 200 with valid authentication.
- Synthetic approved and draft records were tested.
- The email formatter excluded draft recommendations.
- Empty approval queues produced no email output.
- A separate Gmail SMTP test email was successfully delivered.
- Workflow JSON validation passed.

## Limitations

- Full end-to-end email delivery through the original four-node workflow has not yet been verified.
- The recurring Monday schedule has not been tested unattended.
- n8n and the reporting server must remain running and connected for scheduled execution.
- Credentials must be configured separately when importing the workflow.
- The local demo configuration is not a production deployment.
- The workflow provides advisory recommendations only and requires human review.