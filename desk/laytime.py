"""Laytime, demurrage and despatch from a statement of facts. All reckoning is in whole minutes.

Numbers in brackets are the definitions of the "Laytime Definitions for Charter Parties 2013".
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta

DAY = 1440
WORKING, RAIN, IDLE, SHIP = "Working", "Rain", "Idle", "Ship"      # what a line of the statement of facts can say
SHINC, SHEX, SHEX_UU = "SHINC", "SHEX", "SHEX UU"                  # Sundays and holidays: included, excepted, excepted unless used


@dataclass(frozen=True)
class Terms:
    cargo_t: float
    rate_t_day: float
    demurrage: float                             # USD per day
    despatch_share: float = 0.5                  # half despatch
    sundays: str = SHEX_UU
    rain_excepted: bool = True                   # weather working days
    start_rule: str = "turn time"                # or "noon rule"
    turn_hours: float = 12
    office_hours: bool = True                    # a notice outside office hours counts from the next opening
    used_before_start: bool = False              # time worked before laytime starts counts
    all_time_saved: bool = False                 # despatch on all time saved (33), otherwise on laytime saved (32)
    holidays: tuple = ()                         # dates
    opens: int = 8 * 60                          # minutes after midnight
    closes: int = 17 * 60
    saturday_closes: int = 12 * 60
    after_morning_notice: int = 13 * 60          # noon rule: same day
    after_afternoon_notice: int = 8 * 60         # noon rule: next working day


@dataclass(frozen=True)
class Stay:
    notice: datetime                             # notice of readiness tendered
    facts: tuple                                 # (from, state, note); each line lasts until the next one
    completed: datetime


@dataclass(frozen=True)
class Line:
    start: datetime
    end: datetime
    state: str
    reason: str
    minutes: int
    laytime: int                                 # minutes that count as laytime
    demurrage: int                               # minutes on demurrage
    saved: int                                   # laytime left over after completion
    left: int                                    # laytime left at the end of the line


@dataclass(frozen=True)
class Statement:
    notice_counts: datetime
    starts: datetime
    allowed: int
    lines: tuple
    expires: datetime | None
    used: int                                    # laytime used until completion
    on_demurrage: int
    saved: int                                   # minutes that earn despatch
    amount: float                                # USD, plus: demurrage to the owner, minus: despatch to the charterer


def working_day(d: date, terms: Terms) -> bool:
    return d.weekday() != 6 and d not in terms.holidays


def next_working_day(d: date, terms: Terms) -> date:
    d += timedelta(days=1)
    while not working_day(d, terms):
        d += timedelta(days=1)
    return d


def at(d: date, minutes: int) -> datetime:
    return datetime(d.year, d.month, d.day) + timedelta(minutes=minutes)


def whole(x: float) -> int:
    """Nearest whole number, a half goes up: as a spreadsheet rounds. Python's round() would turn 6484.5 into 6484."""
    return math.floor(round(x, 6) + 0.5)


def minutes(a: datetime, b: datetime) -> int:
    return whole((b - a).total_seconds() / 60)


def notice_counts_from(notice: datetime, terms: Terms) -> datetime:
    if not terms.office_hours:
        return notice
    d, t = notice.date(), minutes(at(notice.date(), 0), notice)
    closes = terms.saturday_closes if d.weekday() == 5 else terms.closes
    if not working_day(d, terms) or t > closes:
        return at(next_working_day(d, terms), terms.opens)
    return max(notice, at(d, terms.opens))


def laytime_starts(counted: datetime, terms: Terms) -> datetime:
    if terms.start_rule == "turn time":
        return counted + timedelta(minutes=whole(terms.turn_hours * 60))
    d = counted.date()
    if minutes(at(d, 0), counted) <= 12 * 60:
        return at(d, terms.after_morning_notice)
    return at(next_working_day(d, terms), terms.after_afternoon_notice)


def judge(state: str, now: datetime, starts: datetime, done: bool, left: int, terms: Terms) -> tuple[bool, str]:
    """Does time count from `now` on, and why? The order of the questions is the order of the rules in docs/design.md.
    Rain is taken off hour for hour (16 to 18). A plain weather working day (15) would take off a share of the day."""
    rest = "Sunday" if now.weekday() == 6 else "Holiday" if now.date() in terms.holidays else ""
    excepted = bool(rest) and terms.sundays != SHINC
    if done:
        return (not excepted and now >= starts), "After completion"
    if state == SHIP:
        return False, "Ship's own time"
    if left <= 0:
        return True, "On demurrage, no exceptions" if excepted or (state == RAIN and terms.rain_excepted) else "On demurrage"
    if now < starts and not (terms.used_before_start and state == WORKING):
        return False, "Before laytime starts"
    if state == RAIN and terms.rain_excepted:
        return False, "Rain"
    if excepted:
        used = state == WORKING and terms.sundays == SHEX_UU
        return used, rest + ", worked" if used else rest
    return True, "Counts" if now >= starts else "Worked before laytime starts"


def log_fault(stay: Stay, starts: datetime) -> str:
    """What makes a statement of facts useless for the time sheet; empty if nothing does."""
    times = [t for t, _, _ in stay.facts]
    if any(b <= a for a, b in zip(times, times[1:])):
        return "not in order of time"
    if times[0] > starts:
        return "begins after laytime starts"           # the hours in between would be lost without a word
    return ""


def statement(terms: Terms, stay: Stay) -> Statement:
    allowed = whole(terms.cargo_t / terms.rate_t_day * DAY)
    counted = notice_counts_from(stay.notice, terms)
    starts = laytime_starts(counted, terms)
    if fault := log_fault(stay, starts):
        raise ValueError(f"statement of facts: {fault}")
    now, left, lines, expires = stay.facts[0][0], allowed, [], None
    while now < stay.completed or left > 0:
        done = now >= stay.completed
        state = "Completed" if done else [s for t, s, _ in stay.facts if t <= now][-1]
        counts, reason = judge(state, now, starts, done, left, terms)
        ends = [at(now.date(), DAY), stay.completed, starts] + [t for t, _, _ in stay.facts]      # a line ends at midnight or when something changes
        if counts and left > 0:
            ends.append(now + timedelta(minutes=left))                                            # or when laytime runs out
        end = min(t for t in ends if t > now)
        length = minutes(now, end)
        on_laytime = length if counts and left > 0 else 0
        left -= on_laytime
        if on_laytime and left == 0:
            expires = end
        lines.append(Line(now, end, state, reason, length, 0 if done else on_laytime, length if counts and not on_laytime else 0,
                          length if done and now >= starts and (counts or terms.all_time_saved) else 0, left))
        now = end
    used, late, saved = (sum(getattr(x, k) for x in lines) for k in ("laytime", "demurrage", "saved"))
    money = late / DAY * terms.demurrage - saved / DAY * terms.demurrage * terms.despatch_share
    return Statement(counted, starts, allowed, tuple(lines), expires, used, late, saved, money)
