"""The voyage estimate against sums that can be done by hand."""
from dataclasses import replace

import pytest

from desk import cases, decide
from desk.study import MARKET
from desk.voyage import Part, curve, estimate, freight_needed, fuel_at, intake, sea_days, total

SHIP, (A, B, C) = cases.SHIP_H, cases.CARGOES


def test_ten_lines_by_hand():
    """docs/by_hand.md, part 1"""
    parts = [Part("ballast", sea_days(1200, 12.5), 20, 0), Part("loading", 3, 5, 0), Part("laden", sea_days(3000, 12.5), 20, 0), Part("discharging", 3, 5, 0)]
    e = total(parts, 30000, 20, 0.05, 600, 0, 84000)
    assert [p.days for p in e.parts] == [4, 3, 10, 3] and e.days == 20
    assert (e.gross, e.commission, e.fuel_t, e.fuel_cost, e.result, e.tce) == (600000, 30000, 310, 186000, 300000, 15000)


def test_weather_margin_is_extra_time():
    assert sea_days(2880, 12) == 10 and sea_days(2880, 12, 0.05) == pytest.approx(10.5)


def test_fuel_curve_goes_through_both_published_points():
    assert fuel_at(SHIP.laden_curve, 12) == pytest.approx(18) and fuel_at(SHIP.laden_curve, 14) == pytest.approx(26)
    constant, factor = curve(((10, 11), (20, 81)))
    assert (constant, factor) == (1, 0.01)


def test_the_smallest_limit_decides_the_cargo():
    assert [intake(SHIP, c)[1] for c in cases.CARGOES] == ["hold volume", "deadweight", "contract"]
    assert intake(SHIP, B)[0] == 38200 - 2200 and intake(SHIP, C)[0] == 33000 and intake(SHIP, A)[0] == pytest.approx(47125 / 1.35)


def test_parts_of_the_estimate():
    e = estimate(SHIP, B, 788, 999, 0.05)
    days = {p.name: round(p.days, 3) for p in e.parts}
    assert days == {"ballast": 2.202, "waiting to load": 1.5, "loading": 4.5, "laden": 7.966, "canal": 0, "waiting to discharge": 1.5, "discharging": 6}
    assert e.fuel_t == pytest.approx(604 / 288 * 1.05 * 17 + 2185 / 288 * 1.05 * 18 + 10.5 * 3.5 + 3 * 2)
    assert e.gas_oil_t == pytest.approx(0.1 * e.days)
    assert e.result == pytest.approx(36000 * 17.8 * 0.95 - e.fuel_t * 788 - e.gas_oil_t * 999 - 110000)


def test_speeds_of_the_two_legs_are_not_mixed_up():
    slow = estimate(replace(SHIP, ballast_knots=10), C, 788, 999, 0)
    assert slow.parts[0].days == pytest.approx(2223 / 240) and slow.parts[3].days == pytest.approx(4325 / 288)
    assert slow.parts[0].fuel_per_day == pytest.approx(fuel_at(SHIP.ballast_curve, 10)) and slow.parts[3].fuel_per_day == pytest.approx(18)


def test_canal_costs_money_and_time():
    plain, canal = estimate(SHIP, A, 788, 999, 0), estimate(SHIP, replace(A, canal_days=1, canal_cost=200000, other_cost=5000), 788, 999, 0)
    assert canal.days == pytest.approx(plain.days + 1)
    assert plain.result - canal.result == pytest.approx(205000 + 2 * 788 + 0.1 * 999)


def test_trip_back_changes_the_order():
    alone, back = ([r[k] for r in decide.compare(SHIP, cases.CARGOES, MARKET)] for k in ("rank_alone", "rank_back"))
    assert alone == [3, 2, 1] and back == [1, 3, 2]
    a, b = estimate(SHIP, A, 788, 999, 0.05), estimate(SHIP, A, 788, 999, 0.05, back=True)
    assert b.days - a.days == pytest.approx(210 / 288 * 1.05) and a.result - b.result == pytest.approx((b.days - a.days) * (17 * 788 + 0.1 * 999))


@pytest.mark.parametrize("cargo", cases.CARGOES, ids=lambda c: c.name)
@pytest.mark.parametrize("back", [False, True])
def test_freight_needed_put_back_gives_the_target(cargo, back):
    rate = freight_needed(estimate(SHIP, cargo, 788, 999, 0.05, back), cargo.commission, 11000)
    assert estimate(SHIP, replace(cargo, freight=rate), 788, 999, 0.05, back).tce == pytest.approx(11000, abs=0.01)


def test_best_speed_agrees_with_a_fine_search():
    fine = [10 + k / 100 for k in range(401)]
    for level in cases.FUEL_LEVELS:
        assert abs(decide.best_speed(SHIP, A, MARKET, cases.SPEEDS, level) - decide.best_speed(SHIP, A, MARKET, fine, level)) <= 0.5
    best = [decide.best_speed(SHIP, A, MARKET, cases.SPEEDS, k) for k in cases.FUEL_LEVELS]
    assert best == sorted(best, reverse=True) and best[0] > best[-1]                          # dearer fuel, slower ship


def test_what_if_changes_one_thing_each():
    e = {w.name: decide.changed(SHIP, A, MARKET, w) for w in decide.WHAT_IF}
    base = e["as estimated"]
    assert base.tce == pytest.approx(estimate(SHIP, A, 788, 999, 0.05, True).tce)
    assert base.tce - e["fuel 20 % dearer"].tce == pytest.approx(0.2 * base.fuel_cost / base.days)
    assert base.tce - e["freight 10 % lower"].tce == pytest.approx(0.1 * base.net_freight / base.days)
    assert base.tce - e["port costs 20 % higher"].tce == pytest.approx(0.2 * 95000 / base.days)
    assert e["3 more days of waiting"].days == pytest.approx(base.days + 3)
    assert e["cargo 5 % smaller"].cargo_t == pytest.approx(0.95 * base.cargo_t)
    assert e["1 knot faster"].days < base.days < e["weather margin 10 % in place of 5 %"].days
