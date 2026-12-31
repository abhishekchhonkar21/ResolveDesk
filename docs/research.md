# ResolveDesk research brief

30 December 2026 · Desk research for [the product design](design.md) · [Delivery plan](PLAN.md)

## Is the problem worth solving?

**Build a small investigation workflow and test whether it saves effort.** A supplier who already knows the buyer is short of cash gains little from document matching. The first likely user is an accounts executive at an Indian goods supplier who has received a vague rejection, has a PO and dispatch records, and needs to decide what to ask the buyer. The unit of value is a defensible next action per exception. Time to payment depends on parties outside the product.

The Ministry's December release reports 50,823 pending SAMADHAAN applications. This is a specific administrative caseload. It tells us neither how many cases involve fixable paperwork nor how many suppliers would buy software. The separate dues figures describe government reporting entities. Keep those populations separate. [Ministry of MSME, 28 December](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2355993&lang=1&reg=3)

### What buyers actually ask for

| Evidence | Consequence for our product | Test case |
|---|---|---|
| Cargill India distinguishes PO questions from payment enquiries, specifies currencies and units, and asks suppliers to keep subsequent replies together. [Supplier instructions](https://www.cargill.com/supplier-central/en/invoicing-apac-india) | Retain message chronology and thread identity. Suggest an action and role when supported. Never guess an address or copy another buyer's policy. | A forwarded rejection quotes an earlier request. Only the newer message says it was resolved. |
| Infosys describes matching PO references, price and quantity at item level. [Supplier payment guide, pp. 2–4](https://www.infosys.com/payment-information-suppliers/documents/suppliers-payment-guide.pdf#page=2) | Display both sides of each line with sources. An equal total can conceal two offsetting errors. | Two products exchange unit prices while the grand total stays constant. |
| The GeM example records receipt and acceptance separately, including rejected quantities. [Buyer manual](https://assets-bg.gem.gov.in/resources/pdf/buyer-user-manual.pdf#page=31) | Separate supplier dispatch, buyer receipt, buyer acceptance and payment. A GRN can address one question while leaving another open. | 100 dispatched, 100 received, 90 accepted. Ask about the 10-unit difference. |
| Matching engines support tolerances, partial billing and many-to-many PO links. [Oracle invoice matching](https://docs.oracle.com/en/cloud/saas/financials/fappp/matching-invoice-lines.html) · [Tolerances](https://docs.oracle.com/en/cloud/saas/financials/fappp/invoice-tolerances.html) | Report observed differences. Only identify a buyer hold when the case supplies that evidence. Restrict automatic matching to unambiguous lines. | 60 billed against an order for 100 and a receipt for 60. No automatic shortage or price dispute. |

These examples inform fixtures. Each buyer can have different policies. A later experiment could attach a versioned, supplier-confirmed buyer checklist to a case. First measure how often buyer-specific rules change the action.

### Alternatives a supplier already has

| Option | Evidence and implication |
|---|---|
| Existing email thread, spreadsheet and phone call | Strong default for infrequent cases. Benchmark the entire task including file selection. Interview suppliers about where evidence actually lives. |
| Accounting-connected reminders | CredFlow markets Tally/Busy access, tracking and reminders. A generic ageing dashboard adds little for that user. [CredFlow](https://saas.credflow.in/) |
| Automated accounts receivable | LedgerUp describes PO validation, attachments and rejection handling. HighRadius links supporting documents to deductions. Claims of unique categorisation or retrieval would be weak. [LedgerUp](https://www.ledgerup.ai/docs/procurement-portals) · [HighRadius](https://www.highradius.com/software/order-to-cash/deductions-management/) |

The vendor pages describe advertised functionality. We have no independent comparison of accuracy or cost. The opportunity to test is whether a supplier can investigate one ambiguous case without granting mailbox or ERP access, inspect every claim and safely revise the response when evidence changes.

## Engineering findings

- **Separate finding the field from finding the right row.** DocILE distinguishes localisation and line-item recognition. Score source location and row grouping alongside values. Its layouts do not establish accuracy on Indian supplier records. [DocILE](https://arxiv.org/abs/2302.05658)
- **Measure support and omissions.** ALCE evaluates citation quality. A real page link can still point to irrelevant text. A separate review must ask if each claim follows from the cited material and if critical facts were missed. [ALCE](https://aclanthology.org/2023.emnlp-main.398/)
- **Test where retrieval helps.** Long contexts can lose relevant information in the middle. Compare a bounded full-case input with lexical, dense and combined retrieval. Include shuffled messages and a distractor quoting a similar invoice. [Lost in the Middle](https://aclanthology.org/2024.tacl-1.9/)
- **Chunk by source boundaries.** The proposed English MiniLM encoder produces 384-dimensional vectors and truncates beyond 256 word pieces by default. Count tokens with the pinned tokenizer and test evidence at the end of long pages. Benchmark mixed-language material before claiming language coverage. [Model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
- **Plan for a missing vector index.** Qdrant supports filtered search and rank fusion. Its free cluster can suspend after one inactive week and be deleted after four. Maintain a manifest and test a complete rebuild. [Filtering](https://qdrant.tech/documentation/search/filtering/) · [Fusion](https://qdrant.tech/documentation/search/hybrid-queries/) · [Free clusters](https://qdrant.tech/documentation/cloud/create-cluster/)
- **Expect replay.** A LangGraph interrupt re-enters the node on resume. Separate generation from waiting and protect every write with a business key. Test the MongoDB checkpointer against Python 3.13 and the selected server before committing to a deployment. [Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) · [MongoDB integration](https://github.com/langchain-ai/langchain-mongodb/tree/main/libs/langgraph-checkpoint-mongodb)
- **Budget repeated experiments.** At the published 50 free requests/day for a low-credit account, even a 12-case holdout × 4 model variants × 3 runs × 1 call needs 144 requests. Cache by complete run identity, schedule bounded batches and record failures. Never present replay as live inference. [OpenRouter limits](https://openrouter.ai/docs/faq)
- **Validate the hosting premise.** A free Render service can sleep after 15 idle minutes and loses local writes on restart. Measure clean start, memory, embedding latency and persistence. Compare local inference with hosted inference on synthetic data. Decide the pilot hosting budget after measurements. [Render](https://render.com/docs/free)

## P0.4 · Public evidence review

31 December 2026 · Desk research from public accounts. **Five selected accounts, zero supplier interviews.** This review informs the synthetic demo. It leaves prevalence, willingness to try the workflow and preparation-time savings for direct validation.

### How the evidence was selected

Searches covered Indian supplier payment delays, revised or missing POs, goods receipts, invoice exceptions in three-way matching, and correctly partial invoices. Reddit supplied the five readable accounts below. The same branding-agency story appeared in two communities and was counted once. Quora search surfaced general procurement commentary and some pages were inaccessible. Include reports that describe identifiable workflow steps or a concrete counterexample. Exclude promotional posts, legal or tax advice, generic opinions, and inferred identities. Use buyer documentation separately to check process plausibility. The five accounts are selected anecdotes across roles and markets, including one second-hand account.

| Public account | Reported workflow, time and access | Implication for ResolveDesk |
|---|---|---|
| Indian business community, agency project for an overseas buyer. First-person report of an adjacent services case. | The supplier sent an invoice against a PO. The buyer later said the original PO was wrong and sent a replacement. More than three months had elapsed and the supplier had no confirmed payment date. The supplier described a single finance contact. Preparation time was unreported. | A replacement order can change which facts support the follow-up. Keep the old and new order versions and preserve unknown payment status. [Revised PO account](https://www.reddit.com/r/indianstartups/comments/1eggo5y/3_months_delay_in_payment_by_big_mnc_is_there/) |
| Accounting community, buyer-side three-way matching. First-person report. Location unspecified. | The respondent checks whether a receipt was entered but awaiting internal accounting or whether no receipt line exists. They report most exceptions clearing within a week, with some partial or site deliveries taking three to four weeks. The relevant PO history was inside the buyer’s ERP. Preparation time was unreported. | Show what the supplier’s evidence establishes and ask the buyer to confirm the missing stage. Keep the buyer’s internal posting status unknown when it cannot be inspected. [Buyer-side receipt workflow](https://www.reddit.com/r/Accounting/comments/1vy3kbw/how_do_you_handle_invoice_exceptions_that_fail/) |
| Supply-chain community, supplier making multiple deliveries. First-person report. Location unspecified. | A supplier described producing separate invoices for two or three deliveries against the same PO. They reported that partial invoices were generally workable while production continued. Preparation time and document access were unreported. | Keep the correctly partial case in the fixtures. Compare the invoiced lines against their own matching receipt coverage before labelling a shortage. [Partial-delivery account](https://www.reddit.com/r/supplychain/comments/1df2sta/purchasers_what_do_you_do_when_you_get_an_invoice/) |
| Mumbai construction-materials supplier. First-person report. | The supplier said buyers sometimes paid after 90 to 150 days against 30- or 45-day terms, despite POs, invoices, signed delivery challans and correspondence. Preparation time was unreported. | A strong evidence packet may leave the commercial problem unresolved. The demo should stop at a defensible next action and avoid treating payment delay as proof of a missing file. [Complete-paperwork counterexample](https://www.reddit.com/r/IndiaBusiness/comments/1vjze1w/how_do_businesses_recover_b2b_payments_without/) |
| India-focused startup community, B2B firewood depot. Family member’s second-hand account. | The account describes paper invoices, orders in WhatsApp, periodic calls and checking bank statements. The commenter estimated about two hours per week on dues recovery overall. Time spent preparing a single investigation and permission to export records were unreported. | Evidence collection may dominate preparation. Measure gathering separately in the pilot and test a smaller intake flow if operators cannot readily produce a usable bundle. [Firewood depot account](https://www.reddit.com/r/indianstartups/comments/1vwc6j8/how_do_you_deal_with_latepaying_clients_and/) |

The published GeM buyer walkthrough separates received quantity, acceptance and reasons for a rejection. Infosys’s supplier guide asks for explicit PO and line information, including quantity and unit. These named workflows make the evidence checks plausible without establishing what any forum participant’s buyer requires. [GeM buyer manual](https://assets-bg.gem.gov.in/resources/pdf/buyer-user-manual.pdf#page=31) · [Infosys supplier payment guide](https://www.infosys.com/payment-information-suppliers/documents/suppliers-payment-guide.pdf#page=2)

### Decision and remaining evidence

**Proceed with the synthetic demo for document-resolvable exceptions.** The accounts cover two distinct evidence checks, a revised PO and a buyer-side receipt status. They also describe routine partial invoicing, continued delay despite substantial documentation, and a possible intake cost when evidence lives in several tools. Keep the demo focused on identifying a supported next action, preserving the receipt and acceptance distinctions, and showing when resolution requires the buyer. Leave broad collections and automated intake outside the first scope. Review the [frozen scope](adr/005-synthetic-demo-scope.md) and [future intake ideas](../FUTURESCOPE.md) against direct operator timings before expanding.

None of the five reports measures the minutes needed to gather, compare and reply on one identified case. The one weekly recovery estimate is second-hand. Reported elapsed payment or case-resolution times cannot substitute for preparation effort. The sample does not establish document-sharing permission, market frequency, buyer causes in unseen cases or willingness to try ResolveDesk. The private pilot still requires the consented fieldwork below.

## Direct fieldwork before the private pilot

[P7.1](PLAN.md#p7--validate-a-private-supplier-pilot) requires five consented interviews. Treat the following thresholds as decision aids for a small discovery round.

1. Recruit five people who personally chase invoices across at least three suppliers. Include one low-volume operator. Ask about the last two cases before showing any UI. Record only consented, de-identified observations in a private location.
2. Reconstruct the timeline. What triggered the enquiry? What was the first clue? Who could actually resolve it? Which files were accessible? How long did gathering, comparing and replying each take? What tool already solves this? Ask when a call would be faster.
3. Classify the ten episodes as document discrepancy, missing proof, unclear process, liquidity/commercial dispute or other. Capture unresolved cases too. Ask whether even redacted evidence can leave their systems. Recreate layouts with synthetic values.
4. Proceed to a pilot if at least three interviewees describe repeated, document-resolvable work and two will try the review workflow. If gathering dominates, test a smaller intake flow. If cash constraints dominate, revisit the segment. If disclosure is prohibited, evaluate a local deployment before processing data.
5. Record date, role, incident class, frequency, baseline minutes, counterexample, confidence, decision and task affected. Publish aggregate lessons only with permission. Recheck buyer instructions, dependencies and provider policies at each release.

See [evaluation](evaluation.md) for the timed comparison and [security](security.md) for the pilot boundary.
