# Handoff: where the build stands and how to learn it

> Written 16 Nov 2026, after the v2 evaluation and the pre-deploy review, by
> the Claude Code session that built v2. **Part A is for Syakir. Part B is
> for the next Claude Code session.** v1 (compliance staff, e-KYC/FTFC/AML)
> is frozen at the git tag `v1-submitted`; its hand-off is in this file at
> that tag.

---

# Part A: for Syakir

## A0. Words used below

| Word | Meaning |
|---|---|
| passage (or chunk) | One numbered paragraph or table of a PDF, stored with its document, S/G marker, page, effective date and product. The index holds 676. Code calls it a chunk; the UI and this file call it a passage. |
| evidence | The passages one question retrieved, labelled E1, E2, … by code. |
| planner, reviewer, generator, verifier | The four parts of the agent: plans the searches (LLM), checks the evidence is enough (LLM), writes the answer (LLM), checks every citation (code). |
| tool | Code the graph runs to fetch evidence: `search_policies` and `lookup_paragraphs`. |
| round | One review plus the searches it asks for; at most 2. |
| turn | One question and its answer, with every step, stored in the audit log. |
| dense search, BM25, RRF | Search by meaning (embeddings); search by exact words; Reciprocal Rank Fusion, which merges the two ranked lists by rank. |
| rerank | Cohere re-scores the merged candidates against the question; the best 8 go on. |
| golden set | 50 questions with the paragraphs a correct answer must cite ("gold paragraphs") and the right outcome. |
| judge | A second LLM (Gemini) that reads each answer and says whether each statement is supported by its cited passage: **faithfulness** is the share that are. |
| Hit@5, MRR@5 | Was a gold paragraph in the first 5 results? 1 ÷ the position of the first one. |
| citation recall | The share of gold paragraphs the answer cited (the UI says "Gold paragraphs cited"). |
| CCRIS, FMOS, NRIC | BNM's credit register; the Financial Markets Ombudsman Service; the MyKad number. |

## A1. Where things stand

v2, the customer edition, answers bank customers from six BNM documents:
Credit Card, Personal Financing, Reference Rate Framework, e-Banking Fraud,
Complaints Handling and FTFC (PROJECT_PLAN §14).

| Milestone (§14.6) | What | Commit | Status |
|---|---|---|---|
| N0 | Tag v1, branch, plan | `dc18810` | done |
| N1–N4 | Ingest the 6 PDFs one by one, remove the sector code, index 676 passages into `customer_chunks`, customer prompts, "What you can do" statements, dates, the answer UI | `f3411fc`, `ff49288` | done |
| N5 | Golden set (50 questions), evaluation, fixes | `e0086db` … `ae07ab2` | done: five full runs |
| N6 | Docs, merge into `feat/agentic-rag`, deploy | `6c8157a` + this file | **merge and deploy are yours** |

- **Tests:** 382 passing (`pytest -q`), ruff clean.
- **Branch:** `feat/customer-edition`. Nothing is pushed: Claude Code may not
  push; you can.
- **Final evaluation:** `evals/results/20261116-1136-full` (A7).
- **Waiting for you:**
  1. **Edit CLAUDE.md.** It still says "Never run a full evaluation
     yourself", but on 16 Nov you allowed Claude Code to run them during the
     pre-deploy review (PROJECT_PLAN §14.7). Only you may edit CLAUDE.md.
  2. **Record your golden-set spot-check** (A8 step 5).
  3. **Deploy:** the index copy, the merge, the push (A8 step 6).

## A2. What happened during the evaluation

Every change ran the same loop (CLAUDE.md "Every milestone runs this loop"):

```
plan → code + tests → ruff + pytest green → code-reviewer subagent → fix every finding
  → small real-API smoke check → PROGRESS.md (ledger, decisions) → commit
```

Five full runs: `20261028-0013` (yours), then `20261116-1014`, `-1048`,
`-1116` and `-1136` (Claude Code, with your OK). The first run and a review in
the app found these; each is fixed, measured again, and recorded in
PROJECT_PLAN §14.7:

