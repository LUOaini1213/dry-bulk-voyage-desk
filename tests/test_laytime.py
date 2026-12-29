"""Laytime at the edges, the two cases by hand, and a second program on random stays."""
from dataclasses import replace
from datetime import date, datetime, timedelta

import pytest

from desk import cases
from desk import laytime as lt
from desk.laytime import IDLE, RAIN, SHEX, SHEX_UU, SHINC, SHIP, WORKING, Stay, Terms, statement
from desk.minute_count import random_stay, walk

H = 60


def d(day, hour=0, minute=0):
    return datetime(2027, 1, day, hour, minute)                     # 3, 10, 17, 24 January 2027 are Sundays


def terms(days=2, **k):
    return Terms(**(dict(cargo_t=days * 1000, rate_t_day=1000, demurrage=24000, sundays=SHEX, turn_hours=0, office_hours=False) | k))


def stay(first, last, *facts):
    return Stay(first, tuple((t, s, "") for t, s in (facts or ((first, WORKING),))), last)


def test_load_port_by_hand():
    """docs/by_hand.md, part 2"""
    s = statement(cases.LOAD_TERMS, cases.LOAD)
    assert (s.notice_counts, s.starts, s.expires) == (d(7, 16), d(8, 4), d(14, 21))
    per_day = {}
    for x in s.lines:
        per_day[x.start.day] = per_day.get(x.start.day, 0) + (x.laytime + x.demurrage) / H
    assert per_day == {7: 0, 8: 18, 9: 18, 10: 8, 11: 24, 12: 0, 13: 19, 14: 24, 15: 24, 16: 9}
    assert (s.allowed, s.used, s.on_demurrage, s.saved, s.amount) == (108 * H, 108 * H, 36 * H, 0, 27000)


def test_discharge_port_by_hand():
    """docs/by_hand.md, part 3"""
    s = statement(cases.DISCHARGE_TERMS, cases.DISCHARGE)
    assert (s.starts, s.allowed, s.used, s.saved, s.on_demurrage, s.amount) == (d(25, 13), 144 * H, 132 * H, 12 * H, 0, -4500)


@pytest.mark.parametrize("late, demurrage, saved", [(0, 0, 0), (1, 1, 0), (-1, 0, 1)])
def test_finished_exactly_on_time(late, demurrage, saved):
    s = statement(terms(), stay(d(4), d(6) + timedelta(minutes=late)))
    assert (s.on_demurrage, s.saved, s.expires) == (demurrage, saved, d(6))
    assert s.amount == pytest.approx(demurrage * 24000 / 1440 - saved * 12000 / 1440)


def test_rain_before_and_after_laytime_has_run_out():
    s = statement(terms(), stay(d(4), d(7), (d(4), WORKING), (d(4, 6), RAIN), (d(4, 10), WORKING), (d(6, 8), RAIN), (d(6, 14), WORKING)))
    assert s.expires == d(6, 4)                                     # four hours of rain moved the end from midnight to 04:00
    assert s.on_demurrage == 20 * H                                 # the six hours of rain on the 6th are paid
    assert [x.reason for x in s.lines if x.state == RAIN] == ["Rain", "On demurrage, no exceptions"]


def test_rain_counts_if_the_terms_do_not_except_it():
    s = statement(terms(rain_excepted=False), stay(d(4), d(5), (d(4), RAIN), (d(4, 12), WORKING)))
    assert s.used == 24 * H


def test_laytime_runs_out_on_saturday_midnight_then_sunday_is_paid():
    s = statement(terms(), stay(d(8), d(11)))                       # Friday and Saturday are the two days, Sunday the 10th follows
    assert s.expires == d(10) and s.on_demurrage == 24 * H


def test_laytime_with_a_minute_left_stands_still_on_sunday():
    s = statement(terms(), stay(d(8, 0, 1), d(11, 1)))
    assert s.expires == d(11, 0, 1) and s.on_demurrage == 59


