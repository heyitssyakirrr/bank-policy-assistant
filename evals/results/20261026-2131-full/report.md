# Evaluation: 20261026-2131-full
2026-10-26 21:31 · commit `692811b` · prompts `2026-10-24.8` · 49 items evaluated (49 in the golden set)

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
| dense only | 36 | 86% | 73% | 0.76 |
| BM25 only | 36 | 69% | 51% | 0.57 |
| hybrid (RRF) | 36 | 86% | 67% | 0.69 |
| + exact lookup | 36 | 86% | 67% | 0.69 |
| + rerank | 36 | 86% | 72% | 0.77 |
| + selection | 36 | 86% | 72% | 0.77 |

**Where adding a stage made an item worse** (from hybrid onwards, each stage builds on the last):
- scenario-7 (scenario): + exact lookup → + rerank: MRR@5 0.20 → 0.00; top 5 before ['amlcft:27.4.4', 'amlcft:27.1.1', 'amlcft:27.3.5', 'amlcft:27.3.6', 'amlcft:27.4.8'], after ['amlcft:27.4.4', 'amlcft:28.5.2', 'amlcft:27.6.2', 'amlcft:27.6.3', 'amlcft:27.4.1']
- compare-1 (comparison): + exact lookup → + rerank: MRR@5 1.00 → 0.50; top 5 before ['amlcft:14A.15.7', 'amlcft:14C.16.8', 'amlcft:14B.17.7', 'amlcft:14A.15.2', 'amlcft:14D.16.2'], after ['ekyc:6.2', 'ekyc:8.10', 'amlcft:14A.15.7', 'amlcft:14C.16.8', 'amlcft:14A.15.2']
- compare-4 (comparison): + exact lookup → + rerank: MRR@5 0.50 → 0.20; top 5 before ['ekyc:Appendix 4:11', 'ekyc:9.1', 'ekyc:9.2', 'amlcft:24.3', 'amlcft:24.5'], after ['ekyc:8.16', 'ekyc:Appendix 4:11', 'ekyc:8.9', 'ekyc:8.4', 'amlcft:24.1']
- sector-1 (sector_specific): + exact lookup → + rerank: MRR@5 1.00 → 0.50; top 5 before ['amlcft:14B.17.1', 'amlcft:14B.17.9', 'amlcft:14B.17.2', 'amlcft:14B.17.5', 'amlcft:14B.17.8'], after ['amlcft:14B.17.9', 'amlcft:14B.17.1', 'amlcft:14B.17.2', 'amlcft:14B.17.7', 'amlcft:14B.17.5']

Agentic mode, all evidence it gathered (planner searches, lookups, follow-ups): recall 87% over 40 answerable questions (includes follow-ups, so a different set from the table above; not limited to 5 passages).

## Answers by mode
| Metric | traditional | agentic |
|---|---|---|
| Outcome accuracy | 96% | 100% |
| Answered, when answerable | 100% | 100% |
| Refused, when out of scope | 100% | 100% |
| Asked to clarify, when ambiguous | 0% | 100% |
| Citation recall | 72% | 87% |
| Evidence recall | 72% | 87% |
| Answers passing every verifier check | 98% | 100% |
| Faithfulness (judge) | 99% | 97% |
| Relevancy 1-5 (judge) | 5.00 | 5.00 |
| Judge agreement with gemini-3.8-flash | - | - |
| Answers cross-checked | 0 | 0 |
| Answers judged by a model that also answered them (fallback) | 0 | 0 |
| Answers that used a fallback model (the primary failed) | 0 | 0 |
| LLM calls per question | 1.06 | 3.14 |
| Tokens per question | 2726 | 7894 |
| Latency p50 (s) | 3.94 | 13.24 |
| Latency p95 (s) | 11.77 | 32.92 |
| Errors (outages, crashes; excluded above) | 0 | 0 |

Latency counts only questions answered with live API calls (traditional: 13, agentic: 13); cached replays are excluded.

## By category (outcome accuracy · citation recall)
| Category | traditional | agentic |
|---|---|---|
| paraphrased | 100% · 90% | 100% · 97% |
| scenario | 100% · 56% | 100% · 81% |
| comparison | 100% · 62% | 100% · 90% |
| cross_reference | 100% · 62% | 100% · 100% |
| sector_specific | 100% · 100% | 100% · 75% |
| follow_up | 100% · 75% | 100% · 75% |
| out_of_scope | 100% · - | 100% · - |
| ambiguous | 0% · - | 100% · - |

## Failures to analyse, by category

**paraphrased**
- **fact-3** (agentic): never retrieved: ['ekyc:8.27']
- **fact-7** (agentic): faithfulness 0.67 (verdicts ['yes', 'yes', 'no'])
- **fact-10** (traditional): never retrieved: ['ftfc:16.2']

