# Your bank and your rights: agentic RAG over BNM's customer-protection rules

An assistant for **bank customers in Malaysia**. Tell it what happened (money
left your account after a scam SMS, your home-loan instalment went up, a credit
card you never asked for arrived, your complaint is being ignored) and it
explains, from Bank Negara Malaysia's own policy documents only:

- **what your bank must do** (an S paragraph: "shall" / "must");
- **what you can do next** (report, complain, take it to the Financial Markets
  Ombudsman Service);
- **what your bank should or may do** (a G paragraph: guidance);
- **from when** a rule applies, if it isn't in force yet ("From 1 January 2027, ...").

Every statement cites its paragraph and page. It refuses what the documents
can't answer: a bank's live rates or fees, advice on what to do with your money,
investments, hire purchase.

It runs in two modes over the same search engine, so the difference can be shown
and measured:
- **traditional RAG:** retrieve → generate → verify;
- **agentic RAG:** a LangGraph agent that plans the searches, runs them in
  parallel, reviews the evidence, follows cross-references, and only then answers.

**Live demo:** https://bnm-policy-assistant.streamlit.app/

**Docs:** [guide to the six documents](docs/policy_guide.md) · [architecture](docs/architecture.md) · [agentic RAG investigation](docs/agentic_rag_investigation.md) ·
[testing and evaluation](docs/testing_and_evaluation.md) · [design decisions Q&A](docs/design_qa.md) ·
[plan and milestones](PROJECT_PLAN.md) (v2: §14) · [build log](PROGRESS.md) · [deployment](docs/DEPLOY.md)

> **v1** (submitted 26 Oct 2026) answered *compliance staff* from the e-KYC,
> FTFC and AML/CFT documents. It is frozen as the git tag `v1-submitted`, with
> its evaluation runs in `evals/results/v1-submitted/`. Why v2 changed the user:
> PROJECT_PLAN.md §14.1.

## The six documents

| Document | Issued | What a customer can ask |
|---|---|---|
| Credit Card and Credit Card-i | 19 Dec 2025 | eligibility, minimum payment, late charges, unsolicited cards and limit increases, disputed charges, closing a card; conventional vs Islamic |
| Personal Financing | 30 Sep 2025 | tenure, "pre-approved" offers, BNPL; the flat-rate ban from 1 Jan 2027 |
| Reference Rate Framework | 27 Mar 2026 | why a floating instalment changed, how fast, the notice you get |
| Fair Treatment for Victims of Unauthorised e-Banking Transactions | 28 Jun 2024 | scams: liability, the investigation, provisional credit |
| Complaints Handling | 28 Mar 2025 | reply times, the written decision, the ombudsman (FMOS) |
| Fair Treatment of Financial Consumers | 27 Mar 2024 | unfair terms, pressure selling, advice, insurance claims, vulnerable customers |

## One real answer (smoke run, 27 Oct, agentic mode; shown as text, before the 1 Dec redesign)

*"My personal loan from a credit company charges interest on a flat rate. I
heard flat-rate loans are being banned. Is that true?"*

> **In short:** Yes, but only from 1 January 2027: your provider will be banned
> from charging interest or profit on personal financing using the flat rate or
> Rule of 78 method.
>
> **Your bank must** · From 1 January 2027, your provider must not offer personal
> financing where the interest or profit charge is worked out using the flat
> rate and/or Rule of 78 method. `Personal Financing PD 10.11 (S)` · badge: *From 1 January 2027*

The date isn't the model's memory: ingestion stored it on paragraph 10.11 from
the document's own effective-date clause (para 5.1), the passage reached the
model with the note "Not yet in force: takes effect on 1 January 2027". Each
statement citing it gets a "From 1 January 2027" badge, and if the summary
leaves the date out, the verifier adds "This applies from 1 January 2027."

## Results

50 customer questions in 7 categories (`evals/golden_set.yaml`), written the
way customers ask, each with gold paragraphs checked against the PDFs. Final
run `evals/results/20261116-1136-full` (commit `ae07ab2`):

| | Traditional | Agentic |
|---|---|---|
| Right outcome (answer / refuse / clarify) | 86% | **100%** |
| Refused, when the documents don't cover it | 1 of 6 | **6 of 6** |
| Gold paragraphs cited | 89% | 91% |
| Answers passing every citation check | 100% | 100% |
| Statements supported by their citation (LLM judge) | 99% | 98% |
| Median time, live calls (`20261116-1014-full`) | 3.4 s | 7.9 s |

Traditional mode has no planner, so for a question the documents don't cover
it usually answers "BNM's rules don't say X" with related rules instead of
declining: an accepted limit (PROJECT_PLAN §14.7). How the first v2 run's
failures were fixed: [docs/testing_and_evaluation.md](docs/testing_and_evaluation.md).
v1 (40 compliance questions) is in the README at the tag `v1-submitted`.

## How it works

```
OFFLINE (once)
  6 PDFs ─► Docling parse ─► rules find numbered paragraphs, S/G, tables, footnotes
         ─► 676 chunks, each with its effective date and product (conventional / Islamic)
         ─► Gemini embeddings (768 numbers each) + BM25 ─► Qdrant

PER QUESTION
  Streamlit ─► TurnRunner (mask NRIC, card and account numbers) ─► LangGraph graph: traditional or agentic
                                                   │ both use:
                     search engine: exact paragraph lookup + dense + BM25 ─► RRF ─► Cohere rerank
                     generator (DeepSeek) writes statements citing evidence labels E1, E2…
                     verifier (code) checks every citation, quote, MUST vs G, cross-reference, date
             ─► each step streamed live ─► Postgres: conversation memory + audit log
```

