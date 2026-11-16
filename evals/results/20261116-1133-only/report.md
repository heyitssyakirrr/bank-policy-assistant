# Evaluation: 20261116-1133-only
2026-11-16 11:33 · commit `5cf0d19-dirty` · prompts `2026-11-16.7` · 2 items evaluated (50 in the golden set)

| Role | Model |
|---|---|
| planner | deepseek:deepseek-flash |
| reviewer | deepseek:deepseek-flash |
| generator | deepseek:deepseek-flash |
| judge | google_genai:gemini-3.1-flash-lite |
| judge cross-check | google_genai:gemini-3.8-flash |

**How the golden set was built:** customer situations written by Claude Code in a customer's own words, after reading the six documents; the gold labels are the paragraphs a correct answer must cite, each re-read against the question. Claude writes the questions; the models in the table above answer and judge. Claude Code re-read the gold paragraphs of 42 items against their questions. Syakir spot-checked 0 item(s) against the PDFs (not done yet: the plan asks for at least 10).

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

**Where adding a stage made an item worse** (from hybrid onwards, each stage builds on the last):
- none

Agentic mode, all evidence it gathered (planner searches, lookups, follow-ups): recall 100% over 2 answerable questions (includes follow-ups, so a different set from the table above; not limited to 5 passages).

## Answers by mode
| Metric | traditional | agentic |
|---|---|---|
| Outcome accuracy | 100% | 100% |
| Answered, when answerable | 100% | 100% |
| Refused, when out of scope | - | - |
| Asked to clarify, when ambiguous | - | - |
| Citation recall | 83% | 100% |
| Evidence recall | 83% | 100% |
| Answers passing every verifier check | 100% | 100% |
| Faithfulness (judge) | 92% | 100% |
| Relevancy 1-5 (judge) | 5.00 | 5.00 |
| Judge agreement with gemini-3.8-flash | - | - |
| Answers cross-checked | 0 | 0 |
| Answers judged by a model that also answered them (fallback) | 0 | 0 |
| Answers that used a fallback model (the primary failed) | 0 | 0 |
| LLM calls per question | 1.00 | 4.00 |
| Tokens per question | 4405 | 16885 |
| Latency p50 (s) | 3.08 | - |
| Latency p95 (s) | 6.94 | - |
| Errors (outages, crashes; excluded above) | 0 | 0 |

Latency counts only questions answered with live API calls (traditional: 2, agentic: 0); cached replays are excluded.

## By category (outcome accuracy · citation recall)
| Category | traditional | agentic |
|---|---|---|
| scenario | 100% · 83% | 100% · 100% |

## Failures to analyse, by category

**scenario**
- **scam-1** (traditional): never retrieved: ['ebanking:9.7']; faithfulness 0.83 (verdicts ['yes', 'yes', 'yes', 'no', 'yes', 'yes'])

## Cost of this run
| Calls | Count |
|---|---|
| deepseek:deepseek-flash | 5 |
| google_genai:gemini-3.1-flash-lite | 4 |
| query embeddings | 0 |
| Cohere reranks | 0 |
| cache hits (free) | 25 |