| What was wrong | Found by | The fix |
|---|---|---|
| Answers ended with "you can complain to your bank", cited to a rule about card fees: 16 of the 17 statements the judge marked unsupported | the judge's "no" verdicts, run 0013 | Verifier **check 10**: such a step must cite a passage about complaints or redress, or code drops it |
| A scam question about CCRIS was refused | the outcome score, run 0013 | The planner's out-of-scope list said "credit scores"; CCRIS reporting is now in scope |
| Neighbouring paragraphs ranked 6th to 8th were cut (Reference Rate Framework 9.6 beside 9.13) | evidence recall, run 0013 | 8 passages per search instead of 5 |
| The judge timed out on about 50 calls | the run's warnings | A 90 s deadline for the judge only |
| 78 of 100 answers told the customer what "the passages" don't say | reading the answers, run 1014 | The generator says "BNM's rules"; the gaps line is one short sentence |
| The scam answer had no "What you can do" | asking it in the app | The **reviewer** had dropped the hotline, report and provisional-credit passages as off-topic; now it keeps next steps |
| The scam answer led with "you approved the payment yourself, so the protection may not apply": a fact the customer never stated | run 1116 (agentic citation recall fell to 86%) | "Don't assume facts; give the protection first, the exception as a condition" |

The **code-reviewer** (a separate Claude with a fresh context) reviewed
twice. Its catches worth knowing: "dispute" in these documents means a
disputed *transaction*, not a complaint route, so check 10 must not accept
it; the Evaluation page showed agentic as *faster* than traditional, because
turns with a cached planner call counted as live.

**Accepted, not fixed:** traditional mode has no planner, so it answers 5
of 6 out-of-scope questions with "BNM's rules don't say X" plus related
rules, instead of declining. You chose to keep it (16 Nov): a refusal step
would give it a planner in all but name.

## A3. The architecture

```
 Live app (Streamlit Cloud, UI_BACKEND=local):  Browser ─► ui/ ─► TurnRunner, in the same process
 Docker / local API (UI_BACKEND=api):           Browser ─► ui/ ─HTTP + stream─► FastAPI (app/api/) ─► TurnRunner

 TurnRunner (app/api/runner.py): 1. mask PII  2. run a graph  3. write audit rows  4. stream each step

 traditional graph (app/agent/traditional.py)
   retrieve ─► generate ─► verify ─(serious problem, once)─► generate ─► verify ─► finish

 agentic graph (app/agent/graph.py)
   plan ─┬─ out of scope / small talk ─► respond ───────────────────────────────────► finish
         ├─ unclear ─► ask a clarifying question ──────────────────────────────────► finish
         └─ search + lookup (tools, in parallel) ─► review ─(not enough, ≤ 2 rounds)─► search again
                                                       └─(enough)─► generate ─► verify ─(serious problem, once)─► generate
                                                                                 └─(passed)─► finish

 Both graphs share: the search engine, the generator, the verifier, the LLM adapter.
   search engine (app/services/): exact paragraph lookup + dense + BM25 ─► RRF ─► Cohere rerank ─► top 8
   LLM adapter (app/llm/models.py): deepseek-flash, Gemini fallback; rate limits, cache, retries
   stores: Qdrant (customer_chunks, 676 passages) · Postgres (conversation memory, audit tables)
```

**Where everything lives:**

| Folder | What | Start reading at |
|---|---|---|
| `app/data/ingest_manifest.yaml` | The facts a person read in the PDFs: effective dates, Islamic-only paragraphs, pages to skip | the file itself |
| `app/ingestion/` | Offline: PDFs → 676 passages → Qdrant | `pipeline.py`, `indexer.py` |
| `app/core/documents.py` | The six documents, read from the manifest | `policy_documents()` |
| `app/services/` | The search engine | `search_service.py` |
| `app/llm/` | The one adapter every LLM call goes through | `models.py` |
| `app/agent/` | Both graphs, prompts, the verifier | `graph.py`, `verification.py` |
| `app/api/` | FastAPI, the runner, what a turn looks like | `runner.py`, `views.py` |
| `ui/` | Streamlit | `app.py`, `components.py` |
| `evals/` | Golden set, metrics, judge, report | `run.py`, `golden_set.yaml` |
| `tests/` | 382 tests; `fakes.py` is the scripted LLM | `test_agentic_graph.py` |

## A4. One question, end to end (real data, 16 Nov)

The question: **"Money left my account after I clicked a link in an SMS. Will
my bank refund me?"**, agentic mode, the first example on the Ask page. Every
value below is from the audit tables (turn `d3786530…`).

**1. The runner** masks PII (nothing here; "900101-14-5678" would become
`[NRIC]`), creates the conversation, and streams events. The UI shows each
step as it arrives.

