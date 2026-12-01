"""What the Guide page and the Ask page say about what customers can ask.

Every expected answer was checked against the paragraph it cites
(app/data/processed/chunks.jsonl); most come from the golden set
(evals/golden_set.yaml). docs/policy_guide.md lists the same questions, and
a test keeps the two in step.
"""

from __future__ import annotations

from typing import NamedTuple


class GuideQuestion(NamedTuple):
    question: str
    expected: str  # what a correct answer says
    check: str  # the paragraphs to read


class Tint(NamedTuple):
    """A topic's colour: a soft fill and the ink on it, for each theme (ramp stops 50/600 and 800/100)."""

    light_fill: str
    light_ink: str
    dark_fill: str
    dark_ink: str


class Topic(NamedTuple):
    label: str  # the tile on the Ask page: short enough not to wrap
    icon: str
    tint: Tint
    scope: str  # the full list on the Guide page
    questions: list[str]  # the Ask page's examples, in a customer's words


class QuestionSet(NamedTuple):
    questions: list[GuideQuestion]
    agentic_only: bool = False  # these show what the agent adds: asked in agentic mode


# What customers ask about, in their words: six topics, which map onto the six
# documents only loosely (complaints are in FTFC, Complaints Handling and Credit
# Card 33), so they are written here rather than taken from the manifest's summaries.
TOPICS = {
    "Scams and fraud": Topic(
        "Scams",
        ":material/gpp_maybe:",
        Tint("#FAECE7", "#993C1D", "#712B13", "#F5C4B3"),
        "What to do when money leaves your account, when the bank can't make you pay, how the investigation "
        "works, and provisional credit while you wait.",
        [
            "Money left my account after I clicked a link in an SMS. Will my bank refund me?",
            "It's been three weeks since I reported a fraudulent transfer. Do I get anything while I wait?",
            "Someone got into my online banking last night. What do I do, and what must the bank do?",
        ],
    ),
    "Credit cards": Topic(
        "Credit cards",
        ":material/credit_card:",
        Tint("#E6F1FB", "#185FA5", "#0C447C", "#B5D4F4"),
        "Who can get a card, the minimum payment, late charges, the interest-free period, cards and limit "
        "increases you never asked for, telemarketing, disputed charges, closing a card. Islamic cards too.",
        [
            "A credit card I never applied for arrived. Will I be charged a fee if I ignore it?",
            "I earn RM2,500 a month. Can I get a credit card, and is there a limit on how many?",
            "How much late payment charge can my credit card issuer charge me?",
        ],
    ),
    "Personal loans and BNPL": Topic(
        "Loans, BNPL",
        ":material/payments:",
        Tint("#E1F5EE", "#0F6E56", "#085041", "#9FE1CB"),
        "Maximum tenure, 'pre-approved' offers, Buy Now Pay Later checks, late fees and reminders, and the "
        "flat-rate ban and other rules that start on 1 January 2027.",
        [
            "My personal loan charges interest on a flat rate. I heard that's being banned. Is it true?",
            "My BNPL payment was one day late and they charged me a fee. Can they?",
            "I got an SMS saying my personal loan is pre-approved. Is that allowed?",
        ],
    ),
    "Floating loan rates": Topic(
        "Loan rates",
        ":material/trending_up:",
        Tint("#FAEEDA", "#854F0B", "#633806", "#FAC775"),
        "How your floating rate follows the Standardised Base Rate (SBR) and BNM's OPR, how fast your "
        "instalment changes, the notice you get, older BR/BLR loans, children's savings rates.",
        [
            "My home loan instalment went up after the OPR rose. How fast can the bank do that, and must it tell me?",
            "My bank raised the rate on my home loan though the OPR didn't change. Can it do that?",
            "My housing loan from 2018 is priced on BLR. Does the new SBR apply to me?",
        ],
    ),
    "Complaints": Topic(
        "Complaints",
        ":material/forum:",
        Tint("#EEEDFE", "#534AB7", "#3C3489", "#CECBF6"),
        "How to complain, the bank's reply times (next working day, 5 or 20 working days), updates, the "
        "written decision, and the Financial Markets Ombudsman Service (FMOS).",
        [
            "I complained to my bank two weeks ago and heard nothing. What should happen, and where can I go next?",
            "My bank rejected my complaint. Can I take it further?",
        ],
    ),
    "Fair treatment": Topic(
        "Fair treatment",
        ":material/balance:",
        Tint("#FBEAF0", "#993556", "#72243E", "#F4C0D1"),
        "Unfair contract terms, pressure selling, suitable advice, insurance claim rejections, and extra care "
        "for vulnerable customers such as the elderly.",
        [
            "My loan agreement says the bank can change any term at its own discretion. Is that fair?",
            "A bank officer persuaded my 75-year-old father to buy a complicated product. Doesn't the bank have "
            "to take extra care?",
        ],
    ),
}

