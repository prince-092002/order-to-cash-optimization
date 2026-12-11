# Getting paid faster: should small orders skip manual approval?

*The short answer is not yet. It would bring the money in less than a day sooner, and small orders hold too little of the cash to matter much.*

## What is order to cash?

Order to cash is everything that happens between a customer placing an order and the company having the money in its bank account. Someone approves the order, the warehouse ships it, accounts sends an invoice, and eventually the customer pays.

## What businesses use it for

A sale isn't worth much until it is paid for. Finance teams follow this process to see how much money is tied up and when it will arrive, while operations teams use it to find where orders get stuck. Customers feel it too, every time an approval drags or an invoice is wrong.

## An example

A plumbing firm orders 900 dollars of copper pipe from a wholesale distributor.

| Day | What happens |
|---|---|
| 0 | The plumber places the order |
| 1 | Someone at the distributor approves it |
| 3 | The warehouse ships the pipe |
| 6 | Accounts sends the invoice |
| 41 | Payment is due |
| 46 | The plumber pays, five days late |

The distributor paid for that pipe long before day 0, and it is still waiting on day 45.

The company here is fictional, a mid-size distributor in Chicago, and its figures come from a model I built. Where I use real records, I say so.

## The problem

The distributor wants its money sooner. One idea is to let small, routine orders through without a person approving them. An order would qualify if it is 2,500 dollars or less, has no problem flagged, has credit information on file and isn't a copy of another order. It sounds sensible, but nobody knew how much time it would save or whether bad orders would slip by.

## The objective

Decide whether the idea is worth a trial. To earn one, it had to bring cash in at least two days sooner, with no more than 1 in 100 of the orders it approved turning out to have a problem.

## What I did

I mapped how orders move today, wrote down what the new rule would have to do, and tested it on a simulated company over 30 made-up years. Then I checked the model against real life. The City of Los Angeles [publishes what it buys](https://controllerdata.lacity.org/d/pggv-e4fn) under an [open licence](https://creativecommons.org/licenses/by/4.0/), so I took a year of its plumbing, electrical, heating, hardware and tool purchases: 6,981 invoices from 190 suppliers. The city plays the customer, and its suppliers stand in for my distributor.

## What I found

### Approval is a small part of the wait

In my model, approval takes one day out of 46, so even a perfect rule couldn't save two.

![In the model, approval takes 1.0 day, shipping 2.4, invoicing 2.8, agreed payment terms 34.5 and late payment 5.3](business-documents/images/where-the-days-go.png)

### The rule falls short on both tests

It saves 0.84 days, and 2.4% of the orders it approves later have a problem, such as a price dispute. Those orders have the same problems today, so the rule doesn't cause them, but it wouldn't catch them either.

### Small orders are mostly paperwork

In the Los Angeles records, invoices of 2,500 dollars or less are 64% of the total but only 7% of the money. Speeding them up frees very little cash.

![Invoices of up to 2,500 dollars are 64.2% of invoices and 7.0% of the money](real-data-check/images/small-orders.png)

### Real life changed my mind

My model pointed to late payment as the next thing to fix, but nine in ten of the real invoices were paid by their due date. The longer wait came before the invoice was sent.

| Average days | My model | Los Angeles records |
|---|---|---|
| From order to invoice | 6.1 | 31.8 |
| From invoice to due date | 34.5 | 34.6 |
| Paid after the due date | 5.3 | 1.6 |

The 31.8 days covers one-off orders only, and a few very slow ones pull it up: half took 11 days or less. That early wait may include approval as well as shipping and invoicing, and the records can't separate them.

## What I recommend

Keep approving orders as today, and spend nothing on late payment yet. Look at the company's own records first, and find out how long orders wait before they are invoiced and which customers really do pay late. That costs little and shows where the delay is.

The rule itself is worth keeping on file. This is how it would work.

[![Orders that meet all four conditions are approved at once, and the rest wait for a person with a one-day limit](process/to-be-approval.png)](process/to-be.png)

## The documents behind this

| Document | What it answers |
|---|---|
| [Business case](business-documents/1-business-case.md) | Why it matters, and what decision is needed |
| [Stakeholders](business-documents/2-stakeholders.md) | Who is affected and who is responsible |
| [Requirements](business-documents/3-requirements.md) | What the solution must do |
| [Process today and proposed](business-documents/4-process-today-and-proposed.md) | One order followed both ways |
| [Options and recommendation](business-documents/5-options-and-recommendation.md) | The choices compared |
| [Testing, risks and open questions](business-documents/6-testing-risks-and-open-questions.md) | What was checked, and what is still unknown |

For the method, data and Power BI report, see the [technical guide](docs/technical_guide.md).

## What to keep in mind

No real company has reviewed this work. The model rests on my assumptions, and I had already seen how today's process performs when I set the two tests. The real records cover one city, which may pay better than a private customer and seems to set its own due dates. Measured against a plain 30 days, about one invoice in four was late, so late payment can't be ruled out. The records can't test the rule itself either. The [testing document](business-documents/6-testing-risks-and-open-questions.md) has the rest.
