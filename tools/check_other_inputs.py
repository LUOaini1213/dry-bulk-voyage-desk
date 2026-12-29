"""Type other inputs into the workbook, recalculate in WPS and compare again. Result: results/workbook_other_inputs.json

The formulas do not change with the inputs (a test checks that), so this shows that a changed cell changes the result, and correctly.
"""
import math
import sys
import tempfile
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import run  # noqa: E402
from desk import cases, laytime as lt, workbook as w  # noqa: E402
from desk.claim import Claim  # noqa: E402
from desk.decide import Market  # noqa: E402
from desk.published import EXAMPLES  # noqa: E402
from desk.study import correct_claim  # noqa: E402


def with_errors(c: Claim) -> tuple:
    """The correct claim and wrong ones that the example does not contain; the last is correct in whole dollars."""
    p = c.periods
    long = max(range(len(p)), key=lambda i: p[i][2])
    short = tuple((a, b, m // 2 if i == long else m) for i, (a, b, m) in enumerate(p))
    more = tuple((a, b, m + 60 if i == long else m) for i, (a, b, m) in enumerate(p))
    everything = tuple((a, b, lt.minutes(a, b)) for a, b, _ in p)
    total = lambda q: sum(m for _, _, m in q)
    return (c, replace(c, name="allowed wrong", allowed=c.allowed + 300), replace(c, name="taken off wrongly", on_demurrage=c.on_demurrage + 90),
            replace(c, name="time left out", periods=short, counted=total(short)), replace(c, name="too much time", periods=more, counted=total(more)),
            replace(c, name="everything counted", periods=everything, counted=total(everything), on_demurrage=max(0, total(everything) - c.allowed)),
            replace(c, name="wrong amount", amount=c.amount + 1234.5), replace(c, name="wrong rate", rate=c.rate * 2, amount=c.on_demurrage / 1440 * c.rate * 2),
            replace(c, name="correct, whole dollars", amount=math.floor(c.amount) + 1))


def by_day(name: str, **hours) -> Claim:
    """A claim against the load port with one line a day, as claims usually look."""
    h = dict(d7=0, d8=18, d9=18, d10=8, d11=24, d12=0, d13=19, d14=24, d15=24, d16=9) | hours
    days = [int(k[1:]) for k in h]
    periods = tuple((cases.t(7, 15, 30) if d == 7 else cases.t(d, 0), cases.t(16, 9) if d == 16 else cases.t(d + 1, 0), round(60 * v)) for d, v in zip(days, h.values()))
    total = sum(m for _, _, m in periods)
    return Claim(name, 108 * 60, 18000, periods, total, total - 108 * 60, (total - 108 * 60) / 1440 * 18000)


def other_inputs() -> dict:
    stay = lambda n: EXAMPLES[n][1:3]
    saturday = (lt.Terms(30000, 5000, 9000, sundays=lt.SHEX, start_rule="noon rule", holidays=(date(2027, 1, 11), date(2027, 1, 18))),
                lt.Stay(datetime(2027, 1, 9, 14, 20), ((datetime(2027, 1, 9, 13), lt.IDLE, "waiting"), (datetime(2027, 1, 10, 9), lt.WORKING, "work on a Sunday"),
                                                       (datetime(2027, 1, 16, 7, 15), lt.RAIN, "rain"), (datetime(2027, 1, 17, 5), lt.WORKING, "work"),
                                                       (datetime(2027, 1, 20, 3), lt.SHIP, "crane broken"), (datetime(2027, 1, 20, 9), lt.WORKING, "work")), datetime(2027, 1, 22, 8, 45)))
    ship = replace(cases.SHIP_H, deadweight_t=56000, grain_m3=70000, ballast_knots=13.5, laden_knots=12.5, fuel_working=5)
    canal = tuple(replace(c, canal_days=1.2, canal_cost=150000, other_cost=5000, contract_t=52000, freight=c.freight + 9) for c in cases.CARGOES)
    out = {f"claim {n}": w.Inputs(claim_no=n) for n in range(1, len(cases.CLAIMS) + 1) if n != w.Inputs().claim_no}
    sets = {"published examples 1 and 2": (stay(1), stay(2), 1), "published examples 4 and 6": (stay(4), stay(6), 2), "notice on a Saturday afternoon, and example 5": (saturday, stay(5), 0)}
    for i, (name, (a, b, chosen)) in enumerate(sets.items()):
        claims = with_errors(correct_claim(*a))
        for no in (2, 4, 6) if i else (1, 3, 5, 9):
            out[f"{name}, claim {no}"] = w.Inputs(ship=ship, cargoes=canal, market=Market(555, 801, 0.08), chosen=chosen, target=17500, speeds=tuple(11 + k / 4 for k in range(9)),
                                                  levels=(0.4, 0.9, 1.1, 1.6, 2.0), load=a, discharge=b, claims=claims, claim_no=no)
    days = (by_day("by day, correct"), by_day("by day, rain", d9=24, d13=21), by_day("by day, shifting", d8=20), by_day("by day, two reasons", d8=24, d10=24),
            by_day("by day, too little", d11=20, d15=18), by_day("by day, too long", d11=25, d12=24))
    for no in range(1, len(days) + 1):
        out[days[no - 1].name] = w.Inputs(claims=days, claim_no=no)
    half = (lt.Terms(36025, 8000, 14400, sundays=lt.SHEX), lt.Stay(datetime(2027, 1, 9, 9), ((datetime(2027, 1, 9, 8, 30), lt.IDLE, "waiting"), (datetime(2027, 1, 9, 22), lt.WORKING, "work")), datetime(2027, 1, 15, 17, 20)))
    out["half a minute, and a claim for another stay"] = w.Inputs(load=half, claim_no=3)
    return out


# mistakes in typing the load port: cells to change, and what the sheet must say in I15 or I16
TYPING = {
    "log begins twelve hours after laytime starts": ({"B28": datetime(2027, 1, 8, 16), "B29": datetime(2027, 1, 8, 17), "B30": datetime(2027, 1, 8, 18), "B31": datetime(2027, 1, 8, 19)}, "I16", "no: begins after laytime starts"),
    "two lines in the wrong order": ({"B33": datetime(2027, 1, 9, 8)}, "I16", "no: not in order of time"),
    "a line in the year before": ({"B40": datetime(2026, 1, 13, 2)}, "I16", "no: not in order of time"),
    "an empty line in between": ({"B35": None}, "I16", "no: not in order of time"),
    "a state is missing": ({"C36": None}, "I16", "no: a state is missing"),
    "a stay of 35 days": ({"B22": datetime(2027, 2, 11, 9)}, "I15", "no: add rows"),
    "a stay of 35 days with two lines": ({"B22": datetime(2027, 2, 11, 9)} | {f"{c}{n}": None for c in "ABC" for n in range(30, 44)}, "I15", "no: more than 30 days"),
}


def typing_mistakes() -> dict:
    out = {}
    with tempfile.TemporaryDirectory() as t:
        for name, (cells, where, must) in TYPING.items():
            book, _ = w.build()
            for cell, value in cells.items():
                book["Load port"][cell].value = value
            path = Path(t) / "typing.xlsx"
            book.save(path)
            run.recalculate(path)
            shown = openpyxl.load_workbook(path, data_only=True)
            says = [shown["Load port"][where].value] + [c.value for c in shown["Start"]["D"] if c.value in ("yes", "no")]
            out[name] = dict(says=says[0], as_it_must=says[0] == must and "no" in says[1:])
            print(name, out[name], flush=True)
    return out


def main() -> None:
    each = {}
    with tempfile.TemporaryDirectory() as t:
        for name, x in other_inputs().items():
            book, want = w.build(x)
            path = Path(t) / "other.xlsx"
            book.save(path)
            run.recalculate(path)
            wrong = w.compare(openpyxl.load_workbook(path, data_only=True), want)
            each[name] = dict(formula_cells=len(want), different=len(wrong))
            print(name, len(want), len(wrong), *wrong[:8], sep="\n   ", flush=True)
    run.store("workbook_other_inputs", dict(sets=len(each), formula_cells=sum(e["formula_cells"] for e in each.values()), different=sum(e["different"] for e in each.values()), each=each, typing_mistakes=typing_mistakes()))


if __name__ == "__main__":
    main()
