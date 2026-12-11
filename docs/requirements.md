# Order-to-Cash Process Optimization: Requirements

Status: built and tested. Results are in [the README](../README.md).

## 1. Read this first

- The company is fictional: a mid-size Chicago wholesale distributor.
- All data is synthetic. No real stakeholders were involved.
- Results show what the assumptions imply, not what a real company would save.

## 2. Business question

Where does order-to-cash (O2C) lose time between order entry and cash receipt? Would rule-based approval shorten it enough to be worth doing?

## 3. Stages

All durations are calendar days.

| Stage | From | To | Controllable |
|---|---|---|---|
| Approval | Order received | Approved | Yes |
| Fulfilment | Approved | Shipped | Yes |
| Invoicing | Shipped | Invoiced | Yes |
| Contractual terms | Invoiced | Due | No |
| Late payment | Due | Paid (negative if paid early) | Yes |

O2C = order received to paid.

## 4. Scope

| In scope | Out of scope |
|---|---|
| Order approval | Pricing |
| Shipment | Credit-limit setting |
| Invoicing | Collections calls |
| Payment | Live ERP integration |
| Exceptions | Building the Power Automate flow |

## 5. Proposed approval rule

Auto-approve an order only when all four conditions hold:

1. Order value is 2,500.00 or less.
2. No exception flag is known at order entry.
3. Credit data is present.
4. The order is not a duplicate.

Any other order goes to the manual queue.

- SLA: 1 working day. Working days are Monday to Friday; public holidays ignored (simplification). The clock starts at order receipt; weekend orders start at 00:00 Monday. The deadline is the same clock time on the next working day. Breach = decided after the deadline, or still undecided at the as-of date.
- If the SLA is breached, escalate to the Finance Controller.
- Flagged exceptions go to the Credit Controller with a checklist.
- Every decision is logged (see US-07).

The 2,500 threshold is an assumption. The H3 guardrail in section 9 checks it.

## 6. Stakeholders and RACI

Roles only. Proposed; no role has agreed to it.

| Activity | Finance Controller | Credit Controller | Sales Manager | Warehouse Lead | AR Clerk | Business Analyst |
|---|---|---|---|---|---|---|
| Approve requirements | A | C | C | I | I | R |
| Define approval rules | A | C | C | I | I | R |
| Build analysis | A | C | I | I | I | R |
| Run UAT | I | C | C | I | R | A |
| Decide pilot | A, R | C | C | I | I | C |

## 7. User stories and acceptance criteria

### Must

**US-01 Auto-approval rule.** As a Credit Controller, I want low-risk orders approved without waiting, so that cycle time falls.
- AC-01: An order of 2,500.00 that meets the other three conditions is auto-approved.
- AC-02: An order of 2,500.01 that meets the other three conditions goes to the manual queue.
- AC-03: Only orders that meet all four conditions are auto-approved.

**US-02 Flagged orders are never auto-approved.** As a Credit Controller, I want flagged orders kept out of auto-approval, so that exceptions get human review.
- AC-04: An order with an exception flag known at entry goes to the manual queue.
- AC-05: A flagged order is sent to the Credit Controller with the checklist.
- AC-06: In every test seed, no flagged order is auto-approved.

**US-03 Missing credit data goes to manual.** As a Credit Controller, I want orders without credit data sent to manual review, so that none is approved blind.
- AC-07: An order with no credit data goes to the manual queue.

**US-04 Duplicate orders are caught.** As an AR Clerk, I want duplicates caught before approval, so that no customer is billed twice. A duplicate has the same customer, PO number and value (assumed match key).
- AC-08: A duplicate is never auto-approved; it goes to the manual queue, where the reviewer rejects it, and the rejection is logged.
- AC-09: The original order keeps its status.

**US-05 Stage-time breakdown shows the bottleneck.** As a Business Analyst, I want time per stage shown, so that the bottleneck is visible.
- AC-10: The report shows mean days for each of the five stages.
- AC-11: For each paid order, the five stage durations add up to the O2C days, with zero difference.
- AC-12: The largest controllable stage is labelled as the bottleneck.

**US-06 Invoices and payments reconcile to orders.** As an AR Clerk, I want invoices and payments tied to orders, so that cash can be reconciled.
- AC-13: Each invoice links to exactly one order.
- AC-14: Each payment links to exactly one invoice.
- AC-15: For each fully paid order, the amount paid equals the invoice total, within 0.01.

