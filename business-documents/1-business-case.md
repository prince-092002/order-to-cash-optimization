# Business case: should small orders skip manual approval?

The company is fictional and its data is made up, so the model's results show only what my assumptions imply. The Los Angeles records are real.

## The problem

A wholesale distributor pays for stock and staff long before a customer pays for the goods. On average this company waits about 46 days from order to cash. About 34.5 of those days are agreed payment terms, which the company does not set alone.

## Why look at approval

An order waiting for approval has not shipped or been billed, so the cash clock has not started. Someone suggested that small, routine orders could be approved by the system instead of a person. That idea was worth testing.

## What I found

In the model, the rule saves 0.84 days against the 2.0 needed. Also, 2.4% of the orders it approves later have a problem, against a 1% limit. Approval is only about one day of the 46, so even a perfect rule could not save two days. The rule is not worth a pilot.

I then checked the model against real records: 6,981 invoices the City of Los Angeles paid in one year. The model had named late payment as the delay to fix first. The real records did not back that up. Nine in ten invoices were paid by their due date, and the longer wait came before the invoice was sent.

## The decision asked for

Agree that the approval rule is not piloted now. Agree that the next effort goes to the company's own order, invoice and payment records, to find where the wait really is. Nobody has approved this yet, so this is a request for that agreement.

The pass marks and their limits are in [testing, risks and open questions](6-testing-risks-and-open-questions.md). The costs and savings are in [options and recommendation](5-options-and-recommendation.md).

Back to the [project README](../README.md). Next: [2. Stakeholders](2-stakeholders.md).
