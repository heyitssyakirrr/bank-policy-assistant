# Demo script (v2, the customer edition)

About 10 minutes, on the live app (https://bnm-policy-assistant.streamlit.app/).
Each step names what to click, what to say, and what the audience should see.
The answers quoted below are from real runs on 16 Nov; a new run can word them
differently (the generator isn't deterministic), but the structure is the same.
v1's script (compliance staff, e-KYC/AML) is in git at the tag `v1-submitted`.

**Before starting (15 minutes early):**
1. **Check the link serves v2:** the Ask page title says *Your bank and your
   rights*. It does only after HANDOFF A8 step 6 (index copy, merge, push).
2. Open the link: an app idle for days shows a wake-up button and takes a
   minute to start.
3. Check the bottom of the sidebar says *Ready* (hover the ⓘ: *676 passages indexed*), and the toggle in the
   top bar is on **Agentic**.
4. **Warm up:** ask each demo question once (steps 2–6). The response cache
   (`LIVE_RESPONSE_CACHE`) then replays them in about a second if a model is
   slow during the demo. The cache is lost when the app restarts, so do this
   on the day.
5. **Reload the page after warming up.** Each browser session may ask 20
   questions (a Compare counts as 2), and replays count too; a new session
   starts a new allowance. The warm-up also uses about 15 of the app's 80
   questions a day (all visitors together).

A warmed question replays in about a second, so the step timeline won't fill
while you talk: say what it shows, and that the live run took about 9 s.

## 1. The problem (30 s, the Ask page)
*"Something goes wrong with your bank: money leaves your account after a scam
SMS, your instalment goes up, a card you never asked for arrives. Bank Negara
Malaysia's rules say what the bank must do, but they sit in six long documents
written for banks. The assistant reads your situation and answers in plain
words, citing the paragraph for every point, and says when the rules don't
cover it."*

Point at the six topic tiles under *What happened?*: click one and its example
questions appear underneath; clicking a question asks it.

## 2. A scam victim: why an agent (3 min, Ask)
Click the example **"Money left my account after I clicked a link in an SMS.
Will my bank refund me?"**

Read the step timeline (each step label is one part of the agent):
- **Plan** (the planner, one LLM call): *"Split into 3 searches"*;
- **Search** ×3 (the search **tool**, in parallel, 8 passages each). Point at
  the search lines: the customer said "money left my account"; the planner
  searched in the document's own words, *"customer not liable for losses from
  unauthorised e-banking transaction"*, plus the investigation and
  provisional credit, and the fraud hotline;
- **Review** (the reviewer, one LLM call): *"9 relevant passages, enough to
  answer"*;
- **Write** (the generator), then **Verify** (the verifier, plain code). In
  the real run it said *"Verification found 1 problem(s): regenerating"*: the
  generator had quoted "FI shall not solely rely…" but the passage says "FI**s**
  shall…". Code caught the changed word and the generator rewrote once. Then
  **Citations verified**.

Show the answer:
- the **Possibly** chip, *Citations verified*, and one sentence: "your bank
  can't hold you responsible … unless it can prove you acted fraudulently,
  refused to cooperate, or breached your security duties…";
- the **Your bank must** card (e-Banking Fraud 9.6, 9.5, 9.9, 9.7) and the
  **What you can do now** card (9.3: report at once, the police report); hover
  a chip such as *9.6* for the full reference, click it to open the PDF page;
- **Good to know** (folded: a payment you willingly approved yourself is
  excluded, given as a condition, not assumed);
- open **Sources and how it was answered**: the policy wording and the steps;
- the two **suggested questions** under the answer: click one, and it is asked
  in the same conversation. The sidebar now lists this chat by its short title.

Say: *"Every point cites a passage by its label; code checked the quote is
really in it. The answer leads with the customer's protection and ends with
what to do now. Both came from the evaluation: the reviewer used to drop the
next-step passages, and once the generator assumed the customer had approved
the payment."*

## 3. A rule that starts later (1 min, Ask)
**New chat**, then: *"My personal loan from a credit company charges
interest on a flat rate. I heard flat-rate loans are being banned. Is that
true?"*

Show: "Yes, from 1 January 2027 …" and the orange **From 1 January 2027**
badge (Personal Financing 10.11). Say: *"The date isn't the model's memory:
ingestion stored each paragraph's effective date from the document's own
effective-date clause, and code adds the badge. If the summary leaves the date
out, the verifier adds it."*

## 4. A follow-up and an Islamic card (1 min, Ask)
**New chat**, then:
1. *"How much late payment charge can my credit card issuer charge me?"*
2. *"What if it's an Islamic card?"*

Show the **Islamic credit cards (credit card-i) only** badge (Credit Card
20.4). Say: *"The conversation is saved in Postgres, and the planner rewrote
the follow-up into a full question. Which paragraphs apply only to Islamic
cards comes from the document's own paragraph 2.1, stored on each passage at
ingestion."*

## 5. Refusal and ambiguity (1 min, Compare modes)
1. **"What is Maybank's credit card interest rate?"** → agentic declines before
   any search (1 call). Traditional searches first, then says BNM's rules don't
   give a bank's rate and lists related rules: an accepted limit, because it
   has no planner.
2. **"What does para 9.1 say?"** → agentic asks which document (9.1 exists in
   five of the six); traditional lists every 9.1.

Point at the table underneath: *"Same search engine, same generator, same
verifier. The difference is who decides the steps, and it costs about 2.7×
the LLM calls (2.84 vs 1.04)."*

## 6. Privacy and audit (30 s, Ask)
Ask *"My IC is 900101-14-5678. Someone used my credit card online, what do I
do?"* → *"Masked before processing: NRIC"* (the MyKad number). Say: *"The
number never reaches the model, the logs or the database. Every answer and
every step is stored in audit tables that can't be edited or deleted."*

## 7. How we know it works (2 min, Evaluation)
Open the **Evaluation** page. The **Run** box opens on the final run,
`20261116-1136-full`:
- 50 customer questions in 7 categories, written the way customers ask:
  agentic 100% right outcome vs 86%, 91% vs 89% of gold paragraphs cited, 98%
  vs 99% of statements supported by their citation (judged by a second LLM
  from a different model family);
- **time:** switch the Run box to `20261116-1014-full`: median about 8 s vs
  3 s. (The final run replayed most agentic calls from the cache, so its
  times aren't real.)
- **the retrieval chart** plots MRR@5 (1 ÷ the position of the first right
  paragraph). Read the table below it for Hit@5 (was a right paragraph in the
  first 5?): keyword search alone 44%, meaning search 97%, merging the two
  74%, and the reranker restores 97%. Why keep keyword search: exact
  paragraph numbers like 13.3, which meaning search misses;
- **the honest part:** traditional mode answers 5 of 6 out-of-scope questions
  instead of declining; Claude Code wrote the golden set and Syakir has
  spot-checked 10 of the 50; the second judge was overloaded on most runs,
  so only 2 answers were ever cross-checked (both agreed): too few to
  measure agreement.

Mention the 382 automated tests: a scripted fake LLM runs every path through
the graphs without any API key.

## Likely questions, with short answers

| Question | Answer | Where |
|---|---|---|
| Why LangGraph? | Each step (planner, search, reviewer, generator, verifier) is a function on one shared record of the question. After the planner and the reviewer, a small function reads the model's decision and picks the next step. Independent searches run at the same time; the conversation is saved in Postgres so follow-ups work; each finished step is sent to the browser as it happens. | `app/agent/graph.py` |
| Why not ReAct? | ReAct lets the model call tools in a free loop until it decides to stop. A bank needs predictable, auditable behaviour: here the model decides at fixed points, and code enforces every limit (2 review rounds, 5 LLM calls, 6 searches, 60 s). | `app/agent/budget.py`, `routing.py` |
| How are citations verified? | The model cites labels (E1…); code runs 10 checks, e.g. the label exists, the quote is in that passage, a MUST doesn't rest only on guidance, a "you can complain" step cites a complaints passage. | `app/agent/verification.py` |
| Who wrote the golden set? | Claude Code, after reading the six documents; every gold paragraph was re-read against its question, and Syakir spot-checked 10 against the PDFs. It's 50 questions: read the results as direction, not proof. | `evals/golden_review.yaml` |
| What did the evaluation change? | Five full runs (one on 28 Oct, four on 16 Nov): a verifier check against tacked-on complaint lines, next steps the reviewer had dropped, 8 passages per search instead of 5, answers that talk to the customer instead of about "passages", and a rule against assuming facts. | PROJECT_PLAN §14.7 |
| What does a question cost? | About 8,500 tokens agentic, 4,000 traditional: a fraction of a cent on DeepSeek. | Evaluation page |
| Which models? | DeepSeek (`deepseek-flash`) plans, reviews and writes; Gemini Flash-Lite is the fallback and the judge; Gemini embeddings; Cohere rerank. | `app/core/config.py` |
| What fails today? | Traditional mode rarely declines; some neighbouring paragraphs are still missed (Reference Rate Framework 9.6, 9.12); two documents the card rules refer to aren't included (debt collection, fees and charges); English only. | [README](../README.md) |

## If something goes wrong
- **Slow, or "high demand" errors:** a model is overloaded; the app falls back
  to the other provider's model and skips the overloaded one for 2 minutes.
  Warmed questions replay from the cache. Otherwise open an earlier answer
  from **Recents** in the sidebar (it is read back from the
  database, no model call), or show `docs/screenshots/`.
- **"You have used this demo's questions":** the 20-per-session allowance is
  used up; reload the page.
- **Daily limit reached:** the app's own limit of 80 questions a day, all
  visitors together, which caps the DeepSeek bill. It resets at 4 pm
  Malaysia time (3 pm during US daylight saving, March to November).
- **"Reranker failed, using fused order"** (Streamlit: Manage app → Logs):
  Cohere's trial key allows 10 calls a minute. The answer still comes, but
  noticeably worse: without the reranker a right paragraph is in the first 5
  for 74% of questions instead of 97%.
