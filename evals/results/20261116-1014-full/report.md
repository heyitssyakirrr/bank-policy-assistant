# Evaluation: 20261116-1014-full
2026-11-16 10:14 · commit `7f6d47c` · prompts `2026-11-16.1` · 50 items evaluated (50 in the golden set)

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
| dense only | 39 | 97% | 82% | 0.82 |
| BM25 only | 39 | 44% | 37% | 0.29 |
| hybrid (RRF) | 39 | 74% | 60% | 0.54 |
| + exact lookup | 39 | 74% | 60% | 0.54 |
| + rerank | 39 | 97% | 85% | 0.87 |
| + selection | 39 | 97% | 85% | 0.87 |

**Where adding a stage made an item worse** (from hybrid onwards, each stage builds on the last):
- fair-1 (scenario): + exact lookup → + rerank: MRR@5 0.25 → 0.00; top 5 before ['ftfc:16.10', 'ftfc:14.4', 'ftfc:14.10', 'ftfc:14.10', 'ftfc:14.8'], after ['ftfc:14.4', 'ftfc:13.7', 'ftfc:14.1', 'ftfc:14.10', 'ftfc:16.10']

Agentic mode, all evidence it gathered (planner searches, lookups, follow-ups): recall 94% over 42 answerable questions (includes follow-ups, so a different set from the table above; not limited to 5 passages).

## Answers by mode
| Metric | traditional | agentic |
|---|---|---|
| Outcome accuracy | 90% | 100% |
| Answered, when answerable | 100% | 100% |
| Refused, when out of scope | 50% | 100% |
| Asked to clarify, when ambiguous | 0% | 100% |
| Citation recall | 91% | 90% |
| Evidence recall | 93% | 94% |
| Answers passing every verifier check | 100% | 100% |
| Faithfulness (judge) | 99% | 99% |
| Relevancy 1-5 (judge) | 4.98 | 5.00 |
| Judge agreement with gemini-3.8-flash | 100% | - |
| Answers cross-checked | 2 | 0 |
| Answers judged by a model that also answered them (fallback) | 0 | 0 |
| Answers that used a fallback model (the primary failed) | 0 | 0 |
| LLM calls per question | 1.00 | 2.84 |
| Tokens per question | 3608 | 8078 |
| Latency p50 (s) | 3.38 | 7.92 |
| Latency p95 (s) | 4.67 | 21.34 |
| Errors (outages, crashes; excluded above) | 0 | 0 |

Latency counts only questions answered with live API calls (traditional: 50, agentic: 50); cached replays are excluded.

## By category (outcome accuracy · citation recall)
| Category | traditional | agentic |
|---|---|---|
| scenario | 100% · 98% | 100% · 90% |
| two_documents | 100% · 56% | 100% · 89% |
| product_variant | 100% · 75% | 100% · 75% |
| not_yet_in_force | 100% · 83% | 100% · 100% |
| follow_up | 100% · 67% | 100% · 100% |
| out_of_scope | 50% · - | 100% · - |
| ambiguous | 0% · - | 100% · - |

## Failures to analyse, by category

**scenario**
- **scam-1** (traditional): never retrieved: ['ebanking:9.7']
- **scam-1** (agentic): retrieved but not cited: ['ebanking:9.5']
- **card-8** (agentic): faithfulness 0.75 (verdicts ['yes', 'partly'])
- **card-13** (agentic): retrieved but not cited: ['card:26.3']
- **rate-1** (traditional): never retrieved: ['rrf:9.13']
- **rate-1** (agentic): never retrieved: ['rrf:9.6']
- **rate-2** (traditional): faithfulness 0.83 (verdicts ['yes', 'yes', 'yes', 'yes', 'yes', 'no'])
- **rate-2** (agentic): never retrieved: ['rrf:9.9']
- **rate-3** (agentic): never retrieved: ['rrf:9.12']
- **rate-5** (traditional): faithfulness 0.83 (verdicts ['yes', 'yes', 'yes', 'yes', 'yes', 'no'])
- **rate-5** (agentic): never retrieved: ['rrf:9.22']
- **loan-1** (traditional): faithfulness 0.83 (verdicts ['yes', 'yes', 'yes', 'yes', 'yes', 'no'])
- **loan-2** (traditional): faithfulness 0.90 (verdicts ['yes', 'yes', 'yes', 'yes', 'partly'])
- **fair-1** (agentic): never retrieved: ['ftfc:16.9']
- **fair-2** (agentic): never retrieved: ['ftfc:11.4']

**two_documents**
- **two-2** (traditional): never retrieved: ['complaints:11.6', 'complaints:12.3']
- **two-3** (traditional): never retrieved: ['complaints:11.6', 'complaints:12.3']
- **two-3** (agentic): retrieved but not cited: ['ebanking:10.1']

**product_variant**
- **islamic-1** (traditional): never retrieved: ['card:20.2']
- **islamic-2** (agentic): retrieved but not cited: ['card:18.2']

**not_yet_in_force**
- **future-3** (traditional): never retrieved: ['pf:10.4']

**follow_up**
- **followup-1** (traditional): retrieved but not cited: ['card:20.4']

**out_of_scope**
- **scope-1** (traditional): expected refuse, got answer (partially_answered)
- **scope-4** (traditional): expected refuse, got answer (partially_answered)
- **scope-5** (traditional): expected refuse, got answer (partially_answered)

**ambiguous**
- **ambiguous-1** (traditional): expected clarify, got answer (partially_answered)
- **ambiguous-2** (traditional): expected clarify, got refuse (not_covered)

## Cost of this run
| Calls | Count |
|---|---|
| deepseek:deepseek-flash | 205 |
| google_genai:gemini-3.1-flash-lite | 89 |
| google_genai:gemini-3.8-flash | 6 |
| query embeddings | 93 |
| Cohere reranks | 99 |
| cache hits (free) | 303 |
