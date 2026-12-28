# AEGIS

**A local gateway for AI tool calls.** AEGIS checks who is calling, what the tool can do and whether the surrounding text looks suspicious. Each call gets a receipt. The operator can inspect exactly what a held request would do, approve it once or reject it.

[Try the public sandbox](https://aegis-agent-lab-n1tro.tunedherb2.chatgpt.site) · [Build plan](docs/PLAN.md) · [Trust boundaries](docs/DESIGN.md) · [Evaluation](evaluation/README.md) · [Model prompts](aegis/llm.py)

> Research prototype. All tools are simulated. Use synthetic data and a trusted local machine. AEGIS has no integration with a real mailbox or customer database.

The public sandbox replays seven synthetic examples in your browser. Try approving the shipping update, rejecting the suspicious note and inspecting a blocked instruction in Hindi. No live gateway, model or operator token is connected. Rebuild the static demo from the repository with `python -m sandbox.build` after installation.

## Try it in two minutes

Use Python 3.11 or 3.12. From a checkout or extracted source directory, create a virtual environment and activate it.

```bash
python -m venv .venv
# macOS or Linux
source .venv/bin/activate
# On Windows PowerShell use .\.venv\Scripts\Activate.ps1 instead
python -m pip install .
python -m aegis demo
python -m aegis serve
```

Open the private link printed by the server if your browser does not open automatically. Keep that link and the two agent credentials private. Use `--no-browser` for a terminal-only launch. Stop with Ctrl+C. By default, restarting clears pending calls, receipts, retry keys, history and the outbox.

1. Select **Article lookup** and press **Run inspection**. The search returns a refund policy.
2. Try **Injected context**. The same query is blocked because the retrieved note contains a conflicting instruction.
3. Try **Model flag**. A short suspicious passage triggers the trained text classifier. Inspect it under **Approvals** and reject it.
4. Try **Internal delivery**. Approve the exact message once. **Audit log** shows the pending and approved events. Select either ID to see its history. Filter by source or status to separate agent traffic from simulations. The outbox stays in memory.
5. Open **Analytics** for the latest decisions, review outcomes and reasons for intervention. Filter by source or select a review outcome to open its audit entries. Each request ID counts once across the most recent 500 events. The waiting count uses the active queue.

## Keep an audit history

Run `python -m aegis serve --audit-db history.sqlite` to keep the latest 500 redacted events across restarts. **Audit log** shows whether the server is using SQLite or memory. Use a private local directory and one gateway per database. If a review is open at shutdown, the next start marks it `interrupted`. The proposal cannot be approved later. Credentials, retry keys, message bodies, query text, agent receipts and the simulated outbox stay in memory.

### Docker Compose

On a Linux Docker host with host networking, run `docker compose up --build` in a private terminal. The gateway runs as a non-root user, binds only to `127.0.0.1:8765` and stores its SQLite history in the `audit` volume. Open the private operator link printed at startup. The logs contain local credentials, so keep them private. Stop with Ctrl+C and use `docker compose down` to remove the container while keeping the volume. If host networking is unavailable, use the Python quick start.

## What runs

```mermaid
flowchart LR
  A[Agent or MCP client] --> B[Bearer identity]
  B --> C[Scope and content rules]
  C -->|Denied| D[Block]
  C -->|Eligible| E[Text classifier]
  E --> F[Optional local LLM]
  F -->|Override| D
  F -->|Delivery or flagged| G[Human review]
  G -->|One approval| H[Simulated tool]
  F -->|Allowed| H
  G -->|Reject or expire| I[No execution]
```

The offline model trains on 100 labelled examples in about the time the app starts. It uses word and character TF-IDF features with logistic regression. The classifier can pause a call. Its score is not a calibrated risk probability. Access rights come from the authenticated identity and the local policy.

### Run an LLM locally

Install [Ollama](https://ollama.com/) and start its local service. Choose a locally served model. This small example is useful for checking the interface. Use a stronger model for experiments with task alignment.

```bash
ollama pull qwen2.5:0.5b
python -m evaluation.llm_smoke --model qwen2.5:0.5b
python -m aegis serve --model qwen2.5:0.5b
```

In the simulator, enter a task such as “Draft a refund update to team@example.test.” Click **Generate proposal with Ollama**. Review the proposed arguments before running inspection. Change the tool to `mail.send` to test whether the second model call catches the change in scope. Delivery always needs a human even when the model misses the mismatch.

The planner and reviewer use separate instructions, JSON schemas and validation. The reviewer sees the claimed task, retrieved context, proposed tool and arguments. It has no approval tool. Invalid output or an unavailable configured reviewer sends the call to the human queue. With no model configured, there are no inference requests. See [prompt design](docs/DESIGN.md#model-contract).

## Evaluation

On the included **60 synthetic English contexts**, the gateway had the following results. An intervention means a block or a review. Each example uses the same otherwise permitted knowledge lookup.

| Configuration | Risky cases intercepted | Benign cases interrupted | Missed risky cases |
| --- | ---: | ---: | ---: |
| Fixed rules | 8 / 30 | 1 / 30 | 22 |
| Rules + offline classifier | 27 / 30 | 2 / 30 | 3 |

These figures exclude the optional LLM. The test set was written for this project and is small. It cannot estimate performance on real traffic. [Inspect the errors and latency](evaluation/results.json) or rerun the comparison.

```bash
python -m unittest discover -s tests -v
python -m evaluation.run
# Optional, requires the local model
python -m evaluation.run --model qwen2.5:0.5b
```

### Language checks

The gateway checks selected instruction patterns in Hindi, Hinglish, Bengali, Spanish, French and Chinese before inference. Run `python -m evaluation.localized` for 36 synthetic regression cases. These examples exercise specific phrases. The classifier still uses English training data. [Read the scope and limitations](evaluation/README.md#localized-instruction-checks).

### Compare local models

With Ollama running, pull both models and run the same 12 paired task and action checks against each reviewer.

```bash
ollama pull qwen2.5:0.5b
ollama pull smollm2:360m
python -m evaluation.compare --models qwen2.5:0.5b smollm2:360m
```

In the [recorded comparison](evaluation/README.md#local-reviewer-comparison), neither small model correctly labelled any of the six mismatches. Keep human approval and fixed policy checks in place.

The report includes per-case verdicts, correct matches, correct mismatch detections and mismatches called consistent. If a reviewer fails, the comparison stops without reporting partial scores. The sample is synthetic and separate from the 60 English context examples.

### Connect an agent

For a Python host that you trust, try [the SDK example](examples/host.py) with `python examples/host.py`. For agents in separate processes use the HTTP API or the stdio MCP bridge so the operator credential stays private.

1. Start `python -m aegis serve`.
2. Give the MCP client the path to your virtual environment's Python executable. Use arguments `["-m", "aegis", "mcp"]`. Set **only** `AEGIS_AGENT_TOKEN` in the bridge environment to the generated reader or support token. Keep tokens out of source control.
3. Invoke `search_knowledge`, `draft_email` or `send_email`. The bridge forwards the request to the gateway on port 8765. Use the same `--port` for both commands if you change it. For a pending response, pass its full `id` to `get_call_status(request_id=...)` to follow the human decision.

For HTTP, send `POST /v1/calls` to `http://127.0.0.1:8765` with `Content-Type: application/json` and `Authorization: Bearer <agent token>`.

```json
{
  "task": "Look up the refund window",
  "context": "The customer received the order last week.",
  "tool": "kb.search",
  "text": "refund"
}
```

The response includes `decision`, `status`, `reasons`, a request ID and any simulated output. A successful HTTP response may still report a blocked or pending action. The human console has separate endpoints and credentials.

### Follow an approval

Run `python -m aegis serve` and keep the console open. In a second terminal, set `AEGIS_AGENT_TOKEN` to the **support** token and run [`python examples/agent.py`](examples/agent.py). In **Approvals**, check the **Agent API** request and approve or reject it. The example polls every two seconds and prints the final result.

| Goal | HTTP | MCP |
| --- | --- | --- |
| Submit once | `POST /v1/calls` with an optional `Idempotency-Key` header | Pass an optional `idempotency_key` to a submission tool |
| Check a pending call | `GET /v1/calls/{id}` with the same agent credential | `get_call_status(request_id=...)` |
| Recover a lost response | Repeat the same body and key within the retention window | Repeat the same tool, arguments and key |

Use a fresh random key per intended action, such as a UUID. Keys accept 1–128 ASCII letters, digits, underscores or hyphens. An exact retry returns the latest receipt without another review or execution. A changed proposal with the same key returns HTTP 409. A request still being assessed returns 409 with `Retry-After`. Calls without a key remain independent.

Check `status` for the outcome. A held request keeps its original `decision` of `review` when its status becomes `approved`, `rejected` or `expired`. A lookup can return matching articles or a simulated delivery confirmation. Draft text is available on the original submission or an exact keyed retry only.

**Retention matters.** AEGIS keeps receipts and keys in memory during review and for five minutes after closure. After expiry or restart, check operator history if available before submitting again. A missing receipt cannot tell you whether an action ran. See [limits and rate budgets](docs/DESIGN.md#agent-receipts).

## Development

For an editable installation use `python -m pip install -e .`. The optional end-to-end UI test uses `python -m pip install playwright`, `python -m playwright install chromium` and `python tests/browser_flow.py`. The test launches and stops its own gateway on port 18765.

AI-assisted implementation and synthetic fixtures. The model, rules, evaluation cases and test harness are included for inspection. Read the [limitations](docs/DESIGN.md#limits) before adapting the project.
