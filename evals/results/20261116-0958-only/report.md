# Evaluation: 20261116-0958-only
2026-11-16 09:58 · commit `e0086db` · prompts `2026-11-16.1` · 8 items evaluated (50 in the golden set)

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

Agentic mode, all evidence it gathered (planner searches, lookups, follow-ups): recall 75% over 6 answerable questions (includes follow-ups, so a different set from the table above; not limited to 5 passages).

## Answers by mode
| Metric | traditional | agentic |
|---|---|---|
| Outcome accuracy | 88% | 100% |
| Answered, when answerable | 100% | 100% |
| Refused, when out of scope | 50% | 100% |
| Asked to clarify, when ambiguous | - | - |
| Citation recall | 92% | 75% |
| Evidence recall | 92% | 75% |
| Answers passing every verifier check | 100% | 100% |
| Faithfulness (judge) | 98% | 100% |
| Relevancy 1-5 (judge) | 5.00 | 5.00 |
| Judge agreement with gemini-3.8-flash | - | - |
| Answers cross-checked | 0 | 0 |
| Answers judged by a model that also answered them (fallback) | 0 | 0 |
| Answers that used a fallback model (the primary failed) | 0 | 0 |
| LLM calls per question | 1.00 | 2.50 |
| Tokens per question | 2894 | 6249 |
| Latency p50 (s) | 3.21 | 7.10 |
| Latency p95 (s) | 5.65 | 30.22 |
| Errors (outages, crashes; excluded above) | 0 | 0 |

Latency counts only questions answered with live API calls (traditional: 8, agentic: 8); cached replays are excluded.

## By category (outcome accuracy · citation recall)
| Category | traditional | agentic |
|---|---|---|
| scenario | 100% · 90% | 100% · 70% |
| out_of_scope | 50% · - | 100% · - |
| two_documents | 100% · 100% | 100% · 100% |

## Failures to analyse, by category

**scenario**
- **card-2** (traditional): never retrieved: ['card:13.3']
- **card-2** (agentic): never retrieved: ['card:13.3']
- **rate-2** (traditional): faithfulness 0.90 (verdicts ['yes', 'yes', 'yes', 'yes', 'partly'])
- **rate-2** (agentic): never retrieved: ['rrf:9.8', 'rrf:9.9']

**out_of_scope**
- **scope-1** (traditional): expected refuse, got answer (partially_answered)

## Cost of this run
| Calls | Count |
|---|---|
| deepseek:deepseek-flash | 28 |
| google_genai:gemini-3.1-flash-lite | 13 |
| query embeddings | 14 |
| Cohere reranks | 16 |
| cache hits (free) | 16 |
