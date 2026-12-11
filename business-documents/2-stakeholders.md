# Stakeholders: who is affected and who would be responsible

This is a case study about a fictional company. The views below are my assumptions. I have not checked them with anyone.

## Who is affected

Five roles would feel the change directly: the Finance Controller, Credit Controller, Sales Manager, Warehouse Lead and AR Clerk. The Order Desk would be affected most, though it is not in the responsibility table. Customers would see small orders confirmed at once, and other orders within one working day.

| Role | What I assume they care about | How the rule would touch them |
|---|---|---|
| Finance Controller | Cash tied up in unpaid invoices, and a clear record of decisions | Handles late decisions and decides on any trial |
| Credit Controller | Exposure to customers who may not pay | Reviews flagged orders, now with a checklist |
| Sales Manager | Orders shipped without delay, and happy customers | Large orders still wait; slow decisions frustrate customers |
| Warehouse Lead | A clear signal of which orders are released | Small clean orders are released earlier |
| AR Clerk | Invoices and payments that match | Duplicate orders must be caught and matched to payments |
| Order Desk | A manageable queue | Fewer routine orders to review |

## Who would be responsible

From the [requirements document](../docs/requirements.md). R does the work, A signs off, C is consulted, I is kept informed. Proposed only; no role has agreed to it.

| Activity | Finance Controller | Credit Controller | Sales Manager | Warehouse Lead | AR Clerk | Business Analyst |
|---|---|---|---|---|---|---|
| Approve requirements | A | C | C | I | I | R |
| Define approval rules | A | C | C | I | I | R |
| Build analysis | A | C | I | I | I | R |
| Run acceptance checks | I | C | C | I | R | A |
| Decide pilot | A, R | C | C | I | I | C |

The Finance Controller would sign off the requirements and decide any trial. The business analyst would do most of the work.

Back to the [project README](../README.md). Previous: [1. Business case](1-business-case.md). Next: [3. Requirements](3-requirements.md).
