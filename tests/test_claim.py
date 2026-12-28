"""Planted errors are found under their own name, correct claims raise nothing, and the amounts add up."""
import random
from dataclasses import replace

import pytest

from desk import cases, laytime as lt
from desk.claim import Claim, by_cause as money_by_cause, check, too_much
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
    assert sum(found.values()) == pytest.approx(claim.amount - 21000, abs=0.02)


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


def test_a_claim_in_whole_dollars_or_with_a_cent_of_rounding_is_correct():
    c = cases.CLAIMS[0]
    assert check(replace(c, amount=21000.004), LOAD, cases.LOAD_TERMS) == []
    assert by_cause(replace(c, amount=21001)) == {"Amount is not time x rate": 1}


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
    assert by_cause(replace(c, allowed=96 * 60, on_demurrage=48 * 60, amount=28000)) == {"Laytime allowed is wrong": 7000}
    assert by_cause(replace(c, on_demurrage=48 * 60, amount=28000)) == {"Laytime allowed taken off wrongly": 7000}
    short = replace(c, periods=c.periods[:-1], counted=c.counted - 540, on_demurrage=c.on_demurrage - 540, amount=27 / 24 * 14000)
    assert by_cause(short) == {"Time that is not in the claim": -5250}


def test_no_demurrage_is_due_where_time_was_saved():
    terms, stay = cases.DISCHARGE_TERMS, cases.DISCHARGE
    s, c = lt.statement(terms, stay), correct_claim(terms, stay)
    everything = tuple((a, b, lt.minutes(a, b)) for a, b, _ in c.periods)
    total = sum(m for _, _, m in everything)
    wrong = replace(c, periods=everything, counted=total, on_demurrage=total - c.allowed, amount=(total - c.allowed) / 1440 * 14000)
    found = by_cause(wrong, s, terms)
    assert found["Time was saved here: no demurrage below zero"] == -7000 and found["Ship's own time counted"] == pytest.approx(4 / 24 * 14000, abs=0.01)
    assert sum(found.values()) == pytest.approx(wrong.amount, abs=0.05) and too_much(wrong, s) == wrong.amount


def test_differences_always_add_up():
    for seed in range(300, 400):
        r = random.Random(seed)
        terms, stay = random_stay(seed)
        s, c = lt.statement(terms, stay), correct_claim(terms, stay)
        periods = tuple((a, b, r.choice((m, m, m, 0, lt.minutes(a, b)))) for a, b, m in c.periods)[r.randint(0, 1):]
        wrong = Claim("random", c.allowed + r.choice((0, 0, 60)), c.rate + r.choice((0, 500)), periods, sum(m for _, _, m in periods) + r.choice((0, 1440)), r.randint(0, 9000), r.randint(0, 90000))
        assert sum(x.money for x in check(wrong, s, terms)) == pytest.approx(too_much(wrong, s), abs=0.02), seed
