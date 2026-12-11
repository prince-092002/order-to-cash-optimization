# Case study: the approval rule I advised against

*A distributor wanted to be paid sooner. I tested its best idea, and the evidence said not yet.*

The company is fictional and its orders are made up. The Los Angeles records are real. Nobody has used or signed off this work.

## The situation

A wholesale distributor in Chicago waits about 46 days between taking an order and receiving the money. Every order also waits for a person to approve it. Someone suggested letting small, routine orders skip that step.

It sounded like an easy win. My job was to find out whether it was one.

## How I approached it

**I decided what success meant first.** The rule had to bring cash in at least two days sooner, with no more than 1 in 100 approved orders turning out to have a problem. I set those marks before the final test, though I had already seen how today's process performs and how a first, flawed model came out.

**I mapped the work before measuring it.** Today's process, the proposed one, who decides what, and 26 acceptance criteria for the new rule.

**I made the test hard to pass by accident.** My first model showed a cut of about 1.8 days, but only because I had built the improvement into it. I threw it out and rebuilt it so that the rule could lose.

## What I found

| | Needed | Result |
|---|---|---|
| Days saved | 2.0 or more | 0.84 |
| Approved orders with a later problem | 1% or less | 2.4% |

Approval is only one day of the 46, so removing it entirely would not have been enough.

![Average days at each stage of the process, with approval taking one day](../business-documents/images/where-the-days-go.png)

## Three judgement calls

**I let real data overrule my model.** The model said to fix late payment next. I checked it against 6,981 real invoices from the City of Los Angeles, and nine in ten were paid on time. I changed the advice to looking at the company's own records first.

**I didn't let the money argue its way back in.** At its most optimistic, the rule pays for itself in five months. That relies on every guess going its way. The middle estimate is 20 years, so the recommendation stayed the same.

**I built the rule anyway, to see how it would fail.** I built it as a working flow in Power Automate and tested it on 40 orders. It approved an order of 2,500.40 dollars because Excel displayed it as 2,500, the kind of mistake a process map never shows. I fixed that and four other gaps that testing and review turned up.

## The result

A recommendation not to run the pilot, what to do instead, and a flow that is ready to revisit if better data changes the answer. It saved nobody any money, because it was never put into use. What it shows is how a cheap test can prevent an expensive one.

## What I would do differently

I would look for real records at the start. They changed my advice more than anything else, and I found them last. I would also time real reviews, because too much of the business case rests on how long one takes.

Back to the [project](../README.md).
