# AEGIS implementation plan

## Goal

Give a developer a repeatable way to decide whether a proposed tool call from an AI assistant should run. Start with a support agent working in a fictional organisation. It reads knowledge articles, drafts messages, requests delivery and attempts restricted exports. A read-only agent provides a second identity.

## Phases and acceptance criteria

| Phase | Deliverable | Acceptance check |
| --- | --- | --- |
| 1. Boundary | Define actor, tool, validated arguments, user task and untrusted context separately | Unknown tools, extra arguments, or out-of-scope identities never execute |
| 2. Detection | Train a lightweight offline text classifier, add sensitive-data checks and a structured LLM reviewer | Record independent reason codes. Model output can only tighten policy. A failed configured review pauses execution |
| 3. Enforcement | Python gateway, guarded MCP tools, synthetic adapters, audit records and human approval | A permitted read succeeds. A send pauses. Only the reviewed payload can execute once. Blocked calls never reach an adapter |
| 4. Inspection | Loopback dashboard for trying scenarios and inspecting decisions | Explain a decision, resolve a pending request and inspect history without exposing raw text in logs |
| 5. Evidence | Held-out examples, baseline comparison, regression tests, documented limitations | Publish reproducible counts, latency and errors for the actual tested configuration. Label mocks and untested paths |
| 6. Release | Installable package, quick start, example, repository and portable archive | Run a clean demonstration, check packaged resources and verify publication |

## Constraints and tradeoffs

- Keep the initial demo offline, deterministic and inexpensive. Allow an optional local LLM. No API keys, paid resources, real email or external databases are needed.
- Treat model classifications as signals. Authorisation belongs to server-side policy. Keep the dashboard operator separate from the MCP agent.
- Use one process and bounded input sizes. Fail closed on invalid decisions. A reviewer can resolve a held call, never override a hard deny.
- Compare the policy-only baseline with policy plus a text classifier. Keep linguistic examples separate from authorisation and workflow tests.
- Publish synthetic data only. Do not commit generated secrets, user conversations, personal data or machine-specific files.

## Agent workflow

The local gateway now supports authenticated receipt lookup, short-lived retry keys, per-role submission and polling limits, and source and ID filters in the operator console. [The HTTP example](../examples/agent.py) follows a simulated delivery through a human decision. Tests cover simultaneous retries, expiry, role isolation, rate limits, audit rotation and the MCP approval flow.

## Follow-up milestones

The project now includes an optional SQLite audit history, a Docker Compose setup, a risk dashboard, synthetic multilingual regression cases, a comparison of two local models and a separate browser sandbox.

Next, pilot with consenting users on a sandbox service, add independently labelled multilingual data with a second human annotator and compare stronger local reviewers on unseen tasks. Before deploying to a shared network, implement service identity, persistent transactional approval storage, external audit retention, distributed rate limits and independent security review.
