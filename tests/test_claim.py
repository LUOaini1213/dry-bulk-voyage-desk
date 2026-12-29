"""Planted errors are found under their own name, correct claims raise nothing, and the amounts add up."""
import random
from dataclasses import replace

import pytest

from desk import cases, laytime as lt
from desk.claim import Claim, by_cause as money_by_cause, check, rounding, too_much
from desk.minute_count import random_stay
from desk.published import EXAMPLES
from desk.study import correct_claim

LOAD = lt.statement(cases.LOAD_TERMS, cases.LOAD)


def by_cause(claim, s=LOAD, terms=cases.LOAD_TERMS):
    return money_by_cause(check(claim, s, terms))


@pytest.mark.parametrize("claim", cases.CLAIMS, ids=lambda c: c.name)
def test_planted_errors(claim):
    found = by_cause(claim)
    assert found == {k: pytest.approx(v, abs=0.01) for k, v in cases.PLANTED[claim.name].items()}
    assert sum(found.values()) == pytest.approx(claim.amount - 27000, abs=0.02)


def test_each_difference_names_period_and_ground():
    rain = check(cases.CLAIMS[1], LOAD, cases.LOAD_TERMS)
    assert [(x.start, x.end, x.minutes) for x in rain] == [(cases.t(9, 9), cases.t(9, 15), 360), (cases.t(13, 2), cases.t(13, 7), 300)]
    assert all("rain in the statement of facts" in x.rests_on for x in rain)
    late = check(cases.CLAIMS[5], LOAD, cases.LOAD_TERMS)
    assert [(x.start, x.minutes) for x in late] == [(cases.t(15, 10), -360)] and "Definition 30" in late[0].rests_on


def test_correct_claims_raise_nothing():
    for n in (1, 2, 3):                                             # the published stays that end on demurrage
        _, terms, stay, _, _ = EXAMPLES[n]
        assert check(correct_claim(terms, stay), lt.statement(terms, stay), terms) == []
    late = 0
    for seed in range(200, 280):
        terms, stay = random_stay(seed)
        s = lt.statement(terms, stay)
        if s.on_demurrage:
            late += 1
            assert check(correct_claim(terms, stay), s, terms) == [], seed
    assert late > 15


def by_day(changes=None, **k):
    """The load port claim as claims usually look: one line a day. Hours typed by hand from docs/by_hand.md."""
    hours = {7: 0, 8: 18, 9: 18, 10: 8, 11: 24, 12: 0, 13: 19, 14: 24, 15: 24, 16: 9} | (changes or {})
    periods = tuple((cases.t(d, *((15, 30) if d == 7 else (0, 0))), cases.t(16, 9) if d == 16 else cases.t(d + 1, 0), h * 60) for d, h in hours.items())
    total = sum(m for _, _, m in periods)
    return Claim("by day", 108 * 60, 18000, periods, total, total - 108 * 60, (total / 60 - 108) / 24 * 18000)


@pytest.mark.parametrize("changes, name, hours", [
    ({9: 24}, "Rain counted as laytime", 6),                        # Saturday begins with work; the rain is in the middle of the day
    ({13: 24}, "Rain counted as laytime", 5),
    ({10: 24}, "Sunday or holiday counted", 16),
    ({12: 24}, "Sunday or holiday counted", 24),
    ({8: 20}, "Ship's own time counted", 2),                        # Friday holds four hours before laytime and two of shifting
    ({8: 22}, "Laytime started too early", 4),
    ({8: 24}, "Several reasons possible", 6),
    ({9: 20}, "Rain counted as laytime", 2),                        # part of the rain
    ({15: 18}, "Exception taken after demurrage began", -6),
    ({11: 20}, "Time that counts was left out", -4),
    ({11: 25}, "More time than the period has", 1),
])
def test_claims_by_whole_days(changes, name, hours):
    found = check(by_day(changes), LOAD, cases.LOAD_TERMS)
    assert [(x.cause, x.minutes) for x in found] == [(name, hours * 60)] and found[0].money == pytest.approx(hours / 24 * 18000)


