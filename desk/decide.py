"""Decisions taken with the estimate: which cargo, which freight, which speed, what if."""
from __future__ import annotations

from dataclasses import dataclass, replace

from .voyage import Cargo, Ship, estimate, freight_needed, intake


@dataclass(frozen=True)
class Market:
    fuel: float
    gas_oil: float
    margin: float


@dataclass(frozen=True)
class Change:
    """One line of the what-if table."""
    name: str
    cargo_x: float = 1
    freight_x: float = 1
    fuel_x: float = 1
    knots: float = 0                             # added to both speeds
    waiting: float = 0                           # days added
    port_x: float = 1
    margin: float = 0                            # added to the weather margin


WHAT_IF = (
    Change("as estimated"),
    Change("fuel 20 % dearer", fuel_x=1.2),
    Change("freight 10 % lower", freight_x=0.9),
    Change("cargo 5 % smaller", cargo_x=0.95),
    Change("3 more days of waiting", waiting=3),
    Change("port costs 20 % higher", port_x=1.2),
    Change("weather margin 10 % in place of 5 %", margin=0.05),
    Change("1 knot faster", knots=1),
)


def price(ship: Ship, cargo: Cargo, m: Market, back: bool, fuel_x: float = 1):
    return estimate(ship, cargo, m.fuel * fuel_x, m.gas_oil * fuel_x, m.margin, back)


def compare(ship: Ship, cargoes, m: Market) -> list[dict]:
    """Each cargo on its own, and with the empty trip back to the open port."""
    rows = [dict(name=c.name, ends=c.discharge_port, freight=c.freight, days=price(ship, c, m, False).days, alone=price(ship, c, m, False).tce,
                 days_back=price(ship, c, m, True).days, back=price(ship, c, m, True).tce) for c in cargoes]
    for key in ("alone", "back"):
        for r in rows:
            r["rank_" + key] = 1 + sum(x[key] > r[key] for x in rows)
    return rows


def needed(ship: Ship, cargo: Cargo, m: Market, per_day: float, back: bool) -> float:
    return freight_needed(price(ship, cargo, m, back), cargo.commission, per_day)


def at_speed(ship: Ship, cargo: Cargo, m: Market, knots: float, fuel_x: float = 1):
    """The round trip at one speed for all legs."""
    return price(replace(ship, ballast_knots=knots, laden_knots=knots), cargo, m, True, fuel_x)


def best_speed(ship: Ship, cargo: Cargo, m: Market, speeds, fuel_x: float) -> float:
    return max(speeds, key=lambda v: at_speed(ship, cargo, m, v, fuel_x).tce)


def changed(ship: Ship, cargo: Cargo, m: Market, x: Change):
    """The round trip after one change."""
    ship2 = replace(ship, ballast_knots=ship.ballast_knots + x.knots, laden_knots=ship.laden_knots + x.knots)
    cargo2 = replace(cargo, contract_t=intake(ship, cargo)[0] * x.cargo_x, freight=cargo.freight * x.freight_x, wait_load=cargo.wait_load + x.waiting,
                     load_port_cost=cargo.load_port_cost * x.port_x, discharge_port_cost=cargo.discharge_port_cost * x.port_x)
    return price(ship2, cargo2, replace(m, margin=m.margin + x.margin), True, x.fuel_x)