QUESTIONS: dict[str, QuestionSet] = {
    "Scams": QuestionSet(
        [
            GuideQuestion(
                "I clicked a link in an SMS and RM3,000 left my account. The bank says it's my fault. Can they "
                "refuse to pay me back?",
                "MUST: the bank can't hold you responsible unless it proves you acted fraudulently, refused to "
                "cooperate, or broke the security duties it told you about (e.g. sharing your passcode); and "
                "you can't be made to bear the whole loss if the bank could have stopped it.",
                "e-Banking Fraud PD 9.5, 9.6, 9.7 (S)",
            ),
            GuideQuestion(
                "It's been three weeks since I reported a fraudulent transfer. Do I get anything while I wait?",
                "MUST: after 14 working days the bank must offer provisional credit, up to the disputed amount or "
                "RM5,000 per case, whichever is lower, with no interest or fees; and keep you updated.",
                "e-Banking Fraud PD 11.1, 10.1 (S)",
            ),
            GuideQuestion(
                "Someone got into my online banking last night. What do I do, and what must the bank do?",
                "MUST: the bank acknowledges your report and tells you within 3 working days what it needs. "
                "YOU CAN: make a police report, which the bank must advise you to do.",
                "e-Banking Fraud PD 9.2, 9.3 (S)",
            ),
        ]
    ),
    "Credit cards": QuestionSet(
        [
            GuideQuestion(
                "I paid my credit card bill two days late and got a late fee. Is that allowed?",
                "MUST: you get a grace period of at least 4 calendar days after the due date; the late charge is "
                "the lower of 1% of the outstanding balance or RM100.",
                "Credit Card PD 13.3, 20.2 (S)",
            ),
            GuideQuestion(
                "A credit card I never applied for arrived. Will they charge me an annual fee if I ignore it?",
                "MUST: the card can't be activated until you accept it, you aren't liable for any fees before "
                "that, and you don't need to go through a cancellation procedure.",
                "Credit Card PD 30.2 (S)",
            ),
            GuideQuestion(
                "I earn RM2,000 a month and I'm 22. Can I get a credit card, and how many?",
                "MUST: you need to be at least 21 and earn at least RM24,000 a year; earning RM36,000 a year or "
                "less, you can hold cards from at most 2 issuers, with a limit of up to 2 times your monthly "
                "income per issuer.",
                "Credit Card PD 11.1, 11.2 (S)",
            ),
            GuideQuestion(
                "I have an Islamic credit card. Is the late payment charge different?",
                "MUST: the same cap (the lower of 1% or RM100, minimum at most RM10); for credit card-i, any "
                "charge above the actual cost goes to a gharamah account.",
                "Credit Card PD 20.4 (S), 20.2 (S)",
            ),
        ]
    ),
    "Loans and rates": QuestionSet(
        [
            GuideQuestion(
                "BNM raised the OPR and my home loan instalment is going up. How soon, and must they tell me?",
                "MUST: the SBR moves by the same amount within 7 working days; your instalment is revised within "
                "60 calendar days (30 from 2 January 2028); you get the new amount at least 7 calendar days before.",
                "Reference Rate Framework 9.6, 9.13, 9.14, 9.15 (S)",
            ),
            GuideQuestion(
                "My personal loan uses a flat rate. Is that being banned?",
                "MUST: yes, from 1 January 2027 a lender can't offer personal financing with interest computed "
                "on a flat rate or the Rule of 78.",
                "Personal Financing PD 10.11 (S), effective 1 January 2027",
            ),
            GuideQuestion(
                "I missed my BNPL payment by a day. How much can they charge, and should they have reminded me?",
                "MUST: the late charge may only cover the actual cost of recovery, with no minimum charge; and "
                "a reminder must come at least 3 calendar days before the due date.",
                "Personal Financing PD 11.11, 11.16 (S)",
            ),
        ]
    ),
    "Complaints and fairness": QuestionSet(
        [
            GuideQuestion(
                "I complained two weeks ago and heard nothing. How long can the bank take?",
                "MUST: a written acknowledgement by the next working day; a decision within 5 working days for a "
                "simple case, or 20 for a complex one.",
                "Complaints Handling PD 11.3, 11.5, 11.6 (S)",
            ),
            GuideQuestion(
                "The bank rejected my complaint. Is there anyone else I can go to?",
                "MUST: the bank must give its final decision in writing and refer you to the Financial Markets "
                "Ombudsman Service (FMOS) if your complaint is within FMOS's scope.",
                "Complaints Handling PD 12.2, 12.3 (S)",
            ),
            GuideQuestion(
                "My insurer rejected my hospital claim with a one-line letter. Don't they have to explain?",
                "MUST: yes, a clear explanation of the reasons, including the policy terms or exclusions the "
                "decision rests on.",
                "FTFC PD 15.7 (S)",
            ),
        ]
    ),
    "What the agent adds": QuestionSet(
        [
            GuideQuestion(
                "My BNPL provider charged me a late fee I think is too high, and ignored my complaint for a "
                "month. What can I do?",
                "One search per part: the BNPL rules and the complaint rules, then FMOS.",
                "Agent steps: Plan",
            ),
            GuideQuestion(
                "What does paragraph 9.1 say?",
                "9.1 exists in every document: the agent asks which one.",
                "Agent steps: Clarify",
            ),
            GuideQuestion(
                "What's the current home loan interest rate at Maybank?",
                "A bank's live rates aren't in BNM's rules: the agent says so before searching.",
                "Agent steps: Respond",
            ),
        ],
        agentic_only=True,
    ),
}

