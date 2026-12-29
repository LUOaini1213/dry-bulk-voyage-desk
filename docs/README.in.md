# Dry bulk voyage desk

This Excel workbook works out what a dry bulk voyage earns per day, how much demurrage or despatch a port stay leads to, and where a demurrage claim is wrong.
A Python program does the same sums a second time, and all {{workbook.formula_cells}} formula cells agree with it.
**It is a learning example.** The ship's name, cargoes, freight, port stays and claims are made up; ship data, fuel prices and distances come from public sources.

![The time sheet of the load port: each line shows whether time counts and why; red lines are on demurrage](docs/time_sheet.png)

## A few words

| Word | Meaning here |
|---|---|
| laytime | time the charterer may use for loading or discharging without extra pay |
| notice of readiness | the ship tells the charterer that she has arrived and is ready; laytime starts some hours later |
| demurrage | daily sum the charterer pays once laytime has run out; rain and Sundays then count too |
| despatch | sum the owner pays when the ship is finished early, here half of demurrage |
| time charter equivalent | what a voyage earns per day after commission, fuel, port and canal costs |

The rules follow the [Laytime Definitions for Charter Parties 2013](https://bimco.org/media/qy2neqim/laytime-definitions-for-charter-parties-2013-v2.pdf) by BIMCO, the Baltic Exchange, CMI and FONASBA. The definition numbers are in the workbook.

## Four questions, four answers

**1. Which cargo earns most?** The same ship is open in Singapore and can take one of three cargoes.

| Cargo | Route | Freight USD/t | Days | USD a day, voyage alone | USD a day, round trip |
|---|---|---|---|---|---|
| {{example.cargoes.0.name}} | Balikpapan to {{example.cargoes.0.ends}} | {{example.cargoes.0.freight}} | {{example.cargoes.0.days}} | {{example.cargoes.0.alone}} | **{{example.cargoes.0.back}}** |
| {{example.cargoes.1.name}} | Vung Tau to {{example.cargoes.1.ends}} | {{example.cargoes.1.freight}} | {{example.cargoes.1.days}} | {{example.cargoes.1.alone}} | {{example.cargoes.1.back}} |
| {{example.cargoes.2.name}} | Fremantle to {{example.cargoes.2.ends}} | {{example.cargoes.2.freight}} | {{example.cargoes.2.days}} | **{{example.cargoes.2.alone}}** | {{example.cargoes.2.back}} |

The freights are made up; they were set so that the round trips earn about what was [reported for such ships](docs/sources.md) in December 2026. The wheat has the highest freight and looks best on its own, but it leaves the ship in Korea. *Round trip* adds the empty trip back to Singapore, so that all three start and end at the same place. Then the short coal voyage with the lowest freight comes first.

**2. Which freight and which speed?** To earn {{example.target}} USD a day on the round trip, the coal needs {{example.cargoes.0.needed_back}} USD/t. At today's fuel price the coal voyage earns most at {{example.speeds.rows.2.best_knots}} knots, though 12 to 13 knots are almost the same; with fuel 20 % dearer, at {{example.speeds.rows.3.best_knots}} knots. At 12 knots, dearer fuel brings it from {{example.what_if.0.per_day}} down to {{example.what_if.1.per_day}} USD a day.

**3. Who pays whom after the port stay?**

| Port | Time allowed | Time used | Result |
|---|---|---|---|
| Loading, Sundays and holidays excepted unless used | {{example.stays.load.allowed_h}} h | {{example.stays.load.used_h}} h and {{example.stays.load.demurrage_h}} h on demurrage | charterer pays **{{example.stays.load.usd}} USD** demurrage |
| Discharging, Sundays and holidays included | {{example.stays.discharge.allowed_h}} h | {{example.stays.discharge.used_h}} h, {{example.stays.discharge.saved_h}} h saved | owner pays **{{example.stays.discharge.despatch_usd}} USD** despatch |

**4. Is the claim right?** Seven errors were planted, one per claim, then all at once. Every one is found under its own name, and the amounts add up to the whole difference. A claim may also list whole days; if two reasons are possible in one day, the sheet says so. A line that differs by less than one dollar counts as rounding: it is shown, not called an error.

| Planted error | Claimed USD | Too high by | Rests on |
|---|---|---|---|
| none | {{example.claims.0.claimed}} | {{example.claims.0.too_high_by}} | |
| rain counted as laytime | {{example.claims.1.claimed}} | {{example.claims.1.too_high_by}} | weather working days; rain in the statement of facts |
| Sunday counted | {{example.claims.2.claimed}} | {{example.claims.2.too_high_by}} | Sundays and holidays excepted |
| laytime started at the notice, without turn time | {{example.claims.3.claimed}} | {{example.claims.3.too_high_by}} | notice and turn time |
| wrong daily rate | {{example.claims.4.claimed}} | {{example.claims.4.too_high_by}} | charter party |
| rain taken off after demurrage had begun | {{example.claims.5.claimed}} | {{example.claims.5.too_high_by}} | once on demurrage, always on demurrage |
| lines added up wrongly | {{example.claims.6.claimed}} | {{example.claims.6.too_high_by}} | arithmetic |
| part of a day charged as a whole day | {{example.claims.7.claimed}} | {{example.claims.7.too_high_by}} | part of a day counts pro rata |
| all seven at once | {{example.claims.8.claimed}} | {{example.claims.8.too_high_by}} | |

## How it was checked

| Published example, made by others (minus = despatch) | Theirs, USD | Ours, USD |
|---|---|---|
| [Cement, Colombo to Livorno](https://www.handybulk.com/voyage-estimating-in-shipping-cargo-intake-bunker-costs-voyage-expenses-and-tce-calculations/), a day | {{published.voyages.cement.per day.published}} | {{published.voyages.cement.per day.ours}} |
| [Coal, Kalimantan to India](https://bulkargo.pages.dev/ship-chartering/voyage-estimate/), a day | {{published.voyages.coal.per day.published}} | {{published.voyages.coal.per day.ours}} |
| [Laytime](https://xshipx.com/?p=4874) example 1 | {{published.laytime.1.published_usd}} | {{published.laytime.1.our_usd}} |
| Laytime example 2 | {{published.laytime.2.published_usd}} | {{published.laytime.2.our_usd}} |
| Laytime example 3 | {{published.laytime.3.published_usd}} | **{{published.laytime.3.our_usd}}** |
| Laytime example 4 | {{published.laytime.4.published_usd}} | {{published.laytime.4.our_usd}} |
| Laytime example 5 | {{published.laytime.5.published_usd}} | {{published.laytime.5.our_usd}} |
| Laytime example 6 | {{published.laytime.6.published_usd}} | {{published.laytime.6.our_usd}} |

- The voyages differ by rounding only. For the cement voyage we had to read two things out of its figures: loading days are stretched by 7/5 for weekends, and the canal day burns no fuel. Its page then adds the commission back and calls {{published.voyages.cement.per day before commission.published}} its equivalent; ours is {{published.voyages.cement.per day before commission.ours}}.
- **Laytime example 3 differs by one day:** the source counts 26 June 00:00 to 21 July 07:00 as 26 days 7 hours; it is 25 days 7 hours.
- Example 6 prints a notice time that does not fit its own table. We use the time that does, from example 5.
- On {{random_stays.stays}} random port stays a second program, which walks through the stay minute by minute, gave the same result every time. {{random_stays.correct_claims}} correct claims, each to the cent, rounded to whole dollars and with the cents cut off, raised {{random_stays.false_alarms}} false alarms. Both programs have the same author, so a rule misread once would be misread twice; the published examples guard against that.
- The workbook was recalculated in WPS Spreadsheets with {{workbook_other_inputs.sets}} other sets of inputs: {{workbook_other_inputs.formula_cells}} more cells, {{workbook_other_inputs.different}} different. It has not been opened in Microsoft Excel.
- {{mutations.planted}} mistakes were planted in the code, one at a time. The tests noticed {{mutations.noticed}}.
- The same three sums by hand: [docs/by_hand.md](docs/by_hand.md). Rules and marks were [written down first](docs/design.md).

## Use it

[results/voyage_desk.xlsx](results/voyage_desk.xlsx) works on its own: change a yellow cell and everything follows. No macros. It holds port stays of up to 24 facts, 40 time sheet lines and 30 days; the sheet says when that is not enough, and when the log is out of order or begins too late.

```
python -m pip install -r requirements.txt
python -m pytest
python run.py results              # works everything out again
python run.py workbook             # writes and recalculates the workbook; Windows with WPS Spreadsheets
python tools/mutation_check.py     # plants {{mutations.planted}} mistakes, some minutes
```

| File | What is in it |
|---|---|
| `desk/voyage.py`, `desk/decide.py` | estimate, freight needed, speed, what-if |
| `desk/laytime.py`, `desk/claim.py` | time sheet, claim check |
| `desk/cases.py`, `desk/published.py` | made-up example; examples made by others |
| `desk/workbook.py` | writes the formulas and the value each must show |

## What is assumed, and limits

- **Public:** size and fuel use of the Baltic Handysize index ship, Singapore fuel prices of 1 to 22 December 2026, distances from a US government table. Links, dates and every entry used: [docs/sources.md](docs/sources.md).
- **Assumed:** freight, commissions, port costs, port times, fuel in port, weather margin, stowage and what is on board at loading. The freights were chosen by looking at the result: the Baltic Handysize routes averaged [20,697 USD a day](https://cyprusshippingnews.com/2026/12/23/panamax-ballasters-build-as-indonesian-loadings-ease/) on 18 December 2026, and a 38,000 t ship next to Singapore was reported [fixed at 17,000](https://theedgemalaysia.com/node/830384). So the level of the earnings proves nothing.
- Cam Pha and Kwinana, where much clinker and grain is loaded, are not in the public distance table; Vung Tau and Fremantle are.
- The index ship's fuel figures are for an older fuel grade; the same tonnes are used at today's low-sulphur price. Below 12 knots the fuel curve leaves the published points.
- Daily earnings are after commission; market hire is quoted before it. Take 5 % off a hire before you compare.
- The round trip treats Singapore as the place where the next cargo is found. If the far port has good cargoes, the column "voyage alone" is nearer the truth.
- The notice may be given while the ship waits for a berth. Rain is taken off hour for hour (definitions 16 to 18). Shifting to the berth is left out, even on demurrage, as if the charter party said so; where it counts, type it as Idle.
- Not covered: draft limits, carbon costs, commission on demurrage, reversible laytime, a crane that stops only one hatch, and weekends that begin on Friday evening or Saturday noon.
- A charter party can change any of these rules. Read the clause first. This is not legal advice.

Code: MIT, Wenjie Luo.

## 中文摘要

1. 这个 Excel 工作簿算三件事：一个散货航次每天赚多少，一次靠港该付滞期费还是速遣费，对方的滞期费账单错在哪里。Python 把同样的数再算一遍，{{workbook.formula_cells}} 个公式格全部一致。
2. 三票货比较：小麦运价最高、单看航次最好，但船停在韩国；加上空船回新加坡这一段，运价最低的短程煤炭反而每天赚得最多。
3. 装港允许 {{example.stays.load.allowed_h}} 小时，超了 {{example.stays.load.demurrage_h}} 小时，滞期费 {{example.stays.load.usd}} 美元；卸港省了 {{example.stays.discharge.saved_h}} 小时，速遣费 {{example.stays.discharge.despatch_usd}} 美元。
4. 用别人公开的 2 个航次算例和 6 个装卸时间算例核对过：航次只差在取整，装卸时间 5 个完全一致，另一个是原文多数了一天。
5. 船名、货物、运价、港口记录和账单都是编的；船型油耗、油价、距离有公开出处。运价是照着 2026 年 12 月公开报道的租金水平定的，不是真实成交。这是学习用的例子。
