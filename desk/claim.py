"""Compare a demurrage claim from the other side with the own time sheet, period by period.

Demurrage time is all time that counts, less laytime allowed. So every difference can be priced on its own,
and the differences add up to the whole difference.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .laytime import DAY, Statement, Terms, minutes

LEFT_OUT = ("Time that counts was left out", "Statement of facts: the time was not interrupted")
TOO_LONG = ("More time than the period has", "Statement of facts: length of the period")
OUTSIDE = ("Time outside the statement of facts", "Statement of facts: it does not cover this period")
SEVERAL = ("Several reasons possible", "Own time sheet: more than one kind of time in this period does not count; look at its lines")
# reason in the own time sheet: (name if the claim counts more, name if it counts less, what it rests on), for a period of one line; see cause()
CAUSES = {
    "Before laytime starts": ("Laytime started too early", LEFT_OUT[0], "Laytime clause: notice and turn time"),
    "Rain": ("Rain counted as laytime", LEFT_OUT[0], "Weather working days, definitions 16 to 18; rain in the statement of facts"),
    "Sunday": ("Sunday or holiday counted", LEFT_OUT[0], "Sundays and holidays excepted, definitions 19 and 22"),
    "Holiday": ("Sunday or holiday counted", LEFT_OUT[0], "Sundays and holidays excepted, definitions 19 and 22"),
    "Ship's own time": ("Ship's own time counted", LEFT_OUT[0], "Breakdown: definition 30. Shifting: left out by the charter party"),
    "On demurrage": ("More time than the period has", "Exception taken after demurrage began", "Definition 30: laytime exceptions do not apply on demurrage"),
    "On demurrage, no exceptions": ("More time than the period has", "Exception taken after demurrage began", "Definition 30: laytime exceptions do not apply on demurrage"),
    "Counts": ("More time than the period has", *LEFT_OUT),
    "Sunday, worked": ("More time than the period has", LEFT_OUT[0], "Unless used: hours worked count, definition 22"),
    "Holiday, worked": ("More time than the period has", LEFT_OUT[0], "Unless used: hours worked count, definition 22"),
    "Worked before laytime starts": ("More time than the period has", LEFT_OUT[0], "Laytime clause: time used before laytime starts counts, definition 21"),
}
ONE_DOLLAR = 0.999999                            # one dollar, less the last digits a computer may lose
ROUNDING = "Rounding: lines below one dollar", "Accepted: claims are often made out in whole dollars"
DOES_NOT_COUNT = ("Before laytime starts", "Rain", "Sunday", "Holiday", "Ship's own time")
HEAD = {
    "missing": ("Periods missing or listed twice", "Statement of facts: the claim's periods do not cover the stay exactly once"),
    "allowed": ("Laytime allowed is wrong", "Cargo tonnes and rate in the charter party"),
    "adding": ("Lines added up wrongly", "Arithmetic: sum of the claim's own lines"),
    "taking": ("Laytime allowed taken off wrongly", "Arithmetic: time counted less time allowed"),
    "rate": ("Wrong demurrage rate", "Demurrage rate in the charter party"),
    "amount": ("Amount is not time x rate", "Arithmetic; part of a day counts pro rata, definition 8"),
    "zero": ("Time was saved here: no demurrage below zero", "Own time sheet; despatch is settled on its own"),
}


@dataclass(frozen=True)
class Claim:
    name: str
    allowed: int                                 # minutes
    rate: float                                  # USD per day
    periods: tuple                               # (from, to, minutes counted)
    counted: int                                 # total time counted, as the claim states it
    on_demurrage: int                            # minutes, as the claim states it
    amount: float


@dataclass(frozen=True)
class Difference:
    cause: str
    start: datetime | None                       # None for the head of the claim
    end: datetime | None
    minutes: int                                 # claim less own
    money: float
    rests_on: str


def counted_until(s: Statement, t: datetime) -> int:
    """Own minutes that count (laytime or demurrage) from arrival to t."""
    return sum(min(x.minutes, max(0, minutes(x.start, t))) for x in s.lines if x.laytime or x.demurrage)


def cause(s: Statement, start: datetime, end: datetime, claimed: int, own: int) -> tuple[str, str]:
    """Name of a difference and what it rests on. A period can be a whole day with rain, work and a shifting in it,
    so the name comes from the time inside the period that does not count, not from its first line alone."""
    start, end = max(start, s.lines[0].start), max(end, s.lines[0].start)
    reason = [x.reason for x in s.lines if x.start <= start][-1]                  # own line in which the period starts
    if claimed < own:
        if counted_until(s, start) >= s.allowed:
            return CAUSES["On demurrage"][1:]
        return LEFT_OUT[0], CAUSES[reason][2] if "worked" in reason.lower() else LEFT_OUT[1]
    if end <= start:
        return OUTSIDE
    if claimed > minutes(start, end):
        return TOO_LONG
    not_counted = {}
    for x in s.lines:
        overlap = minutes(max(x.start, start), min(x.end, end))
        if overlap > 0 and x.reason in DOES_NOT_COUNT:
            name = CAUSES[x.reason][0], CAUSES[x.reason][2]
            not_counted[name] = not_counted.get(name, 0) + overlap
    if not not_counted:
        return OUTSIDE
    fits = list(not_counted) if len(not_counted) == 1 else [k for k, m in not_counted.items() if m == claimed - own]
    return fits[0] if len(fits) == 1 else SEVERAL


def pieces(claim: Claim, s: Statement, terms: Terms) -> list[Difference]:
    """Every difference between the claim and the own time sheet, however small."""
    per_minute = terms.demurrage / DAY
    out = []

    def head(key, mins, money):
        if mins or money:
            out.append(Difference(HEAD[key][0], None, None, mins, money, HEAD[key][1]))

    covered = 0
    for start, end, claimed in claim.periods:
        own = counted_until(s, end) - counted_until(s, start)
        covered += own
        if claimed != own:
            name, rests_on = cause(s, start, end, claimed, own)
            out.append(Difference(name, start, end, claimed - own, (claimed - own) * per_minute, rests_on))
    own_counted = s.used + s.on_demurrage
    listed = sum(c for _, _, c in claim.periods)
    missing, allowed, adding = covered - own_counted, s.allowed - claim.allowed, claim.counted - listed
    taking = claim.on_demurrage - (claim.counted - claim.allowed)
    head("missing", missing, missing * per_minute)
    head("allowed", allowed, allowed * per_minute)
    head("adding", adding, adding * per_minute)
    head("taking", taking, taking * per_minute)
    head("rate", 0, claim.on_demurrage / DAY * (claim.rate - terms.demurrage))
    head("amount", 0, claim.amount - claim.on_demurrage / DAY * claim.rate)
    zero = min(0, own_counted - s.allowed)
    head("zero", zero, zero * per_minute)
    return out


def matters(x: Difference) -> bool:
    """Below one dollar a line is rounding: many claims are made out in whole dollars."""
    return abs(x.money) >= ONE_DOLLAR


def check(claim: Claim, s: Statement, terms: Terms) -> list[Difference]:
    """The differences worth a question to the other side."""
    return [x for x in pieces(claim, s, terms) if matters(x)]


def rounding(claim: Claim, s: Statement, terms: Terms) -> float:
    """What the lines below one dollar come to. It is shown, not called an error."""
    return sum(x.money for x in pieces(claim, s, terms) if not matters(x))


def too_much(claim: Claim, s: Statement) -> float:
    """Claimed amount less own demurrage. The differences of check() and rounding() add up to this."""
    return claim.amount - max(0.0, s.amount)


def by_cause(differences: list[Difference]) -> dict[str, float]:
    """Money per cause, rounded once."""
    out = {}
    for x in differences:
        out[x.cause] = out.get(x.cause, 0) + x.money
    return {k: round(v, 2) for k, v in out.items()}
