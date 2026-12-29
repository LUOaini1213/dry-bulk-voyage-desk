"""Works out everything that is stored in results/ and quoted in the README."""
from __future__ import annotations

from dataclasses import replace

from . import cases, claim as cl, decide, laytime as lt, minute_count as mc, published
from .decide import Market

MARKET = Market(cases.FUEL, cases.GAS_OIL, cases.MARGIN)


def example() -> dict:
    ship, first = cases.SHIP_H, cases.CARGOES[0]
    cargoes = [dict(r, freight=f"{r['freight']:.2f}", days=round(r["days"], 1), alone=round(r["alone"]), days_back=round(r["days_back"], 1), back=round(r["back"]),
                    needed_alone=f"{decide.needed(ship, c, MARKET, cases.TARGET, False):.2f}", needed_back=f"{decide.needed(ship, c, MARKET, cases.TARGET, True):.2f}")
               for r, c in zip(decide.compare(ship, cases.CARGOES, MARKET), cases.CARGOES)]
    speeds = [dict(fuel_price=round(cases.FUEL * k), best_knots=decide.best_speed(ship, first, MARKET, cases.SPEEDS, k),
                   per_day=[round(decide.at_speed(ship, first, MARKET, v, k).tce) for v in cases.SPEEDS]) for k in cases.FUEL_LEVELS]
    base = decide.changed(ship, first, MARKET, decide.WHAT_IF[0]).tce
    what_if = [dict(change=w.name, per_day=round(decide.changed(ship, first, MARKET, w).tce), against=round(decide.changed(ship, first, MARKET, w).tce - base)) for w in decide.WHAT_IF]
    stays = {}
    for name, terms, stay in (("load", cases.LOAD_TERMS, cases.LOAD), ("discharge", cases.DISCHARGE_TERMS, cases.DISCHARGE)):
        s = lt.statement(terms, stay)
        stays[name] = dict(allowed_h=s.allowed / 60, used_h=s.used / 60, demurrage_h=s.on_demurrage / 60, saved_h=s.saved / 60, usd=round(s.amount), lines=len(s.lines))
    stays["discharge"]["despatch_usd"] = -stays["discharge"]["usd"]
    s = lt.statement(cases.LOAD_TERMS, cases.LOAD)
    claims = [dict(claim=c.name, claimed=round(c.amount), too_high_by=round(cl.too_much(c, s)), found=cl.by_cause(cl.check(c, s, cases.LOAD_TERMS))) for c in cases.CLAIMS]
    return dict(cargoes=cargoes, target=cases.TARGET, speeds=dict(cargo=first.name, knots=cases.SPEEDS, rows=speeds), what_if=what_if, stays=stays, claims=claims)


def correct_claim(terms: lt.Terms, stay: lt.Stay, name: str = "correct") -> cl.Claim:
    """A claim without an error, made from the minute-by-minute count: one period per fact and day."""
    w = mc.walk(terms, stay)
    cuts = {t for t, _, _ in stay.facts} | {stay.completed}
    cuts = sorted(cuts | {m for d in range(60) if stay.facts[0][0] < (m := lt.at(stay.facts[0][0].date(), d * 1440)) < stay.completed})
    first = stay.facts[0][0]
    periods = tuple((a, b, sum(w["counted"][lt.minutes(first, a):lt.minutes(first, b)])) for a, b in zip(cuts, cuts[1:]))
    return cl.Claim(name, w["allowed"], terms.demurrage, periods, w["used"] + w["late"], w["late"], w["late"] / 1440 * terms.demurrage)


def random_stays(seeds=range(500)) -> dict:
    """The two ways of reckoning laytime, and correct claims, on stays nobody chose."""
    different = false_alarms = late = 0
    for seed in seeds:
        terms, stay = mc.random_stay(seed)
        a, b = lt.statement(terms, stay), mc.walk(terms, stay)
        different += (a.starts, a.allowed, a.used, a.on_demurrage, a.saved) != (b["starts"], b["allowed"], b["used"], b["late"], b["saved"])
        if a.on_demurrage:
            late += 1
            c = correct_claim(terms, stay)
            false_alarms += any(cl.check(replace(c, amount=amount), a, terms) for amount in (c.amount, round(c.amount), int(round(c.amount, 2))))      # exact, rounded, and with the cents cut off
    return dict(stays=len(seeds), different=different, on_demurrage=late, correct_claims=late, false_alarms=false_alarms)


def published_results() -> dict:
    return published.results()