**scenario**
- **scenario-1** (traditional): never retrieved: ['amlcft:21.4.3']
- **scenario-2** (traditional): never retrieved: ['amlcft:22.1.1', 'amlcft:22.2.1', 'amlcft:22.2.3']
- **scenario-2** (agentic): never retrieved: ['amlcft:22.2.3']; faithfulness 0.95 (verdicts ['yes', 'yes', 'partly', 'yes', 'yes', 'yes', 'yes', 'yes', 'yes', 'yes'])
- **scenario-3** (traditional): never retrieved: ['amlcft:22.1.1', 'amlcft:22.3.1', 'amlcft:22.3.2']
- **scenario-3** (agentic): never retrieved: ['amlcft:22.3.1', 'amlcft:22.3.2']
- **scenario-4** (traditional): never retrieved: ['amlcft:23.1']
- **scenario-6** (traditional): never retrieved: ['amlcft:14A.12.1']
- **scenario-7** (traditional): never retrieved: ['amlcft:27.4.8', 'amlcft:27.6.1', 'amlcft:27.8.1']
- **scenario-7** (agentic): never retrieved: ['amlcft:27.4.8', 'amlcft:27.8.1']
- **scenario-9** (traditional): never retrieved: ['ekyc:8.1', 'ekyc:8.4', 'ekyc:8.20']
- **scenario-9** (agentic): never retrieved: ['ekyc:8.1']
- **scenario-10** (agentic): never retrieved: ['ekyc:8.18']
- **scenario-11** (traditional): faithfulness 0.83 (verdicts ['yes', 'yes', 'yes', 'yes', 'yes', 'no'])
- **scenario-12** (traditional): faithfulness 0.75 (verdicts ['yes', 'yes', 'yes', 'yes', 'yes', 'yes', 'no', 'no'])
- **scenario-12** (agentic): faithfulness 0.59 (verdicts ['yes', 'yes', 'yes', 'yes', 'no', 'no', 'yes', 'yes', 'yes', 'yes', 'yes', 'yes', 'no', 'no', 'no', 'no', 'no'])

**comparison**
- **compare-1** (traditional): never retrieved: ['ekyc:8.4', 'amlcft:14A.15.9']
- **compare-3** (traditional): never retrieved: ['ekyc:8.10']
- **compare-4** (traditional): never retrieved: ['ekyc:9.1', 'ekyc:9.2', 'amlcft:24.3']
- **compare-4** (agentic): never retrieved: ['ekyc:9.1']
- **compare-6** (traditional): never retrieved: ['amlcft:14C.16.1', 'amlcft:14C.16.10', 'amlcft:14C.16.11', 'amlcft:14C.16.12']
- **compare-6** (agentic): never retrieved: ['amlcft:14A.15.1', 'amlcft:14C.16.1']; faithfulness 0.91 (verdicts ['yes', 'no', 'yes', 'yes', 'yes', 'yes', 'yes', 'yes', 'yes', 'yes', 'yes'])

**cross_reference**
- **xref-1** (traditional): never retrieved: ['ekyc:8.4']
- **xref-1** (agentic): faithfulness 0.86 (verdicts ['yes', 'yes', 'yes', 'yes', 'yes', 'no', 'yes'])
- **xref-2** (traditional): faithfulness 0.88 (verdicts ['yes', 'yes', 'yes', 'partly'])
- **xref-3** (traditional): never retrieved: ['ekyc:8.13']; faithfulness 0.94 (verdicts ['yes', 'yes', 'yes', 'yes', 'yes', 'yes', 'yes', 'partly', 'yes'])
- **xref-4** (traditional): never retrieved: ['amlcft:14A.15.7']

**sector_specific**
- **sector-3** (agentic): never retrieved: ['amlcft:14D.16.1']

**follow_up**
- **followup-1** (traditional): never retrieved: ['amlcft:14B.17.1']
- **followup-2** (agentic): never retrieved: ['ekyc:8.24']
- **followup-4** (agentic): faithfulness 0.67 (verdicts ['yes', 'no', 'no', 'yes', 'yes', 'yes'])

**ambiguous**
- **ambiguous-1** (traditional): expected clarify, got answer (answered)
- **ambiguous-2** (traditional): expected clarify, got answer (partially_answered)

## Cost of this run
| Calls | Count |
|---|---|
| deepseek:deepseek-flash | 63 |
| google_genai:gemini-3.1-flash-lite | 30 |
| google_genai:gemini-3.8-flash | 3 |
| query embeddings | 50 |
| Cohere reranks | 50 |
| cache hits (free) | 592 |
