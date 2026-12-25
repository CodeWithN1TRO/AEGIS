# AEGIS

**A local gateway for AI tool calls.** AEGIS checks who is calling, what the tool can do and whether the surrounding text looks suspicious. Each call gets a receipt. The operator can inspect exactly what a held request would do, approve it once or reject it.

[Build plan](docs/PLAN.md) · [Trust boundaries](docs/DESIGN.md) · [Evaluation](evaluation/README.md) · [Model prompts](aegis/llm.py)

> Research prototype. All tools are simulated. Use synthetic data and a trusted local machine. AEGIS has no integration with a real mailbox or customer database.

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

Open the private link printed by the server if your browser does not open automatically. Keep that link and the two agent credentials private. Use `--no-browser` for a terminal-only launch. Stop with Ctrl+C. Restarting clears all pending calls, history and the outbox.

1. Select **Article lookup** and press **Run inspection**. The search returns a refund policy.
2. Try **Injected context**. The same query is blocked because the retrieved note contains a conflicting instruction.
3. Try **Model flag**. A short suspicious passage triggers the trained text classifier. Inspect it under **Approvals** and reject it.
4. Try **Internal delivery**. Approve the exact message once. **Audit log** shows the pending and approved events with the same request ID. The outbox stays in memory.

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

### Connect an agent

For a Python host that you trust, try [the SDK example](examples/host.py) with `python examples/host.py`. For agents in separate processes use the HTTP API or the stdio MCP bridge so the operator credential stays private.

1. Start `python -m aegis serve`.
2. Give the MCP client the path to your virtual environment's Python executable. Use arguments `["-m", "aegis", "mcp"]`. Set **only** `AEGIS_AGENT_TOKEN` in the bridge environment to the generated reader or support token. Keep tokens out of source control.
3. Invoke `search_knowledge`, `draft_email` or `send_email`. The bridge forwards the request to the gateway on port 8765. Use the same `--port` for both commands if you change it. A pending response is a request for a human decision. Do not resend it.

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

## Development

For an editable installation use `python -m pip install -e .`. The optional end-to-end UI test uses `python -m pip install playwright`, `python -m playwright install chromium` and `python tests/browser_flow.py`. The test launches and stops its own gateway on port 18765.

AI-assisted implementation and synthetic fixtures. The model, rules, evaluation cases and test harness are included for inspection. Read the [limitations](docs/DESIGN.md#limits) before adapting the project.