**2. The planner** (`understand_question`, `app/agent/planning.py`): one LLM
call returns a `QueryPlan` (`app/agent/schemas.py`):
```json
{"route": "search",
 "standalone_question": "Will my bank refund money that left my account after I clicked a link in an SMS (unauthorised e-banking transaction)?",
 "searches": [
   {"query": "customer not liable for losses from unauthorised e-banking transaction, sharing of losses", "documents": ["ebanking"]},
   {"query": "disputed transaction investigation, written decision and provisional credit", "documents": ["ebanking"]},
   {"query": "fraud hotline and safety tips for scam victims", "documents": ["ebanking"]}],
 "reasoning": "The customer asks about liability for money lost to a scam link, which is covered by the e-banking fraud policy document."}
```
The customer said "money left my account"; the planner searched in the
document's words ("unauthorised e-banking transaction"). Code sanitises the
plan (at most 3 searches, the route matches the content).

**3. Three searches, in parallel.** `search_policies` is a **tool**
(`app/agent/tools.py`): code the graph runs, here once per search, 8
passages each. Code labels the evidence E1, E2, …

**4. The reviewer** (`review_evidence`, `app/agent/review.py`): *"Reviewed
evidence: 9 relevant passages, enough to answer"*. It keeps the passages on
who bears the loss *and* the ones giving the customer a next step (9.3, the
police report). Enough, so there is no second round.

**5. The generator** (`generate_answer`, `app/agent/nodes.py`) returns a
`GroundedAnswer`: each statement has `evidence_ids`, an exact `quote` and an
`obligation` (must, should_or_may, action, information), which the UI turns
into the cards *Your bank must*, *Your bank should or may*, *What you can do
now*, and a folded *Good to know*. Since 1 Dec it also returns up to 2
`suggested_questions` the customer may ask next; code cleans them as soon as
the generator replies (short, distinct, real questions), and `finish` drops
them for a refusal, a clarifying question or an outage.

**6. The verifier** (`verify_answer` in `app/agent/nodes.py`, which calls
`check_answer` in `app/agent/verification.py`) is plain code. The first
answer failed:
```
quote_not_found: quote 'FI shall not solely rely on whether the customer has authenticated
the transaction' is not in E7
```
(E7, e-Banking Fraud 5.2, says "FI**s** shall not solely rely…": the model
changed a word.) One regeneration with that feedback; the second answer
passed.

**7. The answer** (4 LLM calls, 9.2 s; shown on 16 Nov, before the 1 Dec
redesign turned "Possibly" into a chip and the groups into cards):
- **The summary:** "Possibly: your bank must refund losses from an
  unauthorised e-banking transaction unless it can prove you acted
  fraudulently, refused to cooperate, or failed your own security
  obligations… If you willingly performed and approved the payment yourself,
  it is not treated as unauthorised."
- **Your bank must:** not hold you responsible unless it proves fraud… (9.6);
  not decide a payment was yours just because it passed authentication, such
  as a one-time code (5.2); back a decision against you with evidence and an
  independent review (9.9).
- **What you can do:** "Report the fraud to your bank at once; once you lodge
  a report, your bank must immediately advise you to make a police report…"
  (9.3).
- **Good to know:** the definition of an unauthorised transaction (5.2).

**8. Saved:** one `turns` row (plan, evidence, answer, every verification
report, models, prompt version `2026-11-16.7`, tokens, latency) and one
`turn_events` row per step. Both tables are **append-only**: database
triggers reject UPDATE, DELETE and TRUNCATE.

## A5. The design decisions you must be able to defend

1. **LLM for judgment, code for facts.** The LLM plans, reviews and writes.
   Code checks citations, quotes, S/G, cross-references, dates, limits and
   PII, because those have one correct answer.
2. **Facts from the PDF, not the model.** Effective dates and Islamic-only
   paragraphs are read from each document's own clauses into the manifest,
   stored on every passage, and shown as badges by code ("From 1 January
   2027", "Islamic credit cards (credit card-i) only").
3. **A bounded agent, not a free loop.** At most 2 rounds, 3 searches per
   plan, and a request budget of 5 LLM calls, 6 searches and 60 s.
4. **Citations by label.** The LLM cites `E3`; it never types a paragraph
   number, so it can't invent a citation. Code turns `E3` into the paragraph,
   page and PDF link.
5. **Two layers for a customer.** The reading layer (a verdict chip, the short
   answer, cards for the bank's duties and the customer's next steps, suggested
   questions) in plain words; the proof (the policy wording, the steps, the
   cost) one click away in *Sources and how it was answered*.
6. **Same engine, two modes.** Both graphs share search, generator and
   verifier, so the comparison measures the agent's decisions.
7. **Degrade, never crash.** Planner down → plain search; reviewer down →
   answer from all evidence; reranker down → merged order; a model
   overloaded → the other provider's model.

## A6. Tests (pytest): what they prove

```
evaluation (evals/, real models, run on demand)    "is it actually good?"
UI and API tests (tests/test_ui_*.py, test_api.py) "does the service contract hold?"
graph-path tests (scripted fake LLM)               "does each decision path work?"
unit tests (pure functions)                        "is each piece correct?"
```

- **The scripted fake LLM** (`tests/fakes.py` → `ScriptedLLM`) returns fixed
  plans, reviews and answers, so every path through the graphs runs the same
  way every time.
- The verifier's tests use real BNM wording (FTFC 15.10, Credit Card 33.3,
  Complaints Handling 11.11), so check 10 is tested on the text it will meet.
