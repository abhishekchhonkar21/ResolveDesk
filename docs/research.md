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

## Fieldwork still needed

No interviews or product benchmarks have been conducted for this plan. Treat the following thresholds as decision aids for a small discovery round.

1. Recruit five people who personally chase invoices across at least three suppliers. Include one low-volume operator. Ask about the last two cases before showing any UI. Record only consented, de-identified observations in a private location.
2. Reconstruct the timeline. What triggered the enquiry? What was the first clue? Who could actually resolve it? Which files were accessible? How long did gathering, comparing and replying each take? What tool already solves this? Ask when a call would be faster.
3. Classify the ten episodes as document discrepancy, missing proof, unclear process, liquidity/commercial dispute or other. Capture unresolved cases too. Ask whether even redacted evidence can leave their systems. Recreate layouts with synthetic values.
4. Proceed to a pilot if at least three interviewees describe repeated, document-resolvable work and two will try the review workflow. If gathering dominates, test a smaller intake flow. If cash constraints dominate, revisit the segment. If disclosure is prohibited, evaluate a local deployment before processing data.
5. Record date, role, incident class, frequency, baseline minutes, counterexample, confidence, decision and task affected. Publish aggregate lessons only with permission. Recheck buyer instructions, dependencies and provider policies at each release.

See [evaluation](evaluation.md) for the timed comparison and [security](security.md) for the pilot boundary.
