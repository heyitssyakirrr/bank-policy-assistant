# Evaluation: 20261201-1443-only
2026-12-01 14:43 · commit `9988414-dirty` · prompts `2026-12-01.1` · 8 items evaluated (50 in the golden set)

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

Agentic mode, all evidence it gathered (planner searches, lookups, follow-ups): recall 96% over 6 answerable questions (includes follow-ups, so a different set from the table above; not limited to 5 passages).

## Answers by mode
| Metric | traditional | agentic |
|---|---|---|
| Outcome accuracy | 75% | 100% |
| Answered, when answerable | 100% | 100% |
| Refused, when out of scope | 0% | 100% |
| Asked to clarify, when ambiguous | 0% | 100% |
| Citation recall | 90% | 96% |
| Evidence recall | 90% | 96% |
| Answers passing every verifier check | 100% | 100% |
| Faithfulness (judge) | 100% | 97% |
| Relevancy 1-5 (judge) | 5.00 | 5.00 |
| Judge agreement with gemini-3.8-flash | - | - |
| Answers cross-checked | 0 | 0 |
| Answers judged by a model that also answered them (fallback) | 0 | 0 |
| Answers that used a fallback model (the primary failed) | 0 | 0 |
| LLM calls per question | 1.00 | 2.62 |
| Tokens per question | 4028 | 7687 |
| Latency p50 (s) | 3.71 | 7.29 |
| Latency p95 (s) | 5.99 | 10.44 |
| Errors (outages, crashes; excluded above) | 0 | 0 |

Latency counts only questions answered with live API calls (traditional: 8, agentic: 8); cached replays are excluded.

## By category (outcome accuracy · citation recall)
| Category | traditional | agentic |
|---|---|---|
| scenario | 100% · 85% | 100% · 94% |
| out_of_scope | 0% · - | 100% · - |
| two_documents | 100% · 100% | 100% · 100% |
| follow_up | 100% · 100% | 100% · 100% |
| ambiguous | 0% · - | 100% · - |

## Failures to analyse, by category

**scenario**
- **scam-1** (traditional): never retrieved: ['ebanking:9.7']
- **scam-1** (agentic): faithfulness 0.92 (verdicts ['yes', 'partly', 'yes', 'yes', 'yes', 'yes'])
- **card-3** (agentic): faithfulness 0.90 (verdicts ['yes', 'yes', 'yes', 'yes', 'partly'])
- **rate-1** (traditional): never retrieved: ['rrf:9.13']
- **rate-1** (agentic): never retrieved: ['rrf:9.6']

**out_of_scope**
- **scope-1** (traditional): expected refuse, got answer (partially_answered)

**ambiguous**
- **ambiguous-1** (traditional): expected clarify, got answer (partially_answered)

## Cost of this run
| Calls | Count |
|---|---|
| deepseek:deepseek-flash | 34 |
| google_genai:gemini-3.1-flash-lite | 14 |
| query embeddings | 11 |
| Cohere reranks | 11 |
| cache hits (free) | 22 |
