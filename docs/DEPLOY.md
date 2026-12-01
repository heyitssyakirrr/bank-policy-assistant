# Deploying the demo to Streamlit Community Cloud

> **Updating the live app from v1 to v2 (the customer edition)?** Skip to
> [Updating v1 to v2 on the same link](#updating-v1-to-v2-on-the-same-link).

The public link runs the UI and the agent in one Streamlit process
(`UI_BACKEND=local`), with the index in **Qdrant Cloud** and the conversation
memory and audit log in **Neon** (Postgres). Locally and in Docker the UI still
calls the FastAPI service (`UI_BACKEND=api`). Why: PROJECT_PLAN.md §5.7
"Public deployment".

```
Browser ──► Streamlit Cloud: ui/app.py ──► TurnRunner ──► agentic / traditional graph
                                              ├─► Qdrant Cloud   (676 passages, collection customer_chunks)
                                              ├─► DeepSeek, Gemini, Cohere (your keys, from Secrets)
                                              └─► Neon Postgres  (memory + audit log)
```

Never paste a key into a chat, an issue or a committed file. Keys live only in
your local `.env` and in Streamlit's **Secrets** page.

## 1. Create the accounts (free)

1. **Qdrant Cloud** (cloud.qdrant.io): create a free cluster, then copy its
   **URL** (`https://….cloud.qdrant.io:6333`) and create an **API key**.
2. **Neon** (neon.tech): create a project (region: Singapore if offered).
   Copy the connection string with **connection pooling turned off** (the
   direct connection: LangGraph's checkpointer runs DDL that a pooler can
   refuse). Change its start from `postgresql://` to
   `postgresql+psycopg://` and keep `?sslmode=require` at the end.
3. **Streamlit Community Cloud** (share.streamlit.io): sign in with GitHub.

## 2. Copy the index into Qdrant Cloud (0 Gemini calls)

In PowerShell, in the project folder with the venv active. The variables
apply to this terminal only and override `.env`:

```powershell
$env:QDRANT_URL = "https://<your-cluster>.cloud.qdrant.io:6333"
$env:QDRANT_API_KEY = "<your Qdrant API key>"
python -m app.ingestion.indexer --require-cached
```

It reads `app/data/processed/chunks.jsonl` and the embedding cache, and
refuses to call Gemini (`--require-cached`). Expect `upserted: 676` and
`points in 'customer_chunks': 676`. Close the terminal afterwards so the
cloud address isn't used by accident.

The Neon tables are created by the app itself on its first start
(`alembic upgrade head`, then LangGraph's own checkpoint tables).

## 3. Push the branch

```powershell
git push -u origin feat/agentic-rag
```

## 4. Create the app

On share.streamlit.io: **Create app** → deploy from a GitHub repository:

| Field | Value |
|---|---|
| Repository | your repo |
| Branch | `feat/agentic-rag` |
| Main file path | `ui/app.py` |
| App URL | e.g. `bnm-policy-assistant` |
| Advanced settings → Python | 3.12 |
| Advanced settings → Secrets | the block below, with your values |

```toml
DEEPSEEK_API_KEY = "<your DeepSeek key>"
GEMINI_API_KEY = "<your Gemini key>"
COHERE_API_KEY = "<your Cohere key>"
QDRANT_URL = "https://<your-cluster>.cloud.qdrant.io:6333"
QDRANT_API_KEY = "<your Qdrant API key>"
DATABASE_URL = "postgresql+psycopg://<user>:<password>@<host>.neon.tech/<db>?sslmode=require"
UI_BACKEND = "local"
LIVE_RESPONSE_CACHE = "true"
DAILY_QUESTION_LIMIT = "80"
QUESTIONS_PER_SESSION = "20"
```

Streamlit passes top-level secrets to the app as environment variables, and
`app/core/config.py` reads them like `.env`.

**The limits:** an agentic question costs about 3 calls of
`deepseek-flash` (planner and reviews) and 1–2 more (the generator): DeepSeek
is paid per token and has no daily cap, so the limit now protects your bill
rather than a quota (an agentic question is about 5,000 tokens, a fraction of
a cent). Gemini is only the fallback, the judge and the embeddings (free tier,
500 calls a day per model). Raise `DAILY_QUESTION_LIMIT` if you want more
visitors per day. A question asked before is answered from the cache
for free, though it still counts towards both limits.
The per-visitor limit counts questions in one browser session: a reload
starts a new session. The daily limit resets at midnight Pacific time, when
Gemini's quota does (3 pm Malaysia time, 4 pm from 1 November).

## 5. Check the live app

The first start takes a few minutes (installing, then building the stack).
Then, on the live link:

1. The bottom of the sidebar says **Ready**; hovering its ⓘ shows **676 passages indexed**.
2. Ask "I paid my credit card bill two days late and got a late fee. Is that
   allowed?" in agentic mode: the answer has **Your bank must** statements
   citing Credit Card PD 13.3 (the 4-day grace period) and 20.2 (the cap).
3. Ask "My personal loan uses a flat rate. Is that being banned?": the
   statement starts "From 1 January 2027" and shows the date badge.
4. Click a citation chip such as **13.3**, or open **Sources and how it was
   answered → Open in the PDF**: the PDF opens at the page.
5. Ask a follow-up ("What if it's an Islamic card?") in the same
   conversation.
6. **Compare modes** with "What does para 9.1 say?": agentic asks which
   document, traditional answers.

If something fails, open **Manage app → Logs** on Streamlit Cloud.

## 6. Before sending the link

- Open it yourself shortly before sending: an app idle for several days is
  put to sleep and shows a wake-up button.
- Send two links: the app and the GitHub repository.

## Updating v1 to v2 on the same link

The live app deploys from `feat/agentic-rag`. v2 is built on
`feat/customer-edition` and merged into `feat/agentic-rag` once its tests and
evaluation pass; pushing that branch redeploys the same URL. v1 stays
available as the git tag `v1-submitted`, and its collection `policy_chunks`
stays in Qdrant Cloud untouched (v2 reads `customer_chunks`).

1. **Copy the v2 index into Qdrant Cloud** (0 Gemini calls: every vector is
   in the local embedding cache). In a new PowerShell terminal with the venv
   active:

   ```powershell
   $env:QDRANT_URL = "https://<your-cluster>.cloud.qdrant.io:6333"
   $env:QDRANT_API_KEY = "<your Qdrant API key>"
   $env:QDRANT_COLLECTION = "customer_chunks"
   python -m app.ingestion.indexer --require-cached
   ```

   Expect `points in 'customer_chunks': 676`. Never add `--recreate`, and
   never point it at `policy_chunks`.
2. **Secrets:** nothing to add. `customer_chunks` is the default collection in
   `app/core/config.py`. If your Secrets set `QDRANT_COLLECTION`, change it to
   `customer_chunks`.
3. **Push** `feat/agentic-rag` after the merge (`git push origin feat/agentic-rag`).
   Streamlit Cloud redeploys within a few minutes; the new PDFs are copied
   to `ui/static/` on the first start.
4. **Check** the live app with section 5 above.
5. **Rollback** if needed: the v1 code is the tag `v1-submitted`; reset the
   app's branch to it (or push the tag's commit to a branch) and set
   `QDRANT_COLLECTION = "policy_chunks"` in Secrets.
