"""Examples made by others. The marks were set in docs/design.md before the program was written."""
import pytest

from desk import published as p
from desk.laytime import statement


@pytest.mark.parametrize("example", [p.cement, p.coal])
def test_voyages_within_half_a_percent(example):
    for name, (theirs, ours) in example().items():
        assert ours == pytest.approx(theirs, rel=0.005), name


@pytest.mark.parametrize("n", [1, 2, 4, 5, 6])
def test_laytime_to_the_minute_and_the_dollar(n):
    _, terms, stay, minutes, money = p.EXAMPLES[n]
    s = statement(terms, stay)
    assert p.signed(s) == minutes and s.amount == pytest.approx(money, abs=0.5)


def test_example_3_differs_by_the_day_that_was_counted_twice():
    _, terms, stay, minutes, money = p.EXAMPLES[3]
    s = statement(terms, stay)
    assert minutes - p.signed(s) == 1440 and money - s.amount == pytest.approx(2400, abs=0.5)
    # the published time is even longer than the whole time from the end of laytime to completion
    assert s.expires < stay.completed and minutes > (stay.completed - s.expires).total_seconds() / 60
    waiting = [x for x in s.lines if s.expires.date() < x.start.date() and x.end <= stay.facts[1][0]]
    assert sum(x.demurrage for x in waiting) == (25 * 24 + 7) * 60  # the source has 26 days 7 hours