def test_a_correct_claim_by_whole_days_raises_nothing():
    assert check(by_day(), LOAD, cases.LOAD_TERMS) == []


def test_what_a_difference_rests_on():
    rests = lambda *a: check(by_day(*a), LOAD, cases.LOAD_TERMS)[0].rests_on
    assert "length of the period" in rests({11: 25}) and "definition 22" in check(replace(cases.CLAIMS[0], periods=tuple((a, b, 0 if a == cases.t(10, 8) else m) for a, b, m in cases.CLAIMS[0].periods)), LOAD, cases.LOAD_TERMS)[0].rests_on


def test_rules_are_quoted_by_the_right_definition():
    """Hour for hour is 16 to 18; 15 takes off a share. Shifting is not the owner's fault, so 30 alone does not carry it."""
    rests = lambda *a: check(by_day(*a), LOAD, cases.LOAD_TERMS)[0].rests_on
    assert "definitions 16 to 18" in rests({9: 24}) and "charter party" in rests({8: 20})


def test_a_claim_for_time_before_and_after_the_log():
    early, late = (cases.t(6, 0), cases.t(7, 0), 600), (cases.t(16, 9), cases.t(17, 0), 300)
    c = by_day()
    found = check(replace(c, periods=(early, *c.periods, late), counted=c.counted + 900, on_demurrage=c.on_demurrage + 900, amount=(c.on_demurrage + 900) / 1440 * 18000), LOAD, cases.LOAD_TERMS)
    assert [(x.cause, x.minutes) for x in found] == [("Time outside the statement of facts", 600), ("Time outside the statement of facts", 300)]


def test_a_day_listed_twice():
    c = by_day()
    assert by_cause(replace(c, periods=c.periods + c.periods[2:3], counted=c.counted + 18 * 60, on_demurrage=c.on_demurrage + 18 * 60, amount=54 / 24 * 18000)) == {"Periods missing or listed twice": 13500}


@pytest.mark.parametrize("off, flagged", [(0.33, False), (-0.67, False), (0.996, False), (-0.996, False), (1, True), (-1, True), (1.5, True)])
def test_below_one_dollar_is_rounding(off, flagged):
    c = replace(cases.CLAIMS[0], amount=27000 + off)
    assert by_cause(c) == ({"Amount is not time x rate": off} if flagged else {})
    assert rounding(c, LOAD, cases.LOAD_TERMS) == pytest.approx(0 if flagged else off)


def test_correct_claims_in_whole_dollars_raise_nothing():
    _, terms, stay, _, _ = EXAMPLES[3]                              # 73,666.67 USD
    s, c = lt.statement(terms, stay), correct_claim(terms, stay)
    for amount in (73667, 73666, 73667.4):
        assert check(replace(c, amount=amount), s, terms) == [] and rounding(replace(c, amount=amount), s, terms) == pytest.approx(amount - c.amount)
    assert [x.cause for x in check(replace(c, amount=73668), s, terms)] == ["Amount is not time x rate"]


def test_the_rule_holds_for_each_line_and_a_small_line_does_not_hide_another():
    c = replace(cases.CLAIMS[1], amount=cases.CLAIMS[1].amount + 0.4)                            # rain counted, and the total rounded
    assert by_cause(c) == {"Rain counted as laytime": 8250} and rounding(c, LOAD, cases.LOAD_TERMS) == pytest.approx(0.4)
    c = replace(cases.CLAIMS[0], rate=18000.5, amount=27000.75)                                  # half a dollar a day, for a day and a half
    assert by_cause(c) == {} and by_cause(replace(c, rate=18001, amount=27001.5)) == {"Wrong demurrage rate": 1.5}
    assert by_cause(replace(cases.CLAIMS[0], periods=tuple((a, b, m + (a == cases.t(9, 9))) for a, b, m in cases.CLAIMS[0].periods),
                            counted=144 * 60 + 1, on_demurrage=36 * 60 + 1, amount=27012.5)) == {"Rain counted as laytime": 12.5}   # one minute is more than a dollar