**US-07 Audit log of every decision.** As a Finance Controller, I want every decision logged, so that approvals can be audited.
- AC-16: Every approval decision has a time, an approver and a reason.
- AC-17: Every order that reaches approval has at least one log entry.

### Should

**US-08 SLA breach escalation.** As a Finance Controller, I want late manual decisions escalated, so that the SLA is enforced.
- AC-18: A manual-queue order not decided within 1 working day escalates to the Finance Controller.
- AC-19: Each escalation is logged.

**US-09 AR aging view.** As an AR Clerk, I want an aging view of open invoices, so that overdue balances are visible.
- AC-20: Open invoices fall into: Not yet due (0 or fewer days past due), 1-30, 31-60, 61-90, over 90 days past due. Measured at the as-of date (in config/parameters.csv).
- AC-21: Bucket totals equal the total open balance.

**US-10 Low, medium and high scenarios.** As a Business Analyst, I want three scenarios, so that results do not rest on one guess.
- AC-22: All three scenarios run on the same orders. Scenarios describe how well the rule works in practice. Three things vary: manual-queue SLA adherence, the share of hidden exceptions caught at order entry, and the time saved by the exceptions checklist. Values are in config/parameters.csv and logged before the first run; they do not change after results are seen.
- AC-23: The same seed gives the same results on a repeat run.

### Could

**US-11 Money case (illustrative).** As a Finance Controller, I want an illustrative money case, so that the benefit scale is visible.
- AC-24: One-time cash freed is shown separately from annual financing saving.
- AC-25: Approver touch hours are shown, not wait days.
- AC-26: The money case is labelled illustrative.

### Won't (this release)

- Live ERP connection.
- Built Power Automate flow.
- Customer-facing portal.

## 8. KPIs

| ID | Name | Definition | Formula |
|---|---|---|---|
| KPI-01 | Mean order-to-cash days | Days from order received to paid, averaged over paid orders | mean(paid date - order date) |
| KPI-02 | Mean days per stage | Average days in each of the five stages | mean(stage end - stage start), per stage |
| KPI-03 | Auto-approved share | Share of orders approved without manual review | auto-approved / all orders |
| KPI-04 | Missed-exception rate | Share of auto-approved orders later found to have an exception | auto-approved with later exception / auto-approved |
| KPI-05 | SLA breach rate | Share of manual-queue orders decided after the SLA deadline, or still undecided at the as-of date | breached / manual-queue orders |
| KPI-06 | Invoice error rate | Share of invoices that need correction | corrected invoices / invoices issued |
| KPI-07 | On-time payment share | Share of paid invoices paid on or before due date | paid on or before due / paid invoices |

Only the H1 and H3 thresholds (section 9) are targets.

Populations:
- KPI-01, KPI-02, H1, H2: the same orders in both states, being orders fully paid in both states, excluding rejected duplicates.
- KPI-02 late payment uses signed days (early = negative), so H2 compares the net mean.
- KPI-03 denominator: all orders received, including duplicates.
- KPI-04 "later exception": any exception first recorded after approval (for example a price or quantity dispute, or a credit hold).

## 9. Pre-registered test

Fixed before the new dataset was generated. Results of an archived first version were already known: about a 1.8-day cut.

Same orders in both states: orders fully paid in both states, excluding rejected duplicates. Mean across 30 random seeds. H1 and H3 use the medium scenario (US-10).

- **H1 (primary):** the medium TO-BE scenario cuts mean order-to-cash by at least 2.0 days (about 5% of a 40-day cycle). Below 2.0 = FAIL.
- **H2 (bottleneck):** approval is the largest controllable stage by mean days in AS-IS. If late payment (or any other controllable stage) is larger = FAIL; recommend that stage first.
- **H3 (control guardrail):** at most 1% of auto-approved orders later prove to be exceptions. Above 1% = FAIL, even if H1 passes.

Recommendation rule:

| Result | Recommendation |
|---|---|
| H1 and H3 pass | Pilot |
| H3 fails | Do not pilot |
| Only H1 fails | Do not prioritise |

H2 decides what comes first.

Results: H1 fail (0.84 days), H2 fail (late payment first), H3 fail (2.41%). Recommendation: do not pilot. This is the model's result; the current advice is in [the README](../README.md). Thresholds are fixed. Any exception goes in the decision log.

## 10. Data

No public dataset found that covers the full wholesale chain, so this project uses a synthetic event log.

