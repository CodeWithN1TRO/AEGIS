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
