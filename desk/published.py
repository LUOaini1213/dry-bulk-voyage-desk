"""Worked examples made by other people, with their inputs, their results and ours.

Only figures are taken over. Every example goes through the same functions as the workbook's own cases.
"""
from __future__ import annotations

from datetime import date, datetime

from .laytime import DAY, IDLE, RAIN, SHEX, SHEX_UU, SHIP, WORKING, Statement, Stay, Terms, statement
from .voyage import Part, sea_days, total

CEMENT = "https://www.handybulk.com/voyage-estimating-in-shipping-cargo-intake-bunker-costs-voyage-expenses-and-tce-calculations/"
COAL = "https://bulkargo.pages.dev/ship-chartering/voyage-estimate/"
LAYTIME = "https://xshipx.com/?p=4874"
VIEWED = "28 December 2026"


def cement() -> dict:
    """58,000 t ship, cement from Colombo to Livorno. One item: (published, ours)."""
    loading, discharging = 49500 / 20000 * 7 / 5, 49500 / 10000       # loading days stretched by 7/5: Saturdays and Sundays excepted
    more = 1.15                                                       # their 15 % safety margin on fuel
    parts = [Part("ballast", sea_days(1695, 14), 21 * more, 1.5 * more), Part("laden", sea_days(5532, 13.5), 25 * more, 1.5 * more),
             Part("repositioning", sea_days(618, 14), 21 * more, 1.5 * more), Part("weather", 1, 25 * more, 1.5 * more),
             Part("bunkering", 1, 0, 1 * more), Part("loading", loading, 0, 1 * more), Part("discharging", discharging, 0, 1 * more), Part("Suez Canal", 1, 0, 0)]   # their totals only fit if the canal day burns nothing
    e = total(parts, 49500, 25, 0.0375, 614, 933, 80000 + 5000 + 207000)
    return {"days": (35.37, e.days), "fuel oil, t": (685.66, e.fuel_t), "diesel oil, t": (53.87, e.gas_oil_t), "fuel cost": (471255.95, e.fuel_cost),
            "cargo the ship can lift, t": (57124.87, 58000 - 625.13 - 250), "net freight": (1191093.75, e.net_freight),
            "surplus": (427837.80, e.result), "per day": (12096.06, e.tce), "per day before 3.75 % commission": (12567.27, e.tce / (1 - 0.0375))}


def coal() -> dict:
    """76,000 t ship, coal from Kalimantan to the east coast of India."""
    e = total([Part("sea", sea_days(3600, 13), 24, 0), Part("loading", 75000 / 25000, 3, 0), Part("discharging", 75000 / 18000, 3, 0)],
              75000, 8.5, 0.0375, 580, 0, 110000)
    return {"days": (18.7, e.days), "fuel, t": (298, e.fuel_t), "fuel cost": (173000, e.fuel_cost), "commission": (23906, e.commission),
            "net for the voyage": (330594, e.result), "per day": (17680, e.tce)}


def _t(year, month):
    return lambda day, hour=0, minute=0: datetime(year, month, day, hour, minute)


N, J, A = _t(2018, 11), _t(2019, 6), _t(2019, 8)                       # the source gives no year; in these the weekdays agree with it
_loading = ((N(22, 14), IDLE, ""), (N(22, 16), WORKING, ""), (N(24, 8), RAIN, ""), (N(24, 10, 30), WORKING, ""), (N(25), IDLE, ""), (N(25, 8), WORKING, ""),
            (N(25, 12), IDLE, ""), (N(27), WORKING, ""), (N(28, 16, 30), RAIN, ""), (N(28, 23, 15), WORKING, ""))
_noon = dict(start_rule="noon rule", holidays=(date(2018, 11, 26),))
_waiting = ((J(14, 9, 18), IDLE, "waiting for the berth"), (datetime(2019, 7, 21, 7), SHIP, "shifting"), (datetime(2019, 7, 21, 11, 20), WORKING, ""),
            (datetime(2019, 7, 25, 1), RAIN, ""), (datetime(2019, 7, 25, 6), WORKING, ""), (datetime(2019, 7, 25, 8), RAIN, ""), (datetime(2019, 7, 25, 10), WORKING, ""),
            (datetime(2019, 7, 25, 18, 30), RAIN, ""), (datetime(2019, 7, 25, 20, 30), WORKING, ""))
_second = ((A(14, 5, 48), IDLE, ""), (A(15, 19, 50), WORKING, ""), (A(18), IDLE, ""))

# number: (what it shows, terms, stay, published minutes [+ demurrage, - despatch], published money)
EXAMPLES = {
    1: ("unless used: Sunday work counts, rain on demurrage counts", Terms(5500, 1600, 1800, sundays=SHEX_UU, used_before_start=True, **_noon),
        Stay(N(22, 14), _loading, N(29, 10, 30)), 1 * DAY + 9 * 60 + 30, 2512.50),
    2: ("same stay, Sunday work does not count", Terms(5500, 1600, 1800, sundays=SHEX, **_noon), Stay(N(22, 14), _loading, N(29, 10, 30)), 6 * 60 + 45, 506.25),
    3: ("five weeks waiting for a berth", Terms(13782.90, 1500, 2400, sundays=SHEX_UU, turn_hours=0, office_hours=False),
        Stay(J(14, 9, 18), _waiting, datetime(2019, 7, 26, 10, 50)), 31 * DAY + 16 * 60 + 40, 76066.66),
    4: ("despatch, winch breakdown", Terms(5000, 1500, 2400, sundays=SHEX_UU, start_rule="noon rule", used_before_start=True),
        Stay(A(9, 9), ((A(9, 9), IDLE, ""), (A(9, 16, 30), WORKING, ""), (A(11), IDLE, ""), (A(12), WORKING, ""), (A(12, 13, 45), SHIP, "winch breakdown"),
                       (A(12, 14, 30), WORKING, "")), A(12, 16, 15)), -(1 * DAY + 5 * 60 + 30), -1475.00),
    5: ("despatch on working time saved", Terms(8782.90, 1500, 2400, sundays=SHEX_UU, start_rule="noon rule", used_before_start=True),
        Stay(A(14, 12, 30), _second, A(17, 22, 50)), -(3 * DAY + 5 * 60 + 42), -3885.00),
    6: ("despatch on all time saved", Terms(8782.90, 1500, 2400, sundays=SHEX_UU, start_rule="noon rule", used_before_start=True, all_time_saved=True),
        Stay(A(14, 12, 30), _second, A(17, 22, 50)), -(4 * DAY + 5 * 60 + 42), -5085.00),
}
NOTES = {
    1: "The source prints 34 minutes in one line; its table and its money both say 30.",
    3: "The source counts 26 June 00:00 to 21 July 07:00 as 26 days 7 hours. It is 25 days 7 hours. The whole difference is that one day.",
    6: "The source prints a notice at 05:48, but its table starts at 08:00 the next day, as after the 12:30 notice of example 5. We use 12:30.",
}


def signed(s: Statement) -> int:
    return s.on_demurrage - s.saved


def results() -> dict:
    voyages = {name: {k: dict(published=p, ours=round(o, 2), difference_percent=round((o / p - 1) * 100, 2)) for k, (p, o) in f().items()}
               for name, f in (("cement", cement), ("coal", coal))}
    stays = {}
    for n, (what, terms, stay, mins, money) in EXAMPLES.items():
        s = statement(terms, stay)
        stays[str(n)] = dict(shows=what, published_minutes=mins, our_minutes=signed(s), published_usd=money, our_usd=round(s.amount, 2), note=NOTES.get(n, ""))
    return dict(voyages=voyages, laytime=stays)
