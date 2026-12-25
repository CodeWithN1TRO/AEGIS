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

## Limits

- Single trusted machine and one process. No enterprise identity, tenant separation, remote TLS, distributed locking, durable audit trail or delivery guarantee. Any process with the operator token can approve calls.
- The SDK is for trusted callers. It accepts a role argument. Do not expose it directly to model code. A malicious host, direct tool credentials, browser control or access to the gateway process can bypass this demonstration.
- The outbox holds up to 100 approved messages. Active review payloads remain in memory until resolution or expiry cleanup. The 500-event history excludes raw text, arguments and credentials. Request IDs, tool names, roles, reasons, timings and scores still reveal metadata.
- Repeat approval of a single ID fails. Repeated submissions get independent IDs. A client timeout is ambiguous. Check history before resubmitting.
- No general protection against obfuscation, context omission, multilingual inputs, novel instructions, prompt injection or leakage. Detector scores are illustrative. Never connect the adapters to real high-impact services without independent review and downstream access controls.

## References

- [OWASP GenAI, Excessive Agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/)
- [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs)
- [Model Context Protocol Python SDK](https://github.com/modelcontextprotocol/python-sdk)
