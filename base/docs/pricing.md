# Pricing

An amount is made of lines, in this order:

| Line | Amount |
| --- | --- |
| `Hire` | daily rate x units x hire days |
| `Damage waiver` | 8 % of the `Hire` line, when the customer takes it |
| `Late return` | daily rate x units x late days x 1.25, when there are late days |

- Hire days include the first and the last day: Monday to Wednesday is 3 days.
- The waiver is always charged on the full `Hire` line. The insurer does not take part in our commercial gestures.
- Each line is rounded, then **net** is the sum of the lines, **tax** is net x the tax rate of the pick-up depot,
  rounded, and **total** is net + tax.
- Rounding is to the smallest unit of the currency (2 decimals for USD and EUR, none for CLP), halves away from zero.

An issued invoice is never recalculated: wherever it appears, the stored amounts are shown.

The monthly statement lists the hires which start in the month. An invoiced hire shows the total of its invoice, any
other the total its invoice would have if it were issued now (`estimated`).

The deposit is two days of hire, without tax or waiver.