@pytest.mark.parametrize("rule, counted", [(SHEX, 0), (SHEX_UU, 5), (SHINC, 24)])
def test_work_on_a_sunday(rule, counted):
    s = statement(terms(5, sundays=rule), stay(d(10), d(11), (d(10), IDLE), (d(10, 8), WORKING), (d(10, 13), RAIN), (d(10, 14), IDLE)))
    assert s.used == counted * H - (H if rule == SHINC else 0)      # one hour of rain


def test_a_holiday_is_treated_like_a_sunday():
    for rule, counted in ((SHEX, 0), (SHEX_UU, 24), (SHINC, 24)):
        assert statement(terms(5, sundays=rule, holidays=(date(2027, 1, 5),)), stay(d(5), d(6))).used == counted * H


def test_time_lost_by_the_ship_never_counts():
    s = statement(terms(1), stay(d(4), d(6), (d(4), WORKING), (d(4, 6), SHIP), (d(4, 9), WORKING), (d(5, 10), SHIP), (d(5, 15), WORKING)))
    assert s.expires == d(5, 3) and s.on_demurrage == (7 + 9) * H


@pytest.mark.parametrize("notice, counts, turn12, noon", [
    (d(9, 14, 20), d(11, 8), d(11, 20), d(11, 13)),                 # Saturday afternoon: counts from Monday 08:00
    (d(9, 12, 0), d(9, 12), d(10, 0), d(9, 13)),                    # Saturday 12:00: the office is just still open
    (d(9, 12, 1), d(11, 8), d(11, 20), d(11, 13)),
    (d(10, 9), d(11, 8), d(11, 20), d(11, 13)),                     # Sunday
    (d(8, 16), d(8, 16), d(9, 4), d(9, 8)),                         # Friday afternoon: Saturday is a working day
    (d(8, 17, 1), d(9, 8), d(9, 20), d(9, 13)),                     # Friday evening
    (d(7, 6), d(7, 8), d(7, 20), d(7, 13)),                         # before the office opens
    (d(16, 13), d(19, 8), d(19, 20), d(19, 13)),                    # Saturday afternoon before a holiday on Monday the 18th
    (d(16, 11), d(16, 11), d(16, 23), d(16, 13)),
])
def test_when_the_notice_counts_and_laytime_starts(notice, counts, turn12, noon):
    t = terms(office_hours=True, turn_hours=12, holidays=(date(2027, 1, 18),))
    assert lt.notice_counts_from(notice, t) == counts
    assert lt.laytime_starts(counts, t) == turn12
    assert lt.laytime_starts(counts, replace(t, start_rule="noon rule")) == noon


def test_notice_at_any_hour():
    assert lt.notice_counts_from(d(10, 3), terms()) == d(10, 3)


def test_work_before_laytime_starts():
    facts = (d(7, 6), IDLE), (d(7, 10), WORKING), (d(8, 0), IDLE)
    for before, counted in ((False, 24), (True, 38)):
        s = statement(terms(5, turn_hours=18, used_before_start=before), stay(d(7, 6), d(9), *facts))
        assert s.starts == d(8) and s.used == counted * H
    s = statement(terms(5, turn_hours=30, used_before_start=True), stay(d(10, 6), d(12)))   # work on a Sunday, SHEX without "unless used"
    assert s.used == 24 * H


def test_despatch_on_laytime_saved_and_on_all_time_saved():
    done = stay(d(8), d(9, 12))                                     # finished Saturday noon, 12 hours of laytime left, all of them on Saturday
    assert statement(terms(), done).saved == 12 * H
    early = stay(d(8), d(8, 12))                                    # finished Friday noon: 36 hours left, 12 on Friday and 24 on Saturday
    assert statement(terms(), early).saved == 36 * H
    late = stay(d(9), d(9, 12))                                     # finished Saturday noon: 36 hours left, 12 on Saturday and 24 on Monday
    assert statement(terms(), late).saved == 36 * H and statement(terms(all_time_saved=True), late).saved == 60 * H
    assert statement(terms(), late).amount == -18000 and statement(terms(despatch_share=1), late).amount == -36000


