"""The example: one ship, three cargoes, two port stays, ten claims.

Made up: the ship's name, cargoes, freight, commissions, port costs, port times, notices, weather and claims.
The freights were set so that the round trips earn about what Handysize ships were reported to earn in December 2026.
Public: size and fuel use of the ship, fuel prices, distances. Sources: docs/sources.md.
"""
from datetime import date, datetime

from .claim import Claim
from .laytime import IDLE, RAIN, SHEX_UU, SHINC, SHIP, WORKING, Stay, Terms
from .voyage import Cargo, Ship

SHIP_H = Ship(38200, 2200, 47125, ((12, 17), (14, 24)), ((12, 18), (14, 26)), 12, 12, 0.1, 3.5, 2.0, 0.1)
FUEL, GAS_OIL, MARGIN = 788, 999, 0.05                    # USD/t, USD/t, extra time at sea
OPEN_PORT = "Singapore"
CARGOES = (
    Cargo("A coal", "Balikpapan", "Port Klang", 1053, 1263, 210, 36000, 1.35, 19.5, 0.05, 8000, 8000, 1.5, 2.5, 0, 35000, 60000, 0, 0),
    Cargo("B clinker", "Vung Tau", "Colombo", 604, 2185, 1581, 38000, 0.75, 24, 0.05, 8000, 6000, 1.5, 1.5, 0, 50000, 60000, 0, 0),
    Cargo("C wheat", "Fremantle", "Incheon", 2223, 4325, 2560, 33000, 1.30, 43, 0.05, 12000, 8000, 1.5, 2.0, 0, 85000, 85000, 0, 0),
)
TARGET = 17500                                            # USD per day
SPEEDS = (10, 10.5, 11, 11.5, 12, 12.5, 13, 13.5, 14)
FUEL_LEVELS = (0.5, 0.75, 1.0, 1.2, 1.5)                  # times the fuel price above


def t(day: int, hour: int, minute: int = 0, month: int = 1) -> datetime:
    return datetime(2027, month, day, hour, minute)


# Load port, cargo B: weather working days, Sundays and holidays excepted unless used, 12 hours turn time
LOAD_TERMS = Terms(36000, 8000, 18000, sundays=SHEX_UU, start_rule="turn time", turn_hours=12, holidays=(date(2027, 1, 12),))
LOAD = Stay(t(7, 16), (
    (t(7, 15, 30), IDLE, "arrived, waiting for the berth"),
    (t(8, 6), SHIP, "shifting to the berth"),
    (t(8, 8), IDLE, "alongside, cargo not ready"),
    (t(8, 10), WORKING, "loading"),
    (t(9, 9), RAIN, "rain, hatches closed"),
    (t(9, 15), WORKING, "loading"),
    (t(10, 0), IDLE, "Sunday, no work"),
    (t(10, 8), WORKING, "loading on overtime"),
    (t(10, 16), IDLE, "Sunday, no work"),
    (t(11, 0), WORKING, "loading"),
    (t(12, 0), IDLE, "port holiday, no work"),
    (t(13, 0), WORKING, "loading"),
    (t(13, 2), RAIN, "rain, hatches closed"),
    (t(13, 7), WORKING, "loading"),
    (t(15, 10), RAIN, "rain, hatches closed"),
    (t(15, 16), WORKING, "loading"),
), t(16, 9))

# Discharge port, cargo B: weather working days, Sundays and holidays included, noon rule
DISCHARGE_TERMS = Terms(36000, 6000, 18000, sundays=SHINC, start_rule="noon rule", used_before_start=True)
DISCHARGE = Stay(t(25, 10), (
    (t(25, 9, 30), IDLE, "arrived, waiting for the berth"),
    (t(25, 16), WORKING, "discharging"),
    (t(27, 8), SHIP, "ship's power failure, all cranes stopped"),
    (t(27, 12), WORKING, "discharging"),
    (t(29, 13), RAIN, "rain, hatches closed"),
    (t(29, 19), WORKING, "discharging"),
), t(31, 11))

# The claim against the load port, typed by hand: hours that count in each period of the statement of facts
PERIODS = ((t(7, 15, 30), t(8, 0), 0), (t(8, 0), t(8, 6), 2), (t(8, 6), t(8, 8), 0), (t(8, 8), t(8, 10), 2), (t(8, 10), t(9, 0), 14),
           (t(9, 0), t(9, 9), 9), (t(9, 9), t(9, 15), 0), (t(9, 15), t(10, 0), 9), (t(10, 0), t(10, 8), 0), (t(10, 8), t(10, 16), 8),
           (t(10, 16), t(11, 0), 0), (t(11, 0), t(12, 0), 24), (t(12, 0), t(13, 0), 0), (t(13, 0), t(13, 2), 2), (t(13, 2), t(13, 7), 0),
           (t(13, 7), t(14, 0), 17), (t(14, 0), t(15, 0), 24), (t(15, 0), t(15, 10), 10), (t(15, 10), t(15, 16), 6), (t(15, 16), t(16, 0), 8),
           (t(16, 0), t(16, 9), 9))
RAINS, SUNDAY, EARLY, LATE_RAIN = {t(9, 9): 6, t(13, 2): 5}, {t(10, 0): 8, t(10, 16): 8}, {t(7, 15, 30): 8, t(8, 0): 6}, {t(15, 10): 0}


def claim(name: str, counted_h: float, demurrage_h: float, amount: float, changes: dict | None = None, rate: float = 18000, allowed_h: float = 108) -> Claim:
    hours = [(a, b, (changes or {}).get(a, h)) for a, b, h in PERIODS]
    return Claim(name, round(allowed_h * 60), rate, tuple((a, b, round(h * 60)) for a, b, h in hours), round(counted_h * 60), round(demurrage_h * 60), amount)


CLAIMS = (
    claim("1 correct", 144, 36, 27000),
    claim("2 rain counted", 155, 47, 35250, RAINS),
    claim("3 Sunday counted", 160, 52, 39000, SUNDAY),
    claim("4 notice too early", 156, 48, 36000, EARLY),
    claim("5 wrong rate", 144, 36, 28500, rate=19000),
    claim("6 rain taken off while on demurrage", 138, 30, 22500, LATE_RAIN),
    claim("7 lines added up wrongly", 168, 60, 45000),
    claim("8 part of a day charged as a whole day", 144, 36, 36000),
    claim("9 all seven at once", 201, 93, 76000, RAINS | SUNDAY | EARLY | LATE_RAIN, rate=19000),
)
# what each claim must show, written down with the claims: cause and money
PLANTED = {
    "1 correct": {},
    "2 rain counted": {"Rain counted as laytime": 8250},
    "3 Sunday counted": {"Sunday or holiday counted": 12000},
    "4 notice too early": {"Laytime started too early": 9000},
    "5 wrong rate": {"Wrong demurrage rate": 1500},
    "6 rain taken off while on demurrage": {"Exception taken after demurrage began": -4500},
    "7 lines added up wrongly": {"Lines added up wrongly": 18000},
    "8 part of a day charged as a whole day": {"Amount is not time x rate": 9000},
    "9 all seven at once": {"Rain counted as laytime": 8250, "Sunday or holiday counted": 12000, "Laytime started too early": 9000,
                            "Exception taken after demurrage began": -4500, "Lines added up wrongly": 18000, "Wrong demurrage rate": 3875,
                            "Amount is not time x rate": 2375},
}