Design principle: **the LLM for judgment, code for facts.** The LLM plans
(turning "my money was stolen after I clicked a link" into "unauthorised
e-banking transaction"), reviews and writes; code parses the PDFs, does the
retrieval maths, knows which rule applies to which product and from when,
checks citations, masks PII and enforces the limits (at most 2 review rounds, 3
searches per plan, 5 LLM calls and 6 searches per question). The model never
types a citation: it cites `E3`, and code turns that into "Credit Card and
Credit Card-i Policy Document, para 13.3 (S), p. 8".
Details: [docs/architecture.md](docs/architecture.md).

**The answer has two layers** (PROJECT_PLAN §14.4): what the customer reads
(a verdict chip such as *Possibly* and the direct answer, then cards for "Your
bank must" / "What you can do now" / "Your bank should or may", each point with
a citation chip, "Good to know" folded, and up to two suggested
questions), and the proof in one dropdown (the exact policy wording of each
cited passage with a link to its PDF page, the agent's steps, the cost).

## Tech stack

| Part | Choice |
|---|---|
| PDF parsing | Docling (offline only) |
| Embeddings | Gemini `gemini-embedding-001`, 768 dimensions |
| Vector store | Qdrant: dense + BM25 sparse vectors, payload filters |
| Reranker | Cohere `rerank-v4.0-pro` |
| LLMs | DeepSeek `deepseek-flash` (planner, reviewer, generator; paid, thinking off), with Gemini Flash-Lite as each role's fallback; the judge is Gemini `3.1-flash-lite`, a different model family from the generator |
| Agent | LangGraph `StateGraph` (LangChain chat models, structured output into Pydantic) |
| Memory + audit | Postgres: LangGraph `PostgresSaver` + our own tables (Alembic) |
| API / UI | FastAPI with Server-Sent Events / Streamlit |
| Tracing (optional) | LangSmith |

## Run it

**Docker (the whole stack):** needs Docker Compose 2.24+ and a `.env` with
`DEEPSEEK_API_KEY`, `GEMINI_API_KEY` (embeddings, fallback, judge) and
`COHERE_API_KEY` (see `.env.example`). Without a DeepSeek key every role runs on
its Gemini fallback.

```bash
docker compose up --build
```

The UI is at http://localhost:8501 and the API at http://localhost:8000/docs. The
index is rebuilt from the committed chunks and embedding cache, with **0** Gemini
calls.

**Local development** (Windows PowerShell; on macOS/Linux activate with
`source .venv/bin/activate`):

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
docker compose up -d db qdrant
alembic upgrade head
# unpack the committed chunks and embedding cache (Docker does this by itself)
python -c "import gzip,shutil;[shutil.copyfileobj(gzip.open(p+'.gz','rb'),open(p,'wb')) for p in ('app/data/processed/chunks.jsonl','app/data/interim/embeddings/gemini-embedding-001-768.jsonl')]"
python -m app.ingestion.indexer --require-cached
uvicorn app.main:app --port 8000
```

and in a second terminal: `streamlit run ui/app.py`.

**Ask from the command line:**

```bash
python -m scripts.ask "I paid my credit card bill two days late and got a late fee. Is that allowed?" --mode agentic --steps
```

**Tests and evaluation:**

```bash
pytest -q                                 # 382 tests, no API keys needed (a scripted fake LLM)
python -m evals.run --full --estimate     # the calls a full evaluation would make
python -m evals.run --full                # the golden set, both modes, judged
```

**Public deployment** (Streamlit Community Cloud + Qdrant Cloud + Neon):
[docs/DEPLOY.md](docs/DEPLOY.md), including updating the live link from v1 to v2.

## Repository layout

| Folder | What |
|---|---|
| `app/data/ingest_manifest.yaml` | the corpus: each document's pages, effective dates, product-specific paragraphs |
| `app/ingestion/` | offline: PDFs → chunks → Qdrant |
| `app/services/` | the search engine (hybrid retrieval, rerank, selection) |
| `app/llm/` | the one LLM adapter: rate limits, cache, retries, fallback |
| `app/agent/` | both graphs, the planner, tools, reviewer, generator, verifier, prompts |
| `app/api/`, `app/db/`, `migrations/` | FastAPI, the turn runner, Postgres |
| `app/core/` | settings, the documents list, PII masking, retries, logging |
| `ui/` | Streamlit |
| `evals/` | golden set, metrics, LLM judge, reports (`evals/results/`) |
| `tests/` | pytest |

## Known limits

- **It explains BNM's rules, not your bank's contract.** It can't say whether
  your bank broke a rule, only what the rule requires and how to complain; and
  it has no bank's actual rates or fees.
- **Two referenced documents are not in the corpus yet:** the circular on Fair
  Debt Collection Practices (Credit Card PD 31.1 points to it) and the
  Guidelines on Imposition of Fees and Charges (Personal Financing PD 11.9), so
  debt-collector and general-fee questions get partial answers. Product
  Transparency and Disclosure (102 pages, half sample forms) is also left out.
- **English only.** Malay questions still retrieve by meaning, but keyword
  search won't match them, so they retrieve less well.
- **The golden set was written by the build agent and has not yet been checked
  by a person** against the PDFs; every report prints the review count.
- **Example boxes** ("Good practice" in FTFC and the Reference Rate Framework)
  are stored under the paragraph they illustrate; the app treats them as
  examples when it reads them, never as a MUST.
- Not legal or financial advice.
