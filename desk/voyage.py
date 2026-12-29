"""Voyage estimate: days, fuel, costs and what the ship earns per day."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Ship:
    deadweight_t: float
    on_board_t: float                            # fuel, water, stores and constants on board at the load port
    grain_m3: float
    ballast_curve: tuple                         # two published points: (knots, fuel t/day), (knots, fuel t/day)
    laden_curve: tuple
    ballast_knots: float
    laden_knots: float
    gas_oil_sea: float                           # marine gas oil, t/day
    fuel_working: float                          # t/day while loading or discharging with the ship's own cranes
    fuel_waiting: float                          # t/day while waiting or in a canal
    gas_oil_port: float


@dataclass(frozen=True)
class Cargo:
    name: str
    load_port: str
    discharge_port: str
    ballast_nm: float
    laden_nm: float
    back_nm: float                               # empty trip from the discharge port to the place where the ship is open today
    contract_t: float
    stowage_m3_t: float
    freight: float                               # USD per tonne
    commission: float                            # all commissions together, share of freight
    load_rate: float                             # t/day expected
    discharge_rate: float
    wait_load: float                             # days
    wait_discharge: float
    canal_days: float
    load_port_cost: float
    discharge_port_cost: float
    canal_cost: float
    other_cost: float


@dataclass(frozen=True)
class Part:
    """One part of the voyage."""
    name: str
    days: float
    fuel_per_day: float
    gas_oil_per_day: float


@dataclass(frozen=True)
class Estimate:
    parts: tuple
    cargo_t: float
    gross: float
    commission: float
    fuel_t: float
    gas_oil_t: float
    fuel_cost: float
    costs: float                                 # ports, canal and other

    @property
    def days(self) -> float:
        return sum(p.days for p in self.parts)

    @property
    def net_freight(self) -> float:
        return self.gross - self.commission

    @property
    def result(self) -> float:
        return self.net_freight - self.fuel_cost - self.costs

    @property
    def tce(self) -> float:
        """Time charter equivalent: what is left per day after commission, before the daily running costs of the ship."""
        return self.result / self.days


def sea_days(miles: float, knots: float, margin: float = 0.0) -> float:
    return miles / (24 * knots) * (1 + margin)


def curve(points: tuple) -> tuple[float, float]:
    """fuel per day = constant + factor x knots cubed, through two points."""
    (v1, f1), (v2, f2) = points
    factor = (f2 - f1) / (v2 ** 3 - v1 ** 3)
    return f1 - factor * v1 ** 3, factor


def fuel_at(points: tuple, knots: float) -> float:
    constant, factor = curve(points)
    return constant + factor * knots ** 3


def intake(ship: Ship, cargo: Cargo) -> tuple[float, str]:
    """Tonnes the ship can load, and which limit stops it."""
    limits = {"contract": cargo.contract_t, "deadweight": ship.deadweight_t - ship.on_board_t, "hold volume": ship.grain_m3 / cargo.stowage_m3_t}
    name = min(limits, key=limits.get)
    return limits[name], name


def total(parts, cargo_t: float, freight: float, commission: float, fuel_price: float, gas_oil_price: float, costs: float) -> Estimate:
    """Add up any list of parts. The published examples go through this function too."""
    fuel = sum(p.days * p.fuel_per_day for p in parts)
    gas_oil = sum(p.days * p.gas_oil_per_day for p in parts)
    gross = cargo_t * freight
    return Estimate(tuple(parts), cargo_t, gross, gross * commission, fuel, gas_oil, fuel * fuel_price + gas_oil * gas_oil_price, costs)


def estimate(ship: Ship, cargo: Cargo, fuel_price: float, gas_oil_price: float, margin: float, back: bool = False) -> Estimate:
    """back=True adds the empty trip to the open port, so that cargoes with different last ports can be compared."""
    tonnes, _ = intake(ship, cargo)
    empty, full = fuel_at(ship.ballast_curve, ship.ballast_knots), fuel_at(ship.laden_curve, ship.laden_knots)
    parts = [
        Part("ballast", sea_days(cargo.ballast_nm, ship.ballast_knots, margin), empty, ship.gas_oil_sea),
        Part("waiting to load", cargo.wait_load, ship.fuel_waiting, ship.gas_oil_port),
        Part("loading", tonnes / cargo.load_rate, ship.fuel_working, ship.gas_oil_port),
        Part("laden", sea_days(cargo.laden_nm, ship.laden_knots, margin), full, ship.gas_oil_sea),
        Part("canal", cargo.canal_days, ship.fuel_waiting, ship.gas_oil_port),
        Part("waiting to discharge", cargo.wait_discharge, ship.fuel_waiting, ship.gas_oil_port),
        Part("discharging", tonnes / cargo.discharge_rate, ship.fuel_working, ship.gas_oil_port),
    ]
    if back:
        parts.append(Part("back to the open port", sea_days(cargo.back_nm, ship.ballast_knots, margin), empty, ship.gas_oil_sea))
    costs = cargo.load_port_cost + cargo.discharge_port_cost + cargo.canal_cost + cargo.other_cost
    return total(parts, tonnes, cargo.freight, cargo.commission, fuel_price, gas_oil_price, costs)


def freight_needed(e: Estimate, commission: float, per_day: float) -> float:
    """Freight in USD per tonne at which the voyage earns `per_day`."""
    return (per_day * e.days + e.fuel_cost + e.costs) / (e.cargo_t * (1 - commission))
