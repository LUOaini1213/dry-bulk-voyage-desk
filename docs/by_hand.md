# Three sums by hand

The tests hold the program to these figures.

## 1  Voyage estimate with round numbers

| | Step | Sum | Result |
|---|---|---|---|
| 1 | Freight | 30,000 t x 20 USD | 600,000 USD |
| 2 | Commissions 5 % | 600,000 x 0.05 | 30,000 USD |
| 3 | Ballast 1,200 miles at 12.5 knots | 1,200 / (24 x 12.5) | 4 days |
| 4 | Laden 3,000 miles at 12.5 knots | 3,000 / 300 | 10 days |
| 5 | Loading 3 days, discharging 3 days | | 6 days |
| 6 | Days in all | 4 + 10 + 6 | 20 days |
| 7 | Fuel: 20 t a day at sea, 5 t a day in port | 14 x 20 + 6 x 5 | 310 t |
| 8 | Fuel cost at 600 USD | 310 x 600 | 186,000 USD |
| 9 | Result after port costs of 84,000 | 600,000 - 30,000 - 186,000 - 84,000 | 300,000 USD |
| 10 | Time charter equivalent | 300,000 / 20 | **15,000 USD a day** |

## 2  Load port: demurrage

36,000 t at 8,000 t a day: 4.5 days = **108 hours** allowed. Weather working days, Sundays and holidays excepted unless used, 12 hours turn time.
Notice on Thursday 7 January 2027 at 16:00, inside office hours. Laytime starts 12 hours later, on Friday at 04:00.

| Day | What happened | Counts, h | Sum, h |
|---|---|---|---|
| Fri 8 | from 04:00, less 2 h shifting to the berth | 18 | 18 |
| Sat 9 | 6 h rain | 18 | 36 |
| Sun 10 | 8 h worked, the rest idle | 8 | 44 |
| Mon 11 | work | 24 | 68 |
| Tue 12 | port holiday, no work | 0 | 68 |
| Wed 13 | 5 h rain | 19 | 87 |
| Thu 14 | 21 h are left: laytime runs out at 21:00 | 21 | **108** |
| Thu 14 | on demurrage from 21:00 | 3 | |
| Fri 15 | 6 h rain, but the ship is on demurrage | 24 | |
| Sat 16 | finished at 09:00 | 9 | **36** |

36 h = 1.5 days x 14,000 USD = **21,000 USD demurrage**.

## 3  Discharge port: despatch

36,000 t at 6,000 t a day: 6 days = **144 hours** allowed. Weather working days, Sundays and holidays included.
Notice on Monday 25 January at 10:00, before noon, so laytime starts at 13:00 the same day.

| Day | What happened | Counts, h | Sum, h |
|---|---|---|---|
| Mon 25 | from 13:00 | 11 | 11 |
| Tue 26 | work | 24 | 35 |
| Wed 27 | 4 h power failure on board, the ship's own time | 20 | 55 |
| Thu 28 | work | 24 | 79 |
| Fri 29 | 6 h rain | 18 | 97 |
| Sat 30 | work | 24 | 121 |
| Sun 31 | finished at 11:00; Sunday counts here | 11 | **132** |

144 - 132 = 12 h saved = 0.5 day x 7,000 USD (half of 14,000) = **3,500 USD despatch**.