def test_finished_before_laytime_starts():
    s = statement(terms(turn_hours=48, all_time_saved=True), stay(d(4), d(5)))
    assert s.used == 0 and s.saved == 48 * H and s.lines[-1].start >= d(6)


def test_laytime_allowed_is_kept_in_whole_minutes():
    assert statement(Terms(8782.90, 1500, 2400), cases.LOAD).allowed == (5 * 24 + 20) * H + 32


def test_half_a_minute_goes_up_as_in_the_workbook():
    t = Terms(36025, 8000, 14400, sundays=SHINC, turn_hours=0)      # 4.503125 days = 6484.5 minutes
    s = statement(t, stay(d(4, 8), d(9, 8)))
    assert (s.allowed, s.on_demurrage, s.amount) == (6485, 715, 7150) and walk(t, stay(d(4, 8), d(9, 8)))["allowed"] == 6485


def test_a_log_that_would_give_a_wrong_time_sheet_is_refused():
    late = Stay(d(4, 8), ((d(4, 20), WORKING, ""),), d(6, 8))       # laytime starts at 08:00, the log at 20:00: twelve hours would be lost
    mixed = stay(d(4, 8), d(6), (d(4, 8), IDLE), (d(5), WORKING), (d(4, 20), RAIN))
    for bad, why in ((late, "begins after laytime starts"), (mixed, "not in order")):
        with pytest.raises(ValueError, match=why):
            statement(terms(), bad)
    assert statement(terms(turn_hours=12), late).starts == d(4, 20)  # begins with laytime: nothing is lost


def test_a_longer_stay_by_hand():
    """Noon rule, work before the start, rain on a worked Sunday, a holiday, then breakdown, rain and a Sunday on demurrage."""
    t = Terms(24000, 8000, 20000, sundays=SHEX_UU, start_rule="noon rule", used_before_start=True, holidays=(date(2027, 1, 11),))
    s = statement(t, Stay(d(8, 13, 30), tuple((a, b, "") for a, b in (
        (d(8, 13), IDLE), (d(8, 20), WORKING), (d(9, 18), RAIN), (d(9, 21), WORKING), (d(10), IDLE), (d(10, 6), WORKING), (d(10, 9), RAIN), (d(10, 10, 30), WORKING),
        (d(10, 14), IDLE), (d(12), WORKING), (d(14, 5), SHIP), (d(14, 9, 45), WORKING), (d(15, 2), RAIN), (d(15, 12), WORKING))), d(18, 2, 10)))
    # Fri 4 h, Sat 21 h, Sun 6.5 h, Mon holiday, Tue 24 h, Wed 16.5 h = 72 h; then 7.5 + 19.25 + 24 + 24 + 24 + 2:10 h
    assert (s.starts, s.expires, s.on_demurrage, round(s.amount, 2)) == (d(9, 8), d(13, 16, 30), 100 * H + 55, 84097.22)


def test_lines_cover_the_whole_stay_and_break_where_something_changes():
    for seed in range(20):
        t, st = random_stay(seed)
        s = statement(t, st)
        assert s.lines[0].start == st.facts[0][0] and all(a.end == b.start for a, b in zip(s.lines, s.lines[1:]))
        assert sum(x.laytime for x in s.lines) == s.used <= s.allowed
        assert s.on_demurrage == 0 or s.saved == 0


def test_a_second_program_gives_the_same_on_random_stays():
    for seed in range(1000, 1080):
        a, b = statement(*random_stay(seed)), walk(*random_stay(seed))
        assert (a.starts, a.allowed, a.used, a.on_demurrage, a.saved) == (b["starts"], b["allowed"], b["used"], b["late"], b["saved"]), seed