- Activity structure informed by the OCEL 2.0 Order Management log (CC BY 4.0, https://zenodo.org/records/8428112).
- Directional check only: published wholesale DSO of roughly 37-60 days, from vendor and trade sources (https://erpsoftwareblog.com/2026/10/ar-benchmarks-by-industry/ and https://resolvepay.com/blog/average-dso-plumbing-supply).
- No public benchmark found for approval time or invoice error rate. Both are assumptions.

## 11. RAID

| Type | ID | Entry |
|---|---|---|
| Risk | R-01 | Circularity: synthetic data could make the new process win by construction. Mitigation: TO-BE must be able to lose through SLA breaches, missed exceptions, rework, and savings absorbed by shipping cut-offs or payment runs. |
| Risk | R-02 | The 2,500 threshold may not fit real customers. Mitigation: H3 guardrail. |
| Risk | R-03 | Savings rest on assumed inputs; no public benchmark for approval time or error rates. |
| Assumption | A-01 | The 37-60 day DSO range is directional only. |
| Assumption | A-02 | Some exception flags are known at order entry. Some exceptions surface only after approval. Some orders lack credit data. |
| Assumption | A-03 | A duplicate means the same customer, PO number and value. |
| Issue | I-01 | No real stakeholder has reviewed the rule. UAT is not signed off. |
| Issue | I-02 | Archived first version: improvement built into its assumptions. Not evidence. |
| Dependency | D-01 | The Power Automate flow is not built. The rule is designed only. |
| Dependency | D-02 | Requirements need Finance Controller approval (sponsor). Not given yet. |

## 12. Decision log

| Date | Decision | Reason |
|---|---|---|
| 2026-12-09 | Use synthetic data | No public dataset found that covers the full chain |
| 2026-12-09 | Treat the 2,500 threshold as an assumption to test | No source found for the value |
| 2026-12-09 | Fix hypothesis thresholds (H1 2.0 days, H3 1%) | Stops thresholds moving after results are seen |
| 2026-12-09 | Fix scenario values in config/parameters.csv before first run | Stops tuning after results |
| 2026-12-09 | Archive the first version | Its improvement was built into its assumptions |
| 2026-12-09 | Parameters frozen before any TO-BE run: config/parameters.csv SHA-256 cdf49e77bae307cdbeaba1cfdce8af26fa9fdcbeb257785e47a7ae60d64cbf4b | No git history exists, so the hash shows later changes |
| 2026-12-09 | Two AS-IS values changed after a first look at AS-IS results: manual review median 0.5 to 0.65 hours; customer lateness bias +2 to -3 days | Realism. Disclosed: both changes move H1 or H2 toward passing |
| 2026-12-09 | AS-IS results seen before the freeze. H2 outcome already known (late payment 6.26 days vs approval 0.96, seed 1; the 30-seed means are 5.27 and 0.96). H1 and H3 failure predictable. Values not retuned. | Verdict follows from our assumptions; not evidence about a real company |
| 2026-12-09 | TO-BE manual queue uses the same queue as AS-IS. sla_adherence now means the share of would-be SLA breaches rescued by escalation. Low, medium and high stay 0.70, 0.85 and 0.95 | Changed before any TO-BE run |
| 2026-12-09 | Break-even analysis added | Exploratory; does not change the pre-registered verdict |
| 2026-12-10 | dup_catch_rate 0.95 means 1 of 34 duplicates in the published dataset is missed (33 rejected, 0 undecided). AC-08 is therefore reported as partial; parameter kept frozen | The modelled reviewer misses some duplicates; they proceed as normal orders and could be billed twice. They are still manual-queued, never auto-approved |
| 2026-12-10 | After the model's verdict, results were checked against City of Los Angeles open data (6,981 invoices). Late payment was not confirmed as the main delay, so the advice changed: look at the company's own records first. The pre-set thresholds and verdict are unchanged | Real-records check; method and limits in ../real-data-check/notes.md |

Threshold exceptions logged here: none.

## 13. Definition of done

- One command rebuilds every number in the README.
- All tests pass.
- Every acceptance criterion traces to a test.
- Independent review approves.
- UAT status reads: not signed off; no real stakeholder.

## 14. Glossary

- **O2C:** order-to-cash.
- **DSO:** days sales outstanding.
- **SLA:** service level agreement.
- **AS-IS / TO-BE:** current / proposed process.
- **BPMN:** process map notation.
- **UAT:** user acceptance testing.
- **MoSCoW:** Must, Should, Could, Won't.
- **RACI:** Responsible, Accountable, Consulted, Informed.
- **RAID:** risks, assumptions, issues, dependencies.
- **AR aging:** open receivables grouped by days past due.
