"""A second way to reckon laytime: walk through the stay minute by minute. Slow and simple, shares no code with laytime.py.

It also makes random stays, so that the two ways can be compared on cases nobody chose.
"""
from __future__ import annotations

import random
from datetime import date, datetime, timedelta

from .laytime import IDLE, RAIN, SHEX, SHEX_UU, SHINC, SHIP, WORKING, Stay, Terms

MINUTE = timedelta(minutes=1)


def first_minute(terms: Terms, notice: datetime) -> datetime:
    """When laytime starts."""
    rest = lambda t: t.isoweekday() == 7 or t.date() in terms.holidays
    clock = lambda t: t.hour * 60 + t.minute
    t = notice
    if terms.office_hours:
        while rest(t) or not terms.opens <= clock(t) <= (terms.saturday_closes if t.isoweekday() == 6 else terms.closes):
            t += MINUTE
    if terms.start_rule == "turn time":
        for _ in range(round(terms.turn_hours * 60)):
            t += MINUTE
        return t
    if clock(t) > 720:
        t += MINUTE
        while rest(t) or t.date() == notice.date() or clock(t) != terms.after_afternoon_notice:
            t += MINUTE
        return t
    while clock(t) != terms.after_morning_notice:
        t += MINUTE
    return t


def walk(terms: Terms, stay: Stay) -> dict:
    """Minutes allowed, used, on demurrage and saved, and for every minute up to completion whether it counted."""
    allowed, starts = int(round(terms.cargo_t * 1440 / terms.rate_t_day, 6) + 0.5), first_minute(terms, stay.notice)
    used = late = saved_all = saved_laytime = 0
    counted, t, k = [], stay.facts[0][0], 0
    while t < stay.completed:
        while k + 1 < len(stay.facts) and stay.facts[k + 1][0] <= t:
            k += 1
        state = stay.facts[k][1]
        if used == allowed:                      # on demurrage: only the ship's own time is left out
            ok = state != SHIP
            late += ok
        else:
            ok = state != SHIP and not (state == RAIN and terms.rain_excepted)
            if t < starts:
                ok = ok and terms.used_before_start and state == WORKING
            if terms.sundays != SHINC and (t.isoweekday() == 7 or t.date() in terms.holidays):
                ok = ok and terms.sundays == SHEX_UU and state == WORKING
            used += ok
        counted.append(ok)
        t += MINUTE
    left = allowed - used
    while left:
        if t >= starts:
            saved_all += 1
            if terms.sundays == SHINC or not (t.isoweekday() == 7 or t.date() in terms.holidays):
                saved_laytime += 1
                left -= 1
        t += MINUTE
    return dict(starts=starts, allowed=allowed, used=used, late=late, saved=saved_all if terms.all_time_saved else saved_laytime, counted=counted)


def random_stay(seed: int) -> tuple[Terms, Stay]:
    r = random.Random(seed)
    arrived = datetime(2027, 1, r.randint(1, 14), r.randint(0, 23), r.choice((0, 0, 30, r.randint(0, 59))))
    notice = arrived + timedelta(minutes=r.choice((0, 30, r.randint(0, 600))))
    facts, t, last = [], arrived, None
    for _ in range(r.randint(4, 18)):
        last = r.choice([s for s in (IDLE, WORKING, WORKING, RAIN, SHIP) if s != last])
        facts.append((t, last, ""))
        t += timedelta(minutes=r.choice((60 * r.randint(1, 20), r.randint(5, 1500))))
    terms = Terms(cargo_t=r.randint(5000, 50000), rate_t_day=r.choice((3000, 5000, 8000, 12000)), demurrage=r.choice((9000, 14000, 21000)),
                  sundays=r.choice((SHINC, SHEX, SHEX_UU)), rain_excepted=r.random() < 0.8, start_rule=r.choice(("turn time", "noon rule")),
                  turn_hours=r.choice((0, 6, 12, 24)), office_hours=r.random() < 0.7, used_before_start=r.random() < 0.5, all_time_saved=r.random() < 0.5,
                  holidays=tuple(date(2027, 1, d) for d in r.sample(range(1, 29), r.randint(0, 2))))
    return terms, Stay(notice, tuple(facts), t)