TERMS = {
    "Your bank must": "a Standard (S): an obligation, the paragraph says shall or must",
    "Your bank should or may": "Guidance (G): encouraged, not required",
    "What you can do now": "a step the documents give you: report, complain, go to FMOS",
    "FSP / FI / issuer": "how the documents say your bank, card issuer or financing provider",
    "OPR": "Overnight Policy Rate: BNM's main interest rate",
    "SBR": "Standardised Base Rate: the reference rate for floating loans, moving with the OPR",
    "BR / BLR": "Base Rate / Base Lending Rate: the reference rates of loans from before August 2022",
    "BNPL": "Buy Now Pay Later",
    "Provisional credit": "money the bank credits you while it investigates a disputed transaction",
    "FMOS": "Financial Markets Ombudsman Service: free dispute resolution after the bank's decision",
    "Credit card-i": "an Islamic credit card (profit or fee instead of interest)",
}

READING_AN_ANSWER = (
    "Reading an answer: a chip such as **Possibly** and one sentence answer your question directly. **Your "
    "bank must** lists the bank's obligations; **What you can do now** the steps open to you; **Your bank "
    "should or may** guidance; **Good to know** background. A small chip such as *9.6* is the paragraph "
    "behind a point: hover for the full reference, click to open the PDF. A badge such as *From 1 January "
    "2027* means the rule isn't in force yet. **Sources and how it was answered** shows each cited passage "
    "and the agent's steps. *Citations verified* means code "
    "checked that every statement's quote is in the passage it cites, that no MUST rests only on guidance, "
    "and that a rule not yet in force is dated. It doesn't check that the answer is complete. Not legal or "
    "financial advice."
)
