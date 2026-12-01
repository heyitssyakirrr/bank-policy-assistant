# A plain-English guide to the six policy documents

The assistant answers only from six Bank Negara Malaysia (BNM) policy
documents that set what banks must do for their customers. You don't need to
read their 168 pages to use it or to judge its answers: this guide says what
each one is about, the words the answers use, and questions to try, each with
what a correct answer says and where to check it. The same questions are on
the app's **Guide** page (`ui/guide_content.py`), each with an
**Ask** button.

(v1 of this project answered compliance staff from the e-KYC and AML/CFT
documents; it is frozen in the git tag `v1-submitted`.)

## How these documents work

- **BNM** issues them; inside the documents BNM calls itself **"the Bank"**.
  Your bank is a "financial service provider" (**FSP**), "financial
  institution" (**FI**) or "issuer".
- Every numbered paragraph is marked:
  - **S (Standard)** = an obligation (*shall* or *must*). The assistant shows
    these under **Your bank must**.
  - **G (Guidance)** = encouraged, not required (*may* or *should*). Shown
    under **Your bank should or may**.
  - Steps the documents give *you* (report, complain, go to the ombudsman)
    are shown under **What you can do now**.
- Some rules start later than the document. The assistant dates them ("From
  1 January 2027, ...") and the app shows a badge.
- Some Credit Card rules apply only to conventional cards or only to Islamic
  cards (credit card-i); the app shows which.
- BNM's rules don't contain any bank's actual rates or fees: for those, see
  your bank's product disclosure sheet.

## The six documents at a glance

| Document | Issued | Pages | What a customer can ask it about |
|---|---|---|---|
| **Credit Card and Credit Card-i** | 19 Dec 2025 | 52 | who can get a card (age 21, RM24,000 a year), the minimum payment, the 4-day grace period, late charges, the interest-free period, unsolicited cards and limit increases, telemarketing (no calls 9 pm–9 am), disputed and unauthorised transactions, closing a card, supplementary cards |
| **Personal Financing** | 30 Sep 2025 | 15 | maximum tenure (10 years), "pre-approved" offers, BNPL affordability checks and late fees, reminders; from 1 Jan 2027: the flat-rate ban, top-ups on home loans, the financial education module |
| **Reference Rate Framework** | 27 Mar 2026 | 21 | the SBR and OPR, how fast instalments change and the notice you get, older BR/BLR loans, children's savings rates |
| **Fair Treatment for Victims of Unauthorised e-Banking Transactions** | 28 Jun 2024 | 11 | what to do after a scam, when the bank can't make you pay, the investigation, provisional credit |
| **Complaints Handling** | 28 Mar 2025 | 15 | acknowledgement by the next working day, decisions in 5 or 20 working days, updates, the written decision, FMOS |
| **Fair Treatment of Financial Consumers (FTFC)** | 27 Mar 2024 | 54 | unfair contract terms, clear information, pressure selling, suitable advice, insurance claim rejections, vulnerable customers |

## Words you'll meet

| Term | Meaning |
|---|---|
| **OPR** | Overnight Policy Rate: BNM's main interest rate |
| **SBR** | Standardised Base Rate: the reference rate for floating loans since August 2022, moving with the OPR |
| **BR / BLR** | Base Rate / Base Lending Rate: the reference rates of floating loans from before August 2022 |
| **Spread** | what your bank adds on top of the SBR; it can only rise if your own credit risk changes |
| **BNPL** | Buy Now Pay Later |
| **Provisional credit** | money the bank credits you while it investigates a disputed transaction |
| **FMOS** | Financial Markets Ombudsman Service: free dispute resolution once the bank has decided (FTFC still uses its old name, Ombudsman for Financial Services) |
| **Credit card-i** | an Islamic credit card: profit or a fee instead of interest |
| **ABC** | Automatic Balance Conversion: a card balance turned into a 3-year loan for cardholders in difficulty |

## Questions to try, and what a correct answer says

### Scams

- **I clicked a link in an SMS and RM3,000 left my account. The bank says it's my fault. Can they refuse to pay me back?**
  MUST: the bank can't hold you responsible unless it proves you acted fraudulently, refused to cooperate, or broke the security duties it told you about (e.g. sharing your passcode); and you can't be made to bear the whole loss if the bank could have stopped it. *Check: e-Banking Fraud PD 9.5, 9.6, 9.7 (S).*
- **It's been three weeks since I reported a fraudulent transfer. Do I get anything while I wait?**
  MUST: after 14 working days the bank must offer provisional credit, up to the disputed amount or RM5,000 per case, whichever is lower, with no interest or fees; and keep you updated. *Check: e-Banking Fraud PD 11.1, 10.1 (S).*
- **Someone got into my online banking last night. What do I do, and what must the bank do?**
  MUST: the bank acknowledges your report and tells you within 3 working days what it needs. YOU CAN: make a police report, which the bank must advise you to do. *Check: e-Banking Fraud PD 9.2, 9.3 (S).*

### Credit cards

- **I paid my credit card bill two days late and got a late fee. Is that allowed?**
  MUST: you get a grace period of at least 4 calendar days after the due date; the late charge is the lower of 1% of the outstanding balance or RM100. *Check: Credit Card PD 13.3, 20.2 (S).*
- **A credit card I never applied for arrived. Will they charge me an annual fee if I ignore it?**
  MUST: the card can't be activated until you accept it, you aren't liable for any fees before that, and you don't need to go through a cancellation procedure. *Check: Credit Card PD 30.2 (S).*
- **I earn RM2,000 a month and I'm 22. Can I get a credit card, and how many?**
  MUST: you need to be at least 21 and earn at least RM24,000 a year; earning RM36,000 a year or less, you can hold cards from at most 2 issuers, with a limit of up to 2 times your monthly income per issuer. *Check: Credit Card PD 11.1, 11.2 (S).*
- **I have an Islamic credit card. Is the late payment charge different?**
  MUST: the same cap (the lower of 1% or RM100, minimum at most RM10); for credit card-i, any charge above the actual cost goes to a gharamah account. *Check: Credit Card PD 20.4 (S), 20.2 (S).*

### Loans and rates

- **BNM raised the OPR and my home loan instalment is going up. How soon, and must they tell me?**
  MUST: the SBR moves by the same amount within 7 working days; your instalment is revised within 60 calendar days (30 from 2 January 2028); you get the new amount at least 7 calendar days before. *Check: Reference Rate Framework 9.6, 9.13, 9.14, 9.15 (S).*
- **My personal loan uses a flat rate. Is that being banned?**
  MUST: yes, from 1 January 2027 a lender can't offer personal financing with interest computed on a flat rate or the Rule of 78. *Check: Personal Financing PD 10.11 (S), effective 1 January 2027.*
- **I missed my BNPL payment by a day. How much can they charge, and should they have reminded me?**
  MUST: the late charge may only cover the actual cost of recovery, with no minimum charge; and a reminder must come at least 3 calendar days before the due date. *Check: Personal Financing PD 11.11, 11.16 (S).*

### Complaints and fairness

- **I complained two weeks ago and heard nothing. How long can the bank take?**
  MUST: a written acknowledgement by the next working day; a decision within 5 working days for a simple case, or 20 for a complex one. *Check: Complaints Handling PD 11.3, 11.5, 11.6 (S).*
- **The bank rejected my complaint. Is there anyone else I can go to?**
  MUST: the bank must give its final decision in writing and refer you to the Financial Markets Ombudsman Service (FMOS) if your complaint is within FMOS's scope. *Check: Complaints Handling PD 12.2, 12.3 (S).*
- **My insurer rejected my hospital claim with a one-line letter. Don't they have to explain?**
  MUST: yes, a clear explanation of the reasons, including the policy terms or exclusions the decision rests on. *Check: FTFC PD 15.7 (S).*

### What the agent adds (asked in Agentic mode)

- **My BNPL provider charged me a late fee I think is too high, and ignored my complaint for a month. What can I do?**
  One search per part: the BNPL rules and the complaint rules, then FMOS.
- **What does paragraph 9.1 say?**
  9.1 exists in every document: the agent asks which one.
- **What's the current home loan interest rate at Maybank?**
  A bank's live rates aren't in BNM's rules: the agent says so before searching.

## How to read an answer

A chip such as **Possibly** and one sentence answer your question directly.
**Your bank must** lists the bank's obligations; **What you can do now** the
steps open to you; **Your bank should or may** guidance; **Good to know**
background. A small chip such as *9.6* is the paragraph behind a point: hover
for the full reference, click to open the PDF. A badge such as *From 1 January
2027* means the rule isn't in force yet. **Sources and how it was answered**
shows each cited passage and the agent's steps. *Citations verified*
means code checked that every statement's quote is in the passage it cites,
that no MUST rests only on guidance, and that a rule not yet in force is
dated. It doesn't check that the answer is complete. Not legal or financial
advice.
