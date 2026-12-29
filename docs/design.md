# Design, written before any result

## Who it is for

A trainee in ship operations or chartering who wants to see every step of four jobs on paper: the voyage estimate, the choice between cargoes, the laytime statement, and the check of a demurrage claim.

The workbook does the work. The Python program works out the same numbers in its own code, and a test compares the two cell by cell.

## What is made up and what is not

The ship's name, the cargoes, freight rates, port costs, port times and both statements of facts are made up. These inputs come from public sources:

| Input | Source |
|---|---|
| size, hold volume and fuel use at sea of the ship | description of the vessel behind the Baltic Handysize index, as printed by BMTI, [page](https://www.bmti-report.com/baltic-handysize-index-bhsi/), viewed 28 December 2026 |
| fuel prices | Singapore averages for 1 to 22 December 2026 as printed by ENGINE, [page](https://engine.online/news/east-of-suez-market-update-22-dec-85e6), viewed 28 December 2026 |
| distances | US National Geospatial-Intelligence Agency, Pub. 151 "Distances Between Ports", 11th edition 2001, no copyright claimed. The agency's own site was down on 28 December 2026; read in the [archived copy of 24 May 2024](https://web.archive.org/web/20240524003307/https://msi.nga.mil/api/publications/download?key=16694076/SFH00000/Pub151bk.pdf&type=view) |
| meaning of the laytime terms | "Laytime Definitions for Charter Parties 2013" by BIMCO, the Baltic Exchange, CMI and FONASBA, [text](https://bimco.org/media/qy2neqim/laytime-definitions-for-charter-parties-2013-v2.pdf), viewed 28 December 2026 |

Everything else is an assumption and is called one on the sheet where it is typed in.

## Rules that needed a decision

1. **Fuel at sea.** The public description gives two points, 12 and 14 knots. Between them: fuel per day = a constant part + a part that grows with the cube of the speed. Two points fix the two numbers.
2. **Weather margin.** Extra time at sea, in percent, at the same speed and the same fuel per day.
3. **Time charter equivalent (TCE).** Freight after commission, less fuel, port, canal and other voyage costs, divided by all days from the open port to the end of discharge. Daily running costs are not a voyage cost and stay out.
4. **Ships that end in different places.** Every voyage is also priced with an empty trip back to the open port. Then all cargoes start and end at the same place.
5. **Minutes.** Time sheets are kept in whole minutes, so laytime allowed is rounded to the nearest minute.
6. **What counts as laytime**, first match wins:
   - time lost by the ship (crane breakdown, shifting) never counts, also not on demurrage: definition 30 speaks of delay "for which the owner is not responsible";
   - once laytime has run out, everything else counts, rain and Sundays included (definition 30);
   - rain does not count under weather working days (definitions 15 to 18);
   - Sundays and holidays do not count under SHEX, not even if work is done (19); under SHEX "unless used" the hours worked count (22); under SHINC they count like any day.
7. **Claims.** Demurrage time is all time that counts, less laytime allowed. So each line of a claim can be compared on its own, and the differences add up to the whole difference.

## Marks set beforehand

| Part | Passes if |
|---|---|
| published voyage estimates (two) | every subtotal and the TCE within 0.5 %, or the difference is explained |
| published laytime examples (six, from one page) | time equal to the minute and money to the dollar, or the difference is traced to one line |
| laytime in general | equal to a second program that walks through the stay minute by minute, on 500 random stays |
| freight needed | put back into the estimate it gives the target to the cent |
| claims | each planted error is found under its own name, correct claims raise nothing, and the amounts add up to the whole difference to the cent |
| workbook | every formula cell equals Python after a recalculation in WPS Spreadsheets, also with other inputs typed in |
| tests | each mistake planted in the code turns at least one test red |

## Known before the program was written

The published examples were read and partly worked by hand before this page was written. Two things were noticed then: laytime example 3 counts 26 June 00:00 to 21 July 07:00 as 26 days 7 hours, which is one day too many; and example 6 prints a notice time that does not fit its own time sheet. Both are kept as they are and reported.

## Corrected afterwards, 29 December 2026

The text above stays as it was written. A second reading against the definitions and with new cases changed this:

1. **Rain.** The program takes rain off hour for hour. That is definitions 16 to 18. Under definition 15, a plain weather working day, rain takes off a share of the day; that is not done here.
2. **Shifting to the berth** is not the owner's fault, so definition 30 does not cover it. It is left out here because the charter party is assumed to say so. Where it counts, it is typed as Idle.
3. **Half a minute** of laytime allowed goes up, in the program as in the workbook. Before, the program rounded 6,484.5 minutes to 6,484 and the workbook to 6,485.
4. **A log that begins after laytime starts**, or is out of order, is refused. Before, the missing hours were lost without a word.
5. **Claims by whole days.** The name of a difference comes from the time inside the period, not from its first line. Before, six hours of rain in the middle of a day were called "More time than the period has".

## Changed after the first results, 29 December 2026

1. **Market level.** The first freights were 14.50, 17.80 and 32.50 USD/t. The round trips then earned 10,316, 8,237 and 8,324 USD a day, about half of what was reported for such ships in December 2026 ([sources](sources.md)). A reader from the trade would stop there. The freights are now 19.50, 24 and 43 USD/t, the daily earning wanted 17,500 instead of 11,000, and demurrage 18,000 instead of 14,000 USD a day. The inputs were chosen by looking at the result, so the level of the earnings proves nothing.
2. **What stayed the same.** With both sets of freights wheat is best on the voyage alone and coal on the round trip. The best speed did change: a ship that earns more should sail faster, 12.5 knots in place of 10.5 at today's fuel price.
3. **Claims in whole dollars.** Before, a claim of 73,667 for 73,666.67 USD was listed as wrong. Now a line that differs by less than one dollar is rounding. It is shown in a line of its own, so that all lines still add up to the cent, and it is not called an error.
