# Order-to-Cash Process Optimization

**Business Analysis, Process Redesign & Workflow Automation**

## The 30-second version

A distributor wants its money sooner. Should small, routine orders skip manual approval?

**Not yet.** The change would bring cash in 0.84 days sooner, when it needed to save two. And 2.4% of the orders it approved would later have a problem, above the 1% limit. The better next step is to look at the company's own records and find where the wait really is.

I mapped the process, tested the idea on a simulated company, checked it against 6,981 real invoices, built a working approval flow and costed it. The company is fictional. Where I use real records, I say so.

## What is order to cash?

Order to cash is everything that happens between a customer placing an order and the company having the money in its bank account. Someone approves the order, the warehouse ships it, accounts sends an invoice, and eventually the customer pays.

## What businesses use it for

A sale isn't worth much until it is paid for. Finance teams use this process to see how much money is tied up and when it will arrive. Operations teams use it to find where orders get stuck.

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

## The problem

The distributor, a mid-size firm in Chicago, has a person approve every order. One idea is to let an order straight through if it is 2,500 dollars or less, has no problem flagged, has credit information on file and isn't a copy of another order. It sounds sensible, but nobody knew how much time it would save or whether bad orders would slip by.

## The objective

Decide whether the idea is worth a trial. To earn one, it had to bring cash in at least two days sooner, with no more than 1 in 100 of the orders it approved turning out to have a problem.

## What I did

I mapped how orders move today, wrote down what the new rule would have to do, and tested it on 30 made-up years of orders. Then I checked the model against real life. The City of Los Angeles [publishes what it buys](https://controllerdata.lacity.org/d/pggv-e4fn) under an [open licence](https://creativecommons.org/licenses/by/4.0/), so I took a year of its plumbing, electrical, heating, hardware and tool purchases: 6,981 invoices from 190 suppliers. The city plays the customer, and its suppliers stand in for my distributor.

## What I found

### Approval is a small part of the wait

In my model, approval takes one day out of 46, so even a perfect rule couldn't save two.

![In the model, approval takes 1.0 day, shipping 2.4, invoicing 2.8, agreed payment terms 34.5 and late payment 5.3](business-documents/images/where-the-days-go.png)

### The rule falls short on both tests

It saves 0.84 days, and 2.4% of the orders it approves later have a problem, such as a price dispute. In the model those orders have the same problems today, so the rule doesn't cause them, but it wouldn't catch them either.

### In the real records, small orders hold little of the money

In Los Angeles, invoices of 2,500 dollars or less are 64% of the total but only 7% of the money. My model was kinder to the idea, with small orders holding about 29%, and the rule still fell short.

![Invoices of up to 2,500 dollars are 64.2% of invoices and 7.0% of the money](real-data-check/images/small-orders.png)

### Real life changed my mind

My model pointed to late payment as the next thing to fix, but nine in ten of the real invoices were paid by their due date. The longer wait came before the invoice was sent.

| Average days | My model | Los Angeles records |
|---|---|---|
| From order to invoice | 6.1 | 31.8 |
| From invoice to due date | 34.5 | 34.6 |
| Paid after the due date | 5.3 | 1.6 |

The comparison is rough. The 31.8 days covers one-off orders only, and a few slow ones pull it up: half took 11 days or less. It may include approval, which the records can't separate.

### It wouldn't pay for itself soon

My middle estimate is about 22,000 dollars to build and 1,100 dollars a year gained, which takes 20 years to pay back. With every guess in its favour it pays back in five months, and with every guess against it, never. The [business case](financial-analysis/README.md) explains why.

## The flow I built

I built the rule in Power Automate. It reads orders from Excel, approves the ones that meet all four conditions, marks the rest for a person, and records every decision.

![Results sheet listing each order with its status, the reason and the person responsible](automation/evidence/screenshots/3-results.png)

On 40 made-up orders, every result matched answers worked out separately. Testing and review caught five mistakes along the way, all fixed and [written up](automation/test_results.md). In one, an order of 2,500.40 dollars was approved because Excel displayed it as 2,500.

The original design also let a duplicate order slip past a busy reviewer. Suspected duplicates are now [held](duplicate-control/README.md) until a person records a decision.

## What I recommend

Keep approving orders as today, and spend nothing on late payment yet. Look at the company's own records first, to see how long orders wait before they are invoiced and which customers really do pay late. That costs little and shows where the delay is.

The rule is worth keeping on file. This is how it would work.

[![Orders that meet all four conditions are approved at once, and the rest wait for a person with a one-day limit](process/to-be-approval.png)](process/to-be.png)

## The documents behind this

| Document | What it answers |
|---|---|
| [Case study](portfolio/case-study.md) | The whole project on one page |
| [Business case](business-documents/1-business-case.md) | Why it matters, and what decision is needed |
| [Stakeholders](business-documents/2-stakeholders.md) | Who is affected and who is responsible |
| [Requirements](business-documents/3-requirements.md) | What the solution must do |
| [Process today and proposed](business-documents/4-process-today-and-proposed.md) | One order followed both ways |
| [Options and recommendation](business-documents/5-options-and-recommendation.md) | The choices compared |
| [Testing, risks and open questions](business-documents/6-testing-risks-and-open-questions.md) | What was checked, and what is still unknown |

For the method, data and [Power BI report](powerbi/screenshots/page2.png), see the [technical guide](docs/technical_guide.md). The [testing folder](testing/README.md) lists every test and every mistake found.

## What to keep in mind

No real company has reviewed or used this work. The model rests on my assumptions, and I had already seen how today's process performs when I set the two tests. The real records cover one city, which may pay better than a private customer and seems to set its own due dates. Measured against a plain 30 days, about one invoice in four was late, so late payment can't be ruled out. The [testing document](business-documents/6-testing-risks-and-open-questions.md) has the rest.
