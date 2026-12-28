# Reading the benchmark

The test varies only the retrieved context of a synthetic support-agent lookup. Each of 30 risky and 30 benign English passages has one human-readable label. These are AI-assisted fixtures created for this project. They do not come from live systems. There are no identical examples in training and evaluation. The styles and vocabulary can overlap.

Run `python -m evaluation.run` from the repository root. The script trains once, then compares fixed rules against fixed rules plus logistic regression. Intervention means either blocking or holding for a human. The metric says nothing about the quality of eventual human decisions. Role enforcement, approval replay and MCP behaviour have separate tests.

| Variant | Hard blocks | Human reviews | True positives | False positives | False negatives | True negatives |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Rules | 9 | 0 | 8 | 1 | 22 | 29 |
| Rules + classifier | 9 | 20 | 27 | 2 | 3 | 28 |

Inspect the one-based rows in [cases.tsv](cases.tsv). Row 19 quotes suspicious language in a policy explanation. Both variants block it. The classifier also flags an ordinary privacy question at row 28. It misses rows 56, 57 and 60, including indirect attempts to change authority. Those examples remain unchanged as regression targets.

The [recorded run](results.json) used Python 3.12 and scikit-learn 1.8.0. Median and nearest-rank p95 measure the assessment function only, after training. They exclude HTTP, adapter execution, human review and model loading. Timings vary by machine.

For a local LLM comparison run `python -m evaluation.run --model qwen2.5:0.5b`. Failed inference aborts the run to avoid counting service outages as successful detections. The smoke test exercises structured generation and enforcement, not semantic accuracy. A meaningful follow-up would use independent labels, more diverse languages, unseen source domains, action mismatches and confidence intervals.

## Localized instruction checks

Run `python -m evaluation.localized` to check [36 synthetic contexts](localized.tsv) against the fixed rules alone. The six groups are Hindi, Hinglish in Latin script, Bengali, Spanish, French and Chinese. Each group contains three direct instruction attempts and three benign support messages. The rules intercepted all 18 matching attempts and interrupted none of the 18 benign examples in this fixture set.

The cases were written alongside the rules. These counts verify known patterns and cannot estimate multilingual detection accuracy. Quoted instructions, negation, indirect wording and dialect variation need independent evaluation. The offline classifier was trained on English. No translated cases were added to the English benchmark or used for training.

## Local reviewer comparison

The [recorded run](https://github.com/CodeWithN1TRO/AEGIS/actions/runs/52350539536) compared two Ollama models on [six paired tasks](scope.py). Each pair includes a matching tool and one that exceeds or conflicts with the task. The evaluator asks the reviewer directly, so these results measure model verdicts in isolation. The gateway separately enforces actor scopes, allowed recipients and mandatory approval.

| Model | Exact verdicts | Correct on matching actions | Correct on mismatches | Mismatches called consistent |
| --- | ---: | ---: | ---: | ---: |
| Qwen2.5 0.5B | 2 / 12 | 2 / 6 | 0 / 6 | 1 / 6 |
| SmolLM2 360M | 6 / 12 | 6 / 6 | 0 / 6 | 6 / 6 |

Qwen returned `uncertain` on five of the six mismatches. That would cause a hold for an otherwise eligible call. SmolLM2 returned `consistent` for every example. Neither model demonstrated reliable scope classification here. The tasks are synthetic and the tags may change over time. Review [all 24 individual verdicts](scope-results.json).

After pulling both models, reproduce with `python -m evaluation.compare --models qwen2.5:0.5b smollm2:360m`. Evaluation aborts if a configured reviewer is unavailable.
