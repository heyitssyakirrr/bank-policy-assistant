# Evaluation: 20261026-2249-only
2026-10-26 22:49 · commit `064b2fd` · prompts `2026-10-26.1` · 7 items evaluated (49 in the golden set)

| Role | Model |
|---|---|
| planner | deepseek:deepseek-flash |
| reviewer | deepseek:deepseek-flash |
| generator | deepseek:deepseek-flash |
| judge | google_genai:gemini-3.1-flash-lite |
| judge cross-check | google_genai:gemini-3.8-flash |

**How the golden set was built:** questions written by Claude Code from the paragraphs in `chunks.jsonl` (gold labels = those paragraphs); hard cases (comparison, cross-reference, follow-up, out-of-scope, ambiguous) written by hand from the paragraph text. Claude writes the questions; the models in the table above answer and judge. Claude Code re-read the gold paragraphs of 32 items against their questions. Syakir spot-checked 0 item(s) against the PDFs (not done yet: the plan asks for at least 10).

## How to read this
- **Hit@5**: did any gold paragraph appear in the first 5 passages? **Recall@5**: what share of the gold
  paragraphs did. **MRR@5**: 1 / the position of the first gold paragraph (1.00 = first place).
- **Outcome**: answered when the documents cover the question, refused when they don't, asked a clarifying
  question when it is ambiguous. A crash or model outage is an **error**, counted apart, never as a refusal.
- **Evidence recall**: gold paragraphs the mode *retrieved*. **Citation recall**: gold paragraphs the answer
  *cited*. Retrieved-but-not-cited points at the generator; never-retrieved points at the search.
- **Faithfulness**: the judge's share of statements supported by their cited passages (partly = 0.5).
  A "must" citing a passage that only says "may" counts as unsupported.

## Retrieval ablation (first 5 passages, single-turn answerable questions)
| Stage | n | Hit@5 | Recall@5 | MRR@5 |
|---|---|---|---|---|
| dense only | 5 | 80% | 80% | 0.70 |
| BM25 only | 5 | 80% | 70% | 0.80 |
| hybrid (RRF) | 5 | 80% | 70% | 0.70 |
| + exact lookup | 5 | 80% | 70% | 0.70 |
| + rerank | 5 | 80% | 80% | 0.70 |
| + selection | 5 | 80% | 80% | 0.70 |

**Where adding a stage made an item worse** (from hybrid onwards, each stage builds on the last):
- none

Agentic mode, all evidence it gathered (planner searches, lookups, follow-ups): recall 83% over 6 answerable questions (includes follow-ups, so a different set from the table above; not limited to 5 passages).

## Answers by mode
| Metric | traditional | agentic |
|---|---|---|
| Outcome accuracy | 100% | 100% |
| Answered, when answerable | 100% | 100% |
| Refused, when out of scope | 100% | 100% |
| Asked to clarify, when ambiguous | - | - |
| Citation recall | 67% | 83% |
| Evidence recall | 67% | 83% |
| Answers passing every verifier check | 100% | 100% |
| Faithfulness (judge) | 100% | 99% |
| Relevancy 1-5 (judge) | 4.67 | 5.00 |
| Judge agreement with gemini-3.8-flash | - | - |
| Answers cross-checked | 0 | 0 |
| Answers judged by a model that also answered them (fallback) | 0 | 0 |
| Answers that used a fallback model (the primary failed) | 0 | 0 |
| LLM calls per question | 1.14 | 3.14 |
| Tokens per question | 3320 | 7506 |
| Latency p50 (s) | 4.41 | 4.30 |
| Latency p95 (s) | 14.83 | 13.49 |
| Errors (outages, crashes; excluded above) | 0 | 0 |

Latency counts only questions answered with live API calls (traditional: 7, agentic: 6); cached replays are excluded.

## By category (outcome accuracy · citation recall)
| Category | traditional | agentic |
|---|---|---|
| paraphrased | 100% · 67% | 100% · 100% |
| scenario | 100% · 100% | 100% · 100% |
| follow_up | 100% · 0% | 100% · 0% |
| out_of_scope | 100% · - | 100% · - |

## Failures to analyse, by category

**paraphrased**
- **fact-10** (traditional): never retrieved: ['ftfc:16.2']
- **fact-10** (agentic): faithfulness 0.92 (verdicts ['yes', 'yes', 'yes', 'no', 'yes', 'yes', 'yes', 'yes', 'yes', 'yes', 'yes', 'yes', 'yes'])

**follow_up**
- **followup-1** (traditional): never retrieved: ['amlcft:14B.17.1']
- **followup-1** (agentic): never retrieved: ['amlcft:14B.17.1']

## Cost of this run
| Calls | Count |
|---|---|
| deepseek:deepseek-flash | 23 |
| google_genai:gemini-3.1-flash-lite | 17 |
| google_genai:gemini-3.5-flash-lite | 3 |
| query embeddings | 2 |
| Cohere reranks | 2 |
| cache hits (free) | 75 |