def test_the_published_example_with_the_extra_day_is_caught():
    _, terms, stay, minutes, money = EXAMPLES[3]
    s, c = lt.statement(terms, stay), correct_claim(terms, stay)
    found = check(replace(c, counted=c.counted + 1440, on_demurrage=minutes, amount=76066.67), s, terms)
    assert [(x.cause, x.minutes, round(x.money, 2)) for x in found] == [("Lines added up wrongly", 1440, 2400.0)]


def test_an_early_end_of_laytime_pulls_the_next_sunday_in():
    """Friday and Saturday are worked, with two hours of rain. Laytime then stands at 2 hours over Sunday."""
    day = lambda n, h=0: cases.t(n, h)
    terms = lt.Terms(2000, 1000, 24000, sundays=lt.SHEX, turn_hours=0, office_hours=False)
    stay = lt.Stay(day(8), ((day(8), lt.WORKING, ""), (day(8, 6), lt.RAIN, ""), (day(8, 8), lt.WORKING, "")), day(11, 12))
    s = lt.statement(terms, stay)
    assert s.expires == day(11, 2) and s.on_demurrage == 600
    c = correct_claim(terms, stay)
    rain = {day(8, 6): 120, day(10): 1440}                          # rain counted, so laytime ends on Saturday midnight and Sunday is demurrage
    periods = tuple((a, b, rain.get(a, m)) for a, b, m in c.periods)
    wrong = replace(c, periods=periods, counted=c.counted + 1560, on_demurrage=c.on_demurrage + 1560, amount=(c.on_demurrage + 1560) / 1440 * 24000)
    assert by_cause(wrong, s, terms) == {"Rain counted as laytime": 2000, "Sunday or holiday counted": 24000}


def test_errors_in_the_head_of_the_claim():
    c = cases.CLAIMS[0]
    assert by_cause(replace(c, allowed=96 * 60, on_demurrage=48 * 60, amount=36000)) == {"Laytime allowed is wrong": 9000}
    assert by_cause(replace(c, on_demurrage=48 * 60, amount=36000)) == {"Laytime allowed taken off wrongly": 9000}
    short = replace(c, periods=c.periods[:-1], counted=c.counted - 540, on_demurrage=c.on_demurrage - 540, amount=27 / 24 * 18000)
    assert by_cause(short) == {"Periods missing or listed twice": -6750}


def test_no_demurrage_is_due_where_time_was_saved():
    terms, stay = cases.DISCHARGE_TERMS, cases.DISCHARGE
    s, c = lt.statement(terms, stay), correct_claim(terms, stay)
    everything = tuple((a, b, lt.minutes(a, b)) for a, b, _ in c.periods)
    total = sum(m for _, _, m in everything)
    wrong = replace(c, periods=everything, counted=total, on_demurrage=total - c.allowed, amount=(total - c.allowed) / 1440 * 18000)
    found = by_cause(wrong, s, terms)
    assert found["Time was saved here: no demurrage below zero"] == -9000 and found["Ship's own time counted"] == pytest.approx(4 / 24 * 18000, abs=0.01)
    assert sum(found.values()) == pytest.approx(wrong.amount, abs=0.05) and too_much(wrong, s) == wrong.amount


def test_differences_always_add_up():
    for seed in range(300, 400):
        r = random.Random(seed)
        terms, stay = random_stay(seed)
        s, c = lt.statement(terms, stay), correct_claim(terms, stay)
        periods = tuple((a, b, r.choice((m, m, m, 0, lt.minutes(a, b)))) for a, b, m in c.periods)[r.randint(0, 1):]
        wrong = Claim("random", c.allowed + r.choice((0, 0, 60)), c.rate + r.choice((0, 500)), periods, sum(m for _, _, m in periods) + r.choice((0, 1440)), r.randint(0, 9000), r.randint(0, 90000))
        assert sum(x.money for x in check(wrong, s, terms)) + rounding(wrong, s, terms) == pytest.approx(too_much(wrong, s), abs=1e-6), seed