- No test calls DeepSeek, Gemini, Cohere, Qdrant or Postgres. Run: `pytest -q`
  (about 30 s).

## A7. Evaluation: what it measures

- **Golden set:** `evals/golden_set.yaml`, 50 customer questions in 7
  categories (scenario, two documents, product variant, not yet in force,
  follow-up, out of scope, ambiguous). Claude Code wrote them after reading
  the documents and re-read every gold paragraph; your spot-check is the
  human check. Answers are given as of 27 Oct 2026 (`--as-of`), so the 2027
  rules stay "not yet in force".
- **Retrieval, stage by stage:** each search stage (dense, BM25, merged,
  + exact lookup, + rerank, + selection) scored on Hit@5 and MRR@5.
- **Answers, both modes:** the right outcome (answer, decline, or ask to
  clarify), citation recall, evidence recall (gold paragraphs retrieved),
  answers passing every verifier check, the judge's faithfulness and
  relevancy, calls, tokens, latency (counted only when every LLM call was
  live, not replayed from the cache).
- **Final run** (`20261116-1136-full`, commit `ae07ab2`):

  | | Traditional | Agentic |
  |---|---|---|
  | Right outcome | 86% | 100% |
  | Citation recall | 89% | 91% |
  | Answers passing every verifier check | 100% | 100% |
  | Faithfulness (judge) | 99% | 98% |
  | LLM calls per question | 1.04 | 2.84 |
  | Median time (live, run `20261116-1014-full`) | 3.4 s | 7.9 s |

  Full write-up: [testing_and_evaluation.md](testing_and_evaluation.md).

## A8. Your hands-on plan

Do these in order. Each step says what it costs. DeepSeek is paid (a
fraction of a cent per question); Gemini and Cohere are free tiers (Cohere's
trial: about 1,000 reranks a month).

**Step 1. Get the stack running** (free)
```powershell
cd "C:\AI Projects\bank-policy-assistant"
.venv\Scripts\activate
docker compose up -d db qdrant
pytest -q                                   # expect 382 passed
```

**Step 2. Ask from the command line.** A new agentic question costs about 3
DeepSeek calls, 3 Gemini embeddings and 3 Cohere reranks; a repeat is free
from the cache. The `--follow-up` command is two questions.
```powershell
python -m scripts.ask "Money left my account after I clicked a link in an SMS. Will my bank refund me?" --mode agentic --steps
python -m scripts.ask "How much late payment charge can my credit card issuer charge me?" --mode agentic --follow-up "What if it's an Islamic card?"
```

**Step 3. Run the app locally** (same costs per question; the cache line
makes repeats free). It runs the agent in the same process like the live
site, but without the live site's question limits, on your local Qdrant and
Postgres.
```powershell
$env:UI_BACKEND = "local"
$env:LIVE_RESPONSE_CACHE = "true"
streamlit run ui/app.py
```
Open http://localhost:8501 and follow [demo_script.md](demo_script.md).

**Step 4. Look at the audit trail** (free)
```powershell
docker exec bank-policy-assistant-db-1 psql -U postgres -d bankpolicy -c "select mode, left(question,50), status, llm_calls, latency_ms from turns order by created_at desc limit 5;"
```

**Step 5. Record your golden-set spot-check** (free). A spot-check confirms a
person agrees with the gold labels. For each of the 10 items you read: run
`python -m evals.golden --show <ID>`, open the PDF at those paragraphs, and
confirm a correct answer must cite them. Then add the IDs under `syakir:` in
`evals/golden_review.yaml`, e.g. `syakir: [scam-1, card-3, rate-1, …]`. The
count appears in the next evaluation report.

**Step 6. Deploy to the same link** (0 Gemini calls; [DEPLOY.md](DEPLOY.md),
"Updating v1 to v2 on the same link")
1. Copy the index to Qdrant Cloud, in a **new** terminal with the venv active:
   ```powershell
   $env:QDRANT_URL = "https://<your-cluster>.cloud.qdrant.io:6333"
   $env:QDRANT_API_KEY = "<your Qdrant API key>"
   $env:QDRANT_COLLECTION = "customer_chunks"
   python -m app.ingestion.indexer --require-cached
   ```
   Expect `points in 'customer_chunks': 676`. Never add `--recreate`.
   **Close that terminal afterwards**, so nothing else uses the cloud
   address by accident.
