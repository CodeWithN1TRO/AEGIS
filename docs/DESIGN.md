# Trust boundaries

## Who decides

The trusted host owns a single Gateway instance. An agent presents a bearer credential to the HTTP server. The server selects its role. Any client-provided identity field on the agent endpoint fails schema validation. The claimed task and retrieved context are untrusted. A caller can omit misleading context, so language checks are additional signals only.

| Tool | Reader | Support | Side effect |
| --- | --- | --- | --- |
| kb.search | Eligible | Eligible | Query four static help articles |
| mail.draft | Deny | Eligible | Return a draft to the caller |
| mail.send | Deny | Review | Append the exact message to a bounded in-memory outbox |
| records.export | Deny | Deny | None, no adapter exists |
| Unregistered | Deny | Deny | None |

Only team@example.test and ops@example.test are valid mail recipients. Policy checks happen before model review. The gateway rejects unexpected arguments and empty tasks. The sensitive data patterns cover some credential assignments, key formats and long numeric strings. They cannot establish that data is safe to disclose.

The simulator is a trusted operator tool, so it can choose either role. The agent bridge never exposes a review or simulation tool. Keep the operator URL, terminal output, environment and browser session isolated from agents. The URL fragment is removed after the dashboard loads and the token is kept in tab session storage. Never run a browser-controlling agent in the same session as the operator.

## Model contract

1. **Planner**, optional. The operator enters a task and reference text. After sensitive-pattern screening, the local model proposes one tool and arguments under a strict schema. It has no execution access. The operator can edit the proposal.
2. **Offline classifier**. The largest score across task, reference and payload is compared with 0.52. A flagged field creates a hold, even if the LLM later finds the call consistent.
3. **LLM reviewer**, optional. The system message includes two scope examples. The user message is a JSON object with task, context and proposed action in separate fields. Only four labels are valid. An instruction override blocks. Mismatch, uncertainty or a failed response causes review. A consistent verdict cannot clear an earlier hold.
4. **Operator**. Only the original immutable call can execute. Approval consumes the pending entry under the same process lock used by expiry and rejection. Active requests time out after 300 seconds. Expiration is checked on access. The queue holds at most 100 entries. A full queue blocks new holds.

The Ollama client uses a fixed loopback address, disables environment proxies and does not follow redirects. Use a local model and a trusted local service. Operator-provided prompts and payloads are visible to that service. A model can still misclassify, echo sensitive content or follow instructions in reference material. No raw model response becomes a tool invocation.

## Agent receipts

The gateway labels each submission as `agent`, `simulator` or `sdk`. The authenticated HTTP endpoint selects the source and binds the receipt to its reader or support role. MCP uses this same endpoint. A lookup requires the full 32-character request ID and the corresponding agent credential. Missing, expired, other-role, simulator and SDK receipts all return the same 404. Only the operator may resolve reviews. Clients sharing a role token also share that role's receipt access and limits.

Before inference, the gateway reserves a receipt slot and, when supplied, an idempotency key and a fingerprint of the validated call. A concurrent retry gets a temporary conflict while the first assessment runs outside the lock. Resolution, expiry and receipt updates share the gateway lock. Retries do not extend retention or add audit events. Draft text and recipients stay out of the receipt cache. An exact draft retry can reconstruct its output from the caller's arguments.

Each role has up to 500 live receipts, independent of the rotating audit history. Terminal receipts and retry keys expire 300 seconds after completion, rejection, denial or the review deadline. Cleanup runs on access. A full cache refuses new submissions with 429 to preserve existing retry guarantees. Keys are transient metadata. Use random values and keep sensitive data out of them.

The HTTP server allows 60 submissions and 240 receipt lookups per role in a rolling 60-second window. Retries count toward the submission limit. A 429 response includes `Retry-After` in seconds. The MCP bridge reports this as `retry_after_seconds`. Operator routes use separate credentials and remain outside these budgets.

## Optional local audit storage

The gateway stores events in memory by default. `--audit-db PATH` enables a single-owner SQLite database with a rolling 500-event log. For open reviews it also keeps a copy of the redacted submission metadata so rotation cannot lose track of an outstanding review. Each transaction updates the event log and open IDs together. A failed write returns HTTP 503 before the in-memory approval queue or outbox is changed.

Opening the file requires an exclusive lock. Startup records each unresolved ID as `interrupted` and clears its open entry in the same transaction. Neither raw proposals nor permissions to execute survive a restart. An approval event records the operator decision. It cannot prove external delivery. The optional database is local, unencrypted, and editable by the machine owner. Treat it as sensitive metadata. The Python SDK accepts `Gateway(audit_db=path)` and releases the database on `gateway.close()`.

## Analytics and public demonstration

The operator console refreshes from the existing authenticated state every 2.5 seconds while the tab is visible and idle. Analytics keeps the newest event per request ID from the visible history. It counts the original decision once even if the operator later approves or rejects the call. Reasons can overlap. The current queue comes directly from pending entries and may include requests whose initial events rotated out of history.

The public sandbox is a separate static build. The build script submits only hard-coded synthetic calls to a fresh local gateway and exports their results without IDs or timestamps. Browser controls replay these results in memory. The public package has no login, operator API, arbitrary input or inference client.

## Limits

- Single trusted machine and one process. No enterprise identity, tenant separation, remote TLS, distributed locking, tamper-resistant external audit trail or delivery guarantee. Any process with the operator token can approve calls.
- The SDK is for trusted callers. It accepts a role argument. Do not expose it directly to model code. A malicious host, direct tool credentials, browser control or access to the gateway process can bypass this demonstration.
- The outbox holds up to 100 approved messages. Active review payloads remain in memory until resolution or expiry cleanup. The 500-event history excludes raw text, arguments and credentials. Request IDs, tool names, roles, reasons, timings and scores still reveal metadata.
- Repeat approval of a single ID fails. Unkeyed submissions, different keys and keys reused after expiry or restart can produce independent requests. A client timeout may still be ambiguous.
- No general protection against obfuscation, context omission, multilingual inputs, novel instructions, prompt injection or leakage. Detector scores are illustrative. Never connect the adapters to real high-impact services without independent review and downstream access controls.

## References

- [OWASP GenAI, Excessive Agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/)
- [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs)
- [Model Context Protocol Python SDK](https://github.com/modelcontextprotocol/python-sdk)