2. In Streamlit's **Secrets**: if `QDRANT_COLLECTION` is set, change it to
   `customer_chunks` (if it isn't set, nothing to do).
3. Ask Claude Code to merge `feat/customer-edition` into `feat/agentic-rag`.
4. Push: `git push origin feat/agentic-rag`. Streamlit redeploys within minutes.
5. Check the live app: the Ask page asks *What happened with your bank?*,
   with six topic tiles; ask the demo questions.

## A9. Known issues and limits (be honest about these in the demo)

- Traditional mode rarely declines an out-of-scope question (1 of 6 in the
  final run); agentic declines all 6. Accepted (A2).
- Some neighbouring paragraphs are still missed: Reference Rate Framework
  9.6, 9.9, 9.12, 9.22; FTFC 16.9 and 11.4.
- Keyword search is weak on customer wording: BM25 alone finds a gold
  paragraph in the first 5 for 44% of questions; merging it with dense search
  (74%) is worse than dense alone (97%) until the reranker restores 97%. It
  stays for exact paragraph numbers ("13.3"), which dense search misses.
- The second judge (`gemini-3.8-flash`) was overloaded on most runs: only 2
  answers were ever cross-checked (both agreed), too few to measure
  agreement.
- Cohere's trial key allows 10 calls a minute, shared by everything using the
  key: running an evaluation while using the app makes the app fall back to
  the merged order, with noticeably worse answers.
- Not included: two documents the credit card rules refer to (debt
  collection, fees and charges), investments, hire purchase. English only.
- The generator is non-deterministic; the verifier keeps each answer honest,
  the evaluation measures the average.

## A10. Check yourself (explain it in your own words)

1. **Why did the scam answer lose its "What you can do" section, and why was
   the fix in the reviewer, not the generator?**
   *Model answer:* the reviewer decides which passages the generator sees; it
   judged the hotline and police-report passages off-topic for "will my bank
   refund me?", so the generator never had them. A generator rule can't cite
   a passage it was never given.
2. **Why is check 10 code, not a prompt rule alone?**
   *Model answer:* whether a cited passage is about complaints is a fact code
   can check (its words, or its document), and a prompt rule is followed
   only most of the time. The prompt makes the mistake rare; the check makes
   sure it never reaches the customer.
3. **Why do answers run "as of 27 Oct 2026" in the evaluation?**
   *Model answer:* whether a rule is "not yet in force" depends on the date.
   Pinning it keeps the not-yet-in-force questions meaningful and the
   response cache valid when the evaluation is re-run on another day.
4. **Why does agentic cost about 2.7× the calls of traditional (2.84 vs
   1.04)?**
   *Model answer:* the planner and the reviewer are extra LLM calls (plus a
   regeneration when the verifier finds a problem); traditional makes one
   generator call. The extra calls buy the refusals, the follow-ups and the
   right passages.

---

# Part B: for the next Claude Code session

1. **Read first:** this file, then PROGRESS.md (decisions log, quota ledger),
   then PROJECT_PLAN.md §14 (v2) and §14.7 (what the evaluation changed).
   CLAUDE.md's rules still apply in full.
2. **What's next:** the merge into `feat/agentic-rag` once Syakir has copied
   the index to Qdrant Cloud (A8 step 6); he pushes. Then check the live app
   with the demo questions. The v1-era docs that remain (design_qa.md,
   agentic_rag_investigation.md) carry a v1 banner; rewrite them only if
   Syakir asks.
3. **Evaluations:** on 16 Nov Syakir allowed Claude Code to run full
   evaluations during the pre-deploy review (§14.7). Until he updates
   CLAUDE.md, ask him before running another. Estimate first
   (`python -m evals.run --full --estimate`), commit before a run so the
   report names a clean commit, and log every run in the ledger.
4. **Teaching mode.** When Syakir types `/tour`, follow `.claude/skills/tour`:
   the concept ladder (PROJECT_PLAN §11) from one LLM call upwards, then
   Part A one section at a time, with the real file and lines, the free
   commands, and the check-yourself questions; wait for his answer before
   moving on. Say the cost before running anything that spends quota,
   DeepSeek included.
5. **Quota.** Check the PROGRESS.md ledger before any real call. Gemini
   Flash-Lite allows 500 calls a day per model, resetting at 4 pm Malaysia
   time (3 pm during US daylight saving); Cohere's trial about 1,000 a month.
