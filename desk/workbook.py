"""Writes the workbook with live formulas, and next to every formula the value Python expects there.

The formulas are written here a second time, in spreadsheet language. After a recalculation in WPS or Excel
compare() shows whether both ways of working agree.
"""
from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.pagebreak import Break

from . import cases, claim as cl, decide, laytime as lt, published
from .decide import Market
from .voyage import curve, estimate, fuel_at, intake

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "results" / "voyage_desk.xlsx"
NAME = "dry-bulk-voyage-desk"
INPUT, HEAD, GREY = (PatternFill("solid", fgColor=c) for c in ("FFF2CC", "D9E2EC", "F2F2F2"))
THIN = Border(*[Side(style="thin", color="A6A6A6")] * 4)
WHEN, HOURS, USD, USD2, NUM1 = "[$-409]ddd d mmm hh:mm", '[h]:mm;;"-"', "#,##0", "#,##0.00", "#,##0.0"
MADE_UP = "Made-up example. Yellow cells are inputs: change one and everything follows."
FACT_ROWS, DAYS, SHEET_ROWS, PERIOD_ROWS, CLAIM_COLUMNS = 24, 30, 40, 30, 10


@dataclass(frozen=True)
class Inputs:
    ship: object = cases.SHIP_H
    cargoes: tuple = cases.CARGOES
    market: Market = Market(cases.FUEL, cases.GAS_OIL, cases.MARGIN)
    chosen: int = 0
    target: float = cases.TARGET
    speeds: tuple = cases.SPEEDS
    levels: tuple = cases.FUEL_LEVELS
    load: tuple = (cases.LOAD_TERMS, cases.LOAD)
    discharge: tuple = (cases.DISCHARGE_TERMS, cases.DISCHARGE)
    claims: tuple = cases.CLAIMS
    claim_no: int = 9


def font(**k) -> Font:
    return Font(**(dict(name="Arial", size=10) | k))


class Page:
    def __init__(self, book: Workbook, want: dict, title: str, head: str, note: str, widths: list[float], landscape=False):
        self.ws, self.want, self.title = book.create_sheet(title), want, title
        self.text("A1", head, bold=True, size=14)
        self.text("A2", note, italic=True, color="595959")
        for i, w in enumerate(widths, 1):
            self.ws.column_dimensions[letter(i)].width = w
        s = self.ws
        s.sheet_view.showGridLines = False
        s.page_setup.orientation, s.page_setup.paperSize = "landscape" if landscape else "portrait", 9
        s.page_setup.fitToWidth, s.page_setup.fitToHeight = 1, 0
        s.sheet_properties.pageSetUpPr.fitToPage = True
        s.page_margins.left = s.page_margins.right = 0.4
        s.page_margins.top, s.page_margins.bottom = 0.5, 0.7
        s.oddFooter.center.text = "&A, page &P of &N"

    def text(self, cell, value, wrap=False, **f):
        c = self.ws[cell]
        c.value, c.font = value, font(**f)
        if wrap:
            c.alignment = Alignment(wrap_text=True, vertical="top")

    def section(self, row, title, last="E"):
        self.text(f"A{row}", title, bold=True, size=11, color="1F3864")
        for i in range(1, self.ws[f"{last}1"].column + 1):
            self.ws.cell(row, i).border = Border(bottom=Side(style="medium", color="1F3864"))

    def head(self, row, names, first=1, lines=2):
        self.ws.row_dimensions[row].height = 13.5 * lines
        for i, n in enumerate(names, first):
            c = self.ws.cell(row, i, n)
            c.font, c.fill, c.border, c.alignment = font(bold=True), HEAD, THIN, Alignment(wrap_text=True, vertical="center")

    def give(self, cell, value, fmt=None):
        """An input cell."""
        c = self.ws[cell]
        c.value, c.fill, c.border, c.font = value, INPUT, THIN, font()
        if fmt:
            c.number_format = fmt

    def put(self, cell, formula, value, fmt=None, grey=False, bold=False):
        """A formula cell and the value it must show. Lines that are still empty get no border (see lines())."""
        c = self.ws[cell]
        c.value, c.font = formula, font(bold=bold, color="808080" if grey else "000000")
        if value != "" or grey:
            c.border = THIN
        if fmt:
            c.number_format = fmt
        if grey:
            c.fill = GREY
        self.want[self.title, cell] = value

    def lines(self, cells, formula, **style):
        """Colour or frame the cells for which the formula is true."""
        self.ws.conditional_formatting.add(cells, FormulaRule(formula=[formula], **style))

    def choose(self, cells, options):
        d = DataValidation(type="list", formula1=f'"{",".join(options)}"', allow_blank=True)
        self.ws.add_data_validation(d)
        d.add(cells)


def build(x: Inputs = Inputs()) -> tuple[Workbook, dict]:
    book, want = Workbook(), {}
    book.remove(book.active)
    start = Page(book, want, "Start", "Dry bulk voyage desk", "One ship, three cargoes, two port stays, one claim. " + MADE_UP, [34, 15, 15, 15, 15, 15, 40])
    v = write_voyage(Page(book, want, "Voyage", "Voyage estimate, one column per cargo", MADE_UP, [40, 14, 14, 14, 74]), x)
    d = write_decisions(Page(book, want, "Decisions", "Which cargo, which freight, which speed, what if", MADE_UP, [36] + [11.5] * 11, True), x, v)
    a = write_laytime(Page(book, want, "Load port", "Laytime at the load port", MADE_UP, LAY_WIDTHS, True), *x.load)
    b = write_laytime(Page(book, want, "Discharge port", "Laytime at the discharge port", MADE_UP, LAY_WIDTHS, True), *x.discharge)
    c = write_claim(Page(book, want, "Claim", "Demurrage claim against the load port time sheet", MADE_UP, [21, 21, 12, 28, 10, 10, 10, 12, 36, 66], True), x, a)
    write_terms(Page(book, want, "Terms and sources", "Words, sources and assumptions", "Definitions in our own words; numbers are those of the Laytime Definitions for Charter Parties 2013.",
                     [36, 34, 34, 62]), x)
    write_start(start, x, v, d, a, b, c)
    book.properties.creator = book.properties.lastModifiedBy = NAME
    book.properties.title = "Dry bulk voyage desk"
    return book, want


# ---------------------------------------------------------------------------------------------------- Voyage

def write_voyage(p: Page, x: Inputs) -> dict:
    s, m, at, row = x.ship, x.market, {}, 4
    p.section(row, "1  Ship and prices")

    def one(key, label, value, note, fmt=None):
        nonlocal row
        row += 1
        at[key] = f"$B${row}"
        p.text(f"A{row}", label)
        p.give(f"B{row}", value, fmt)
        p.text(f"E{row}", note, color="595959")

    index = "public: Baltic Handysize index ship, sheet Terms and sources"
    one("dwt", "Deadweight, t", s.deadweight_t, index, USD)
    one("aboard", "Fuel, water, stores on board at loading, t", s.on_board_t, "assumption", USD)
    one("grain", "Hold volume (grain), m³", s.grain_m3, index, USD)
    one("v1", "Published speed 1, knots", s.laden_curve[0][0], index)
    one("l1", "  fuel a day laden, t", s.laden_curve[0][1], index)
    one("b1", "  fuel a day in ballast, t", s.ballast_curve[0][1], index)
    one("v2", "Published speed 2, knots", s.laden_curve[1][0], index)
    one("l2", "  fuel a day laden, t", s.laden_curve[1][1], index)
    one("b2", "  fuel a day in ballast, t", s.ballast_curve[1][1], index)
    one("go", "Gas oil a day at sea, t", s.gas_oil_sea, index)
    one("vb", "Speed in ballast, knots", s.ballast_knots, "choice: the slower of the two published speeds")
    one("vl", "Speed laden, knots", s.laden_knots, "choice")
    one("work", "Fuel a day while the cranes work, t", s.fuel_working, "assumption")
    one("wait", "Fuel a day while waiting or in a canal, t", s.fuel_waiting, "assumption")
    one("gop", "Gas oil a day in port, t", s.gas_oil_port, "assumption")
    one("fuel", "Fuel price, USD/t", m.fuel, "public: Singapore low-sulphur fuel oil, average of 1 to 22 December 2026", USD)
    one("gas", "Gas oil price, USD/t", m.gas_oil, "public: Singapore marine gas oil, same source and days", USD)
    one("margin", "Weather margin, extra time at sea", m.margin, "assumption", "0%")

    def calc(key, label, formula, value, note, fmt=USD2):
        nonlocal row
        row += 1
        at[key] = f"$B${row}"
        p.text(f"A{row}", label)
        p.put(f"B{row}", formula, value, fmt)
        p.text(f"E{row}", note, color="595959")

    (cb, kb), (cl_, kl) = curve(s.ballast_curve), curve(s.laden_curve)
    cube = "({b}-{a})/({v2}^3-{v1}^3)"
    calc("kl", "Laden: factor on knots cubed", "=" + cube.format(a=at["l1"], b=at["l2"], v1=at["v1"], v2=at["v2"]), kl, "(fuel 2 - fuel 1) / (speed 2 cubed - speed 1 cubed)", "0.000000")
    calc("cl", "Laden: constant part, t a day", f"={at['l1']}-{at['kl']}*{at['v1']}^3", cl_, "generators and all that does not depend on speed")
    calc("kb", "Ballast: factor on knots cubed", "=" + cube.format(a=at["b1"], b=at["b2"], v1=at["v1"], v2=at["v2"]), kb, "", "0.000000")
    calc("cb", "Ballast: constant part, t a day", f"={at['b1']}-{at['kb']}*{at['v1']}^3", cb, "")
    calc("fl", "Fuel a day laden at the speed chosen, t", f"={at['cl']}+{at['kl']}*{at['vl']}^3", fuel_at(s.laden_curve, s.laden_knots), "constant + factor x knots cubed")
    calc("fb", "Fuel a day in ballast at the speed chosen, t", f"={at['cb']}+{at['kb']}*{at['vb']}^3", fuel_at(s.ballast_curve, s.ballast_knots), "")

    row += 2
    p.section(row, "2  Cargoes")
    cols = "BCD"

    def typed(key, label, field, note, fmt=None):
        nonlocal row
        row += 1
        at[key] = row
        p.text(f"A{row}", label)
        for c, g in zip(cols, x.cargoes):
            p.give(f"{c}{row}", getattr(g, field), fmt)
        p.text(f"E{row}", note, color="595959")

    dist = "public: Pub. 151, sheet Terms and sources"
    typed("name", "Cargo", "name", "made up; the ports are ones the public distance table has: it has no Cam Pha and no Kwinana")
    typed("from", "Loads at", "load_port", "")
    typed("to", "Discharges at", "discharge_port", "")
    typed("nb", f"Ballast from {cases.OPEN_PORT}, miles", "ballast_nm", dist, USD)
    typed("nl", "Laden, miles", "laden_nm", dist, USD)
    typed("nr", f"Empty back to {cases.OPEN_PORT}, miles", "back_nm", dist, USD)
    typed("max", "Cargo offered, t", "contract_t", "the most the charterer wants to ship", USD)
    typed("sf", "Stowage factor, m³/t", "stowage_m3_t", "space one tonne takes in the hold; assumption", USD2)
    typed("rate", "Freight, USD/t", "freight", "made up, set so that the round trips earn about what was reported for such ships in December 2026", USD2)
    typed("com", "Commissions, all together", "commission", "", "0.00%")
    typed("lr", "Loading, t a day", "load_rate", "expected, not the contract rate", USD)
    typed("dr", "Discharging, t a day", "discharge_rate", "", USD)
    typed("wl", "Waiting before loading, days", "wait_load", "")
    typed("wd", "Waiting before discharging, days", "wait_discharge", "")
    typed("cd", "Canal, days", "canal_days", "none of the three passes a canal; the line is there for others that do")
    typed("pl", "Port costs loading, USD", "load_port_cost", "", USD)
    typed("pd", "Port costs discharging, USD", "discharge_port_cost", "", USD)
    typed("cc", "Canal costs, USD", "canal_cost", "", USD)
    typed("oc", "Other voyage costs, USD", "other_cost", "", USD)

    alone = [estimate(s, g, m.fuel, m.gas_oil, m.margin) for g in x.cargoes]
    back = [estimate(s, g, m.fuel, m.gas_oil, m.margin, True) for g in x.cargoes]

    def line(key, label, formula, value, note, fmt=USD, bold=False):
        """formula uses {key} for the cell of this cargo and [key] for a ship cell."""
        nonlocal row
        row += 1
        at[key] = row
        p.text(f"A{row}", label, bold=bold)
        for i, c in enumerate(cols):
            f = re.sub(r"\{(\w+)\}", lambda k: f"{c}{at[k[1]]}", re.sub(r"\[(\w+)\]", lambda k: at[k[1]], formula))
            p.put(f"{c}{row}", "=" + f, value(i), fmt, bold=bold)
        p.text(f"E{row}", note, color="595959")

    def section(title):
        nonlocal row
        row += 2
        p.section(row, title)

    section("3  Cargo the ship can load")
    line("byw", "Limit by weight, t", "[dwt]-[aboard]", lambda i: s.deadweight_t - s.on_board_t, "deadweight less what is already on board")
    line("byv", "Limit by volume, t", "[grain]/{sf}", lambda i: s.grain_m3 / x.cargoes[i].stowage_m3_t, "hold volume / stowage factor")
    line("q", "Cargo loaded, t", "MIN({max},{byw},{byv})", lambda i: alone[i].cargo_t, "the smallest of the three", bold=True)
    line("lim", "What stops it", 'IF({q}={max},"contract",IF({q}={byw},"deadweight","hold volume"))', lambda i: intake(s, x.cargoes[i])[1], "")

    section("4  Days")
    day = lambda name: lambda i: next(q.days for q in back[i].parts if q.name == name)
    line("db", "Ballast", "{nb}/(24*[vb])*(1+[margin])", day("ballast"), "miles / (24 x knots), plus the weather margin", USD2)
    line("dwl", "Waiting to load", "{wl}", day("waiting to load"), "", USD2)
    line("dl", "Loading", "{q}/{lr}", day("loading"), "tonnes / tonnes a day", USD2)
    line("ds", "Laden", "{nl}/(24*[vl])*(1+[margin])", day("laden"), "", USD2)
    line("dc", "Canal", "{cd}", day("canal"), "", USD2)
    line("dwd", "Waiting to discharge", "{wd}", day("waiting to discharge"), "", USD2)
    line("dd", "Discharging", "{q}/{dr}", day("discharging"), "", USD2)
    line("days", "Days in all", "SUM({db}:{dd})", lambda i: alone[i].days, "from the open port to the end of discharge", USD2, True)

    section("5  Fuel")
    tonnes = lambda i, *names: sum(q.days * q.fuel_per_day for q in back[i].parts if q.name in names)
    line("fs", "At sea, t", "{db}*[fb]+{ds}*[fl]", lambda i: tonnes(i, "ballast", "laden"), "days x fuel a day", NUM1)
    line("fp", "In port, cranes working, t", "({dl}+{dd})*[work]", lambda i: tonnes(i, "loading", "discharging"), "", NUM1)
    line("fw", "Waiting and canal, t", "({dwl}+{dc}+{dwd})*[wait]", lambda i: tonnes(i, "waiting to load", "canal", "waiting to discharge"), "", NUM1)
    line("fg", "Gas oil, t", "({db}+{ds})*[go]+({days}-{db}-{ds})*[gop]", lambda i: alone[i].gas_oil_t, "", NUM1)
    line("fc", "Fuel cost, USD", "({fs}+{fp}+{fw})*[fuel]+{fg}*[gas]", lambda i: alone[i].fuel_cost, "tonnes x price", bold=True)

    section("6  Money, USD")
    line("gross", "Freight", "{q}*{rate}", lambda i: alone[i].gross, "tonnes x freight")
    line("cm", "less commissions", "{gross}*{com}", lambda i: alone[i].commission, "")
    line("fc2", "less fuel", "{fc}", lambda i: alone[i].fuel_cost, "")
    line("costs", "less ports, canal, other", "{pl}+{pd}+{cc}+{oc}", lambda i: alone[i].costs, "")
    line("res", "Result of the voyage", "{gross}-{cm}-{fc2}-{costs}", lambda i: alone[i].result, "before crew, repairs, insurance and capital: these come out of the daily earning", bold=True)
    line("tce", "Earns per day (TCE)", "{res}/{days}", lambda i: alone[i].tce, "time charter equivalent: result / days, after commission", bold=True)

    section(f"7  The same with the empty trip back to {cases.OPEN_PORT}")
    line("dr2", "Days back", "{nr}/(24*[vb])*(1+[margin])", day("back to the open port"), "the voyages end in different ports; from here on all start and end at the same place", USD2)
    line("frc", "Fuel cost of the trip back, USD", "{dr2}*([fb]*[fuel]+[go]*[gas])", lambda i: back[i].fuel_cost - alone[i].fuel_cost, "")
    line("days2", "Days, round trip", "{days}+{dr2}", lambda i: back[i].days, "", USD2)
    line("res2", "Result, round trip", "{res}-{frc}", lambda i: back[i].result, "")
    line("tce2", "Earns per day, round trip", "{res2}/{days2}", lambda i: back[i].tce, "the figure to compare cargoes with", bold=True)
    p.ws.freeze_panes = "B4"
    p.ws.print_area = f"A1:E{row}"
    return at


# ---------------------------------------------------------------------------------------------------- Decisions

def write_decisions(p: Page, x: Inputs, v: dict) -> dict:
    s, m, g, at = x.ship, x.market, x.cargoes[x.chosen], {}
    ship = lambda k: f"Voyage!{v[k]}"
    cargo = lambda k, c: f"Voyage!{c}{v[k]}"
    rows = decide.compare(s, x.cargoes, m)

    p.section(4, "1  Which cargo?", "L")
    p.head(5, ["Cargo", "Ends at", "Freight USD/t", "Days", "Per day, voyage alone", "Rank", "Days, round trip", "Per day, round trip", "Rank"], lines=3)
    for i, (c, r) in enumerate(zip("BCD", rows)):
        n = 6 + i
        p.put(f"A{n}", "=" + cargo("name", c), r["name"])
        p.put(f"B{n}", "=" + cargo("to", c), r["ends"])
        p.put(f"C{n}", "=" + cargo("rate", c), r["freight"], USD2)
        p.put(f"D{n}", "=" + cargo("days", c), r["days"], NUM1)
        p.put(f"E{n}", "=" + cargo("tce", c), r["alone"], USD)
        p.put(f"F{n}", f"=RANK(E{n},$E$6:$E$8)", r["rank_alone"])
        p.put(f"G{n}", "=" + cargo("days2", c), r["days_back"], NUM1)
        p.put(f"H{n}", "=" + cargo("tce2", c), r["back"], USD, bold=True)
        p.put(f"I{n}", f"=RANK(H{n},$H$6:$H$8)", r["rank_back"], bold=True)
    p.text("A9", f"Voyage alone favours a cargo that leaves the ship far away. With the empty trip back to {cases.OPEN_PORT} every cargo starts and ends at the same place.", color="595959")
    p.text("A10", "If the far port is a good place to find the next cargo, the figure for the voyage alone is nearer the truth.", color="595959")

    p.section(12, "2  Which freight is needed?", "L")
    p.text("A13", "Daily earning wanted, USD")
    p.give("B13", x.target, USD)
    p.head(14, ["Cargo", "Freight now", "Needed, voyage alone", "Needed, round trip", "Now less needed"], lines=3)
    for i, (c, r) in enumerate(zip("BCD", x.cargoes)):
        n = 15 + i
        alone, back = (decide.needed(s, r, m, x.target, b) for b in (False, True))
        p.put(f"A{n}", f"=A{6 + i}", r.name)
        p.put(f"B{n}", f"=C{6 + i}", r.freight, USD2)
        p.put(f"C{n}", f"=($B$13*{cargo('days', c)}+{cargo('fc', c)}+{cargo('costs', c)})/({cargo('q', c)}*(1-{cargo('com', c)}))", alone, USD2)
        p.put(f"D{n}", f"=($B$13*{cargo('days2', c)}+{cargo('fc', c)}+{cargo('frc', c)}+{cargo('costs', c)})/({cargo('q', c)}*(1-{cargo('com', c)}))", back, USD2)
        p.put(f"E{n}", f"=B{n}-D{n}", r.freight - back, USD2)
    p.text("A18", "(earning wanted x days + fuel + port, canal and other costs) / (tonnes x (1 - commissions))", color="595959")

    p.section(20, "3  Which speed? Round trip, same speed on all legs", "L")
    p.text("A21", "Cargo looked at in parts 3 and 4: 1, 2 or 3")
    p.give("B21", x.chosen + 1)
    p.choose("B21", ["1", "2", "3"])
    p.put("C21", "=INDEX(A6:A8,B21)", g.name, bold=True)
    pick = lambda k: f"INDEX(Voyage!$B${v[k]}:$D${v[k]},$B$21)"
    p.text("A22", "Knots")
    p.text("A23", "Days")
    p.text("A24", "Fuel oil, t")
    p.text("A25", "Gas oil, t")
    speeds = "BCDEFGHIJ"
    sea = f"(1+{ship('margin')})/(24*{{c}}$22)"
    for c, k in zip(speeds, x.speeds):
        e, f = decide.at_speed(s, g, m, k), sea.format(c=c)
        p.give(f"{c}22", k)
        p.put(f"{c}23", f"={pick('days')}-{pick('db')}-{pick('ds')}+({pick('nb')}+{pick('nl')}+{pick('nr')})*{f}", e.days, NUM1)
        p.put(f"{c}24", f"={pick('fp')}+{pick('fw')}+(({pick('nb')}+{pick('nr')})*({ship('cb')}+{ship('kb')}*{c}22^3)+{pick('nl')}*({ship('cl')}+{ship('kl')}*{c}22^3))*{f}", e.fuel_t, NUM1)
        p.put(f"{c}25", f"=({pick('days')}-{pick('db')}-{pick('ds')})*{ship('gop')}+({pick('nb')}+{pick('nl')}+{pick('nr')})*{f}*{ship('go')}", e.gas_oil_t, NUM1)
    p.head(26, ["Fuel price against today's, and USD/t"] + ["USD per day"] * 9 + ["Best knots", "Fuel USD/t"])
    for i, q in enumerate(x.levels):
        n = 27 + i
        p.give(f"A{n}", q, "0%")
        p.put(f"L{n}", f"=A{n}*{ship('fuel')}", q * m.fuel, USD)
        for c, k in zip(speeds, x.speeds):
            p.put(f"{c}{n}", f"=({pick('gross')}-{pick('cm')}-{pick('costs')}-$A{n}*({c}$24*{ship('fuel')}+{c}$25*{ship('gas')}))/{c}$23", decide.at_speed(s, g, m, k, q).tce, USD)
        p.put(f"K{n}", f"=INDEX($B$22:$J$22,MATCH(MAX(B{n}:J{n}),B{n}:J{n},0))", decide.best_speed(s, g, m, x.speeds, q), "0.0", bold=True)
    p.lines("B27:J31", "B27=MAX($B27:$J27)", fill=PatternFill("solid", bgColor="C6E0B4"), font=Font(bold=True))
    p.text("A32", "Green: earns most per day. Below 12 knots the fuel curve goes past the published points, so read those columns as a direction only.", color="595959")
    p.text("A33", "A slower ship must still arrive inside the laycan, the days in which the charterer has to accept her.", color="595959")

    p.section(35, "4  What if? Round trip, one change at a time", "L")
    p.head(36, ["Change", "Cargo x", "Freight x", "Fuel price x", "Knots +", "Waiting days +", "Port costs x", "Weather margin +", "Days", "Fuel cost, USD", "Per day, USD", "Against row 1"])
    first = None
    for i, w in enumerate(decide.WHAT_IF):
        n, e = 37 + i, decide.changed(s, g, m, w)
        first = first or e.tce
        p.text(f"A{n}", w.name)
        p.ws[f"A{n}"].border = THIN
        for c, y, fmt in zip("BCDEFGH", (w.cargo_x, w.freight_x, w.fuel_x, w.knots, w.waiting, w.port_x, w.margin), ("0.00", "0.00", "0.00", "0.0", "0.0", "0.00", "0%")):
            p.give(f"{c}{n}", y, fmt)
        mm, vb, vl = f"(1+{ship('margin')}+H{n})", f"({ship('vb')}+E{n})", f"({ship('vl')}+E{n})"
        db, dl = f"({pick('nb')}+{pick('nr')})/(24*{vb})*{mm}", f"{pick('nl')}/(24*{vl})*{mm}"
        idle, work = f"({pick('dwl')}+{pick('dc')}+{pick('dwd')}+F{n})", f"({pick('dl')}+{pick('dd')})*B{n}"
        p.put(f"I{n}", f"={db}+{dl}+{idle}+{work}", e.days, NUM1)
        p.put(f"J{n}", f"=D{n}*({ship('fuel')}*({db}*({ship('cb')}+{ship('kb')}*{vb}^3)+{dl}*({ship('cl')}+{ship('kl')}*{vl}^3)+{idle}*{ship('wait')}+{work}*{ship('work')})"
                       f"+{ship('gas')}*(({db}+{dl})*{ship('go')}+({idle}+{work})*{ship('gop')}))", e.fuel_cost, USD)
        p.put(f"K{n}", f"=({pick('q')}*B{n}*{pick('rate')}*C{n}*(1-{pick('com')})-J{n}-({pick('pl')}+{pick('pd')})*G{n}-{pick('cc')}-{pick('oc')})/I{n}", e.tce, USD, bold=True)
        p.put(f"L{n}", f"=K{n}-$K$37", e.tce - first, "+#,##0;-#,##0;0")
    p.ws.print_area = "A1:L44"
    p.ws.page_setup.fitToHeight = 1
    return at


# ---------------------------------------------------------------------------------------------------- Laytime

LAY_WIDTHS = [36, 19, 19, 13, 11, 13, 13, 13, 11, 30, 3] + [10] * 14
FACT0, LINE0 = 28, 62                           # first row of the statement of facts and of the time sheet


def write_laytime(p: Page, terms: lt.Terms, stay: lt.Stay) -> dict:
    s = lt.statement(terms, stay)
    base = lt.at(min(stay.notice, stay.facts[0][0]).date(), 0)
    mins = lambda t: lt.minutes(base, t)
    clock = lambda m: m / 1440
    yes = lambda b: "yes" if b else "no"
    p.section(4, "1  Terms of the charter party", "D")
    at = {}
    typed = [("cargo", "Cargo, t", terms.cargo_t, USD, ""), ("rate", "Contract rate, t a day", terms.rate_t_day, USD, ""),
             ("dem", "Demurrage, USD a day", terms.demurrage, USD, ""), ("share", "Despatch, share of demurrage", terms.despatch_share, "0%", "half despatch = 50 %"),
             ("sun", "Sundays and holidays", terms.sundays, None, "SHINC, SHEX or SHEX UU (unless used)"), ("rain", "Rain excepted (weather working days)?", yes(terms.rain_excepted), None, "yes or no"),
             ("rule", "Laytime starts by", terms.start_rule, None, "turn time or noon rule"), ("turn", "Turn time, hours", terms.turn_hours, None, "used by: turn time"),
             ("am", "After a notice by 12:00, same day at", clock(terms.after_morning_notice), "hh:mm", "used by: noon rule"),
             ("pm", "After a later notice, next working day at", clock(terms.after_afternoon_notice), "hh:mm", "used by: noon rule"),
             ("office", "Notice counts in office hours only?", yes(terms.office_hours), None, "yes or no"), ("open", "Office opens", clock(terms.opens), "hh:mm", ""),
             ("close", "Office closes, Monday to Friday", clock(terms.closes), "hh:mm", ""), ("sat", "Office closes, Saturday", clock(terms.saturday_closes), "hh:mm", ""),
             ("before", "Work before laytime starts counts?", yes(terms.used_before_start), None, "yes or no"),
             ("all", "Despatch on all time saved?", yes(terms.all_time_saved), None, "no = on laytime saved only"),
             ("nor", "Notice of readiness tendered", stay.notice, WHEN, ""), ("done", "Cargo work completed", stay.completed, WHEN, "")]
    for i, (key, label, value, fmt, note) in enumerate(typed, 5):
        at[key] = f"$B${i}"
        p.text(f"A{i}", label)
        p.give(f"B{i}", value, fmt)
        p.text(f"C{i}", note, color="595959")
    p.choose(at["sun"].replace("$", ""), [lt.SHINC, lt.SHEX, lt.SHEX_UU])
    p.choose(at["rule"].replace("$", ""), ["turn time", "noon rule"])
    for k in ("rain", "office", "before", "all"):
        p.choose(at[k].replace("$", ""), ["yes", "no"])
    p.text("A23", "Holidays (dates)")
    for i, c in enumerate("BCD"):
        p.give(f"{c}23", datetime.combine(terms.holidays[i], datetime.min.time()) if i < len(terms.holidays) else None, "[$-409]ddd d mmm")

    # statement of facts and calendar
    p.section(25, "2  Statement of facts and calendar", "J")
    p.head(27, ["What happened", "From", "State"])
    p.head(27, ["Date", "Day is", "Next working day"], 6)
    p.text("A26", "In order of time; each line lasts until the next one. State: Working, Rain, Idle (nobody works), Ship (breakdown; also shifting, if the charter party leaves it out, else Idle).", color="595959")
    fact_end = FACT0 + FACT_ROWS - 1
    p.head(27, ["min"], 12)
    p.put("B24", f"=INT(MIN({at['nor']},B{FACT0}))", base, "[$-409]ddd d mmm", grey=True)
    p.text("A24", "First day of the calendar", color="808080")
    at["base"] = "$B$24"
    for i in range(FACT_ROWS):
        n = FACT0 + i
        t, state, note = stay.facts[i] if i < len(stay.facts) else (None, None, None)
        p.give(f"A{n}", note or None)
        p.give(f"B{n}", t, WHEN)
        p.give(f"C{n}", state)
        p.put(f"L{n}", f'=IF(B{n}="","",ROUND((B{n}-{at["base"]})*1440,0))', "" if t is None else mins(t), grey=True)
    p.choose(f"C{FACT0}:C{fact_end}", [lt.WORKING, lt.RAIN, lt.IDLE, lt.SHIP])
    at["fmin"], at["fstate"] = f"$L${FACT0}:$L${fact_end}", f"$C${FACT0}:$C${fact_end}"
    cal_end = FACT0 + DAYS - 1
    at["day"], at["next"] = f"$G${FACT0}:$G${cal_end}", f"$H${FACT0}:$H${cal_end}"
    for i in range(DAYS):
        n, d = FACT0 + i, (base + timedelta(days=i)).date()
        kind = "Sunday" if d.weekday() == 6 else "Holiday" if d in terms.holidays else "working"
        p.put(f"F{n}", f"={at['base']}+{i}", lt.at(d, 0), "[$-409]ddd d mmm")
        p.put(f"G{n}", f'=IF(WEEKDAY(F{n})=1,"Sunday",IF(COUNTIF($B$23:$D$23,F{n})>0,"Holiday","working"))', kind)
        if i < DAYS - 1:
            following = next((k for k in range(i + 1, DAYS) if lt.working_day((base + timedelta(days=k)).date(), terms)), DAYS)
            p.put(f"H{n}", f'=IF(G{n + 1}="working",F{n + 1},H{n + 1})', lt.at((base + timedelta(days=following)).date(), 0), "[$-409]ddd d mmm")
        else:
            p.put(f"H{n}", f"=F{n}+1", lt.at(d + timedelta(days=1), 0), "[$-409]ddd d mmm")
    p.lines(f"F{FACT0}:H{cal_end}", f'$G{FACT0}<>"working"', fill=PatternFill("solid", bgColor="F8CBAD"))

    # results
    p.text("F4", "Result", bold=True, size=11, color="1F3864")
    for c in "FGHIJ":
        p.ws[f"{c}4"].border = Border(bottom=Side(style="medium", color="1F3864"))
    notice_day = mins(lt.at(stay.notice.date(), 0)) // 1440
    # step by step in grey, then the figures people look at
    p.head(4, ["Steps", "min"], 14)
    steps = [("nor", "notice", f"=ROUND(({at['nor']}-{at['base']})*1440,0)", mins(stay.notice)),
             ("nday", "notice, day no.", "=INT($O$5/1440)+1", notice_day + 1),
             ("ntod", "notice, minute of day", "=$O$5-($O$6-1)*1440", mins(stay.notice) - notice_day * 1440),
             ("nclose", "office closes", f"=ROUND(IF(WEEKDAY(INDEX($F${FACT0}:$F${cal_end},$O$6))=7,{at['sat']},{at['close']})*1440,0)",
              terms.saturday_closes if stay.notice.weekday() == 5 else terms.closes)]
    counted = mins(s.notice_counts)
    steps.append(("eff", "notice counts from",
                  f'=IF({at["office"]}<>"yes",$O$5,IF(OR(INDEX({at["day"]},$O$6)<>"working",$O$7>$O$8),ROUND((INDEX({at["next"]},$O$6)-{at["base"]}+{at["open"]})*1440,0),MAX($O$5,($O$6-1)*1440+ROUND({at["open"]}*1440,0))))', counted))
    eday = counted // 1440 + 1
    steps += [("eday", "day no. of that", "=INT($O$9/1440)+1", eday),
              ("start", "laytime starts", f'=IF({at["rule"]}="turn time",$O$9+ROUND({at["turn"]}*60,0),IF($O$9-($O$10-1)*1440<=720,($O$10-1)*1440+ROUND({at["am"]}*1440,0),ROUND((INDEX({at["next"]},$O$10)-{at["base"]}+{at["pm"]})*1440,0)))', mins(s.starts)),
              ("allowed", "laytime allowed", f"=ROUND({at['cargo']}/{at['rate']}*1440,0)", s.allowed),
              ("donem", "completed", f"=ROUND(({at['done']}-{at['base']})*1440,0)", mins(stay.completed))]
    for i, (key, label, formula, value) in enumerate(steps, 5):
        p.text(f"N{i}", label, color="808080")
        p.put(f"O{i}", formula, value, grey=True)
        at[key + "_m"] = f"$O${i}"
    end = LINE0 + SHEET_ROWS - 1
    rng = lambda c: f"${c}${LINE0}:${c}${end}"
    figures = [("counts", "Notice counts from", f"={at['base']}+{at['eff_m']}/1440", s.notice_counts, WHEN),
               ("starts", "Laytime starts", f"={at['base']}+{at['start_m']}/1440", s.starts, WHEN),
               ("allowed", "Laytime allowed", f"={at['allowed_m']}/1440", clock(s.allowed), HOURS),
               ("expires", "Laytime runs out", f"={at['base']}+INDEX({rng('M')},MATCH(0,{rng('U')},0))/1440", s.expires, WHEN),
               ("used", "Laytime used", f"=SUM({rng('F')})", clock(s.used), HOURS),
               ("late", "Time on demurrage", f"=SUM({rng('H')})", clock(s.on_demurrage), HOURS),
               ("saved", "Time saved that earns despatch", f"=SUM({rng('I')})", clock(s.saved), HOURS),
               ("demusd", "Demurrage, USD", f"=ROUND(I10*{at['dem']},2)", round(s.on_demurrage / 1440 * terms.demurrage, 2), USD2),
               ("desusd", "Despatch, USD", f"=ROUND(I11*{at['dem']}*{at['share']},2)", round(s.saved / 1440 * terms.demurrage * terms.despatch_share, 2), USD2)]
    for i, (key, label, formula, value, fmt) in enumerate(figures, 5):
        p.text(f"F{i}", label, bold=i in (12, 13))
        p.put(f"I{i}", formula, value, fmt, bold=i in (12, 13))
        at["r_" + key] = f"$I${i}"
    p.ws.column_dimensions["I"].width = 17
    p.text("F14", "Who pays")
    who = "charterer pays demurrage" if s.on_demurrage else "owner pays despatch" if s.saved else "nothing to pay"
    p.put("I14", '=IF(I10>0,"charterer pays demurrage",IF(I11>0,"owner pays despatch","nothing to pay"))', who, bold=True)
    p.text("F15", "Time sheet long enough?")
    p.put("I15", f'=IF(ISERROR(SUM($F${LINE0}:$I${end})),"no: more than {DAYS} days",IF(COUNT({rng("L")})<{SHEET_ROWS},"yes","no: add rows"))', "yes")
    p.text("F16", "Statement of facts usable?")
    b0, b1, up = f"$B${FACT0}", f"$B${FACT0 + 1}:$B${fact_end}", f"$B${FACT0}:$B${fact_end - 1}"
    p.put("I16", f'=IF({b0}="","no: first line is empty",IF(SUMPRODUCT(({b1}<>"")*(({b1}<={up})+({up}="")))>0,"no: not in order of time",'
                 f'IF(SUMPRODUCT(({b0}:$B${fact_end}<>"")*({at["fstate"]}=""))>0,"no: a state is missing",IF($L${FACT0}>{at["start_m"]},"no: begins after laytime starts","yes"))))', "yes")
    p.lines("I15:I16", 'LEFT(I15,2)="no"', fill=PatternFill("solid", bgColor="F8CBAD"))
    at["r_who"], at["r_ok"], at["r_log"] = "$I$14", "$I$15", "$I$16"

    # time sheet
    n0 = LINE0 - 1
    p.section(n0 - 1, "3  Time sheet, line by line. A new line starts at midnight, at each new fact, when laytime starts and when it runs out", "J")
    p.head(n0, ["What happened", "From", "To", "State", "Length", "Laytime used", "Laytime left", "On demurrage", "Saved", "Why"])
    p.head(n0, ["from min", "to min", "fact no.", "day is", "excepted", "", "", "counts", "sum before", "left after", "left before"], 12)
    lines = s.lines + (None,) * (SHEET_ROWS - len(s.lines))
    so_far = 0
    for i, q in enumerate(lines):
        n, e = LINE0 + i, q is None
        blank = lambda value: "" if e else value
        when = lambda f: f'=IF($L{n}="","",{f})'
        if not e:
            done = q.start >= stay.completed
            fact = [k for k, (t, _, _) in enumerate(stay.facts, 1) if t <= q.start][-1]
            d = q.start.date()
            kind = "Sunday" if d.weekday() == 6 else "Holiday" if d in terms.holidays else "working"
            exc = int(kind != "working" and terms.sundays != lt.SHINC)
            before = lines[i - 1].left if i else s.allowed
            counts = int(before != q.left or q.demurrage > 0)
            what = "after completion" if done else stay.facts[fact - 1][2] or ""
        first = i == 0
        p.put(f"L{n}", f"=L{FACT0}" if first else f'=IF(L{n - 1}="","",IF(AND(M{n - 1}>={at["donem_m"]},U{n - 1}<=0),"",M{n - 1}))', blank(e or mins(q.start)), grey=True)
        p.put(f"V{n}", when(at["allowed_m"] if first else f"U{n - 1}"), blank(e or before), grey=True)
        p.put(f"N{n}", when(f"MATCH(L{n},{at['fmin']},1)"), blank(e or fact), grey=True)
        p.put(f"O{n}", when(f"INDEX({at['day']},INT(L{n}/1440)+1)"), blank(e or kind), grey=True)
        p.put(f"P{n}", when(f'IF(AND(O{n}<>"working",{at["sun"]}<>"SHINC"),1,0)'), blank(e or exc), grey=True)
        p.put(f"D{n}", when(f'IF(L{n}>={at["donem_m"]},"Completed",INDEX({at["fstate"]},N{n}))'), blank(e or q.state))
        p.put(f"J{n}", when(f'IF(D{n}="Completed","After completion",IF(D{n}="Ship","Ship\'s own time",IF(V{n}<=0,'
                            f'IF(OR(P{n}=1,AND(D{n}="Rain",{at["rain"]}="yes")),"On demurrage, no exceptions","On demurrage"),'
                            f'IF(AND(L{n}<{at["start_m"]},NOT(AND({at["before"]}="yes",D{n}="Working"))),"Before laytime starts",'
                            f'IF(AND(D{n}="Rain",{at["rain"]}="yes"),"Rain",IF(P{n}=1,IF(AND(D{n}="Working",{at["sun"]}="SHEX UU"),O{n}&", worked",O{n}),'
                            f'IF(L{n}>={at["start_m"]},"Counts","Worked before laytime starts")))))))'), blank(e or q.reason))
        p.put(f"S{n}", when(f'IF(D{n}="Completed",IF(AND(P{n}=0,L{n}>={at["start_m"]}),1,0),IF(OR(J{n}="Ship\'s own time",J{n}="Before laytime starts",J{n}="Rain",J{n}="Sunday",J{n}="Holiday"),0,1))'), blank(e or counts), grey=True)
        p.put(f"M{n}", when(f"MIN((INT(L{n}/1440)+1)*1440,IF(L{n}<{at['donem_m']},{at['donem_m']},999999),IF(L{n}<{at['start_m']},{at['start_m']},999999),"
                            f"IF(N{n}<COUNT({at['fmin']}),INDEX({at['fmin']},N{n}+1),999999),IF(AND(S{n}=1,V{n}>0),L{n}+V{n},999999))"), blank(e or mins(q.end)), grey=True)
        p.put(f"U{n}", when(f"V{n}-IF(AND(S{n}=1,V{n}>0),M{n}-L{n},0)"), blank(e or q.left), grey=True)
        p.put(f"T{n}", when("0" if first else f"T{n - 1}+ROUND((F{n - 1}+H{n - 1})*1440,0)"), blank(e or so_far), grey=True)
        p.put(f"A{n}", when(f'IF(D{n}="Completed","after completion",INDEX($A${FACT0}:$A${fact_end},N{n})&"")'), blank(e or what))
        p.put(f"B{n}", when(f"{at['base']}+L{n}/1440"), blank(e or q.start), WHEN)
        p.put(f"C{n}", when(f"{at['base']}+M{n}/1440"), blank(e or q.end), WHEN)
        p.put(f"E{n}", when(f"(M{n}-L{n})/1440"), blank(e or clock(q.minutes)), HOURS)
        p.put(f"F{n}", when(f'IF(AND(S{n}=1,V{n}>0,D{n}<>"Completed"),E{n},0)'), blank(e or clock(q.laytime)), HOURS)
        p.put(f"G{n}", when(f"U{n}/1440"), blank(e or clock(q.left)), HOURS)
        p.put(f"H{n}", when(f"IF(AND(S{n}=1,V{n}<=0),E{n},0)"), blank(e or clock(q.demurrage)), HOURS)
        p.put(f"I{n}", when(f'IF(AND(D{n}="Completed",L{n}>={at["start_m"]},OR(S{n}=1,{at["all"]}="yes")),E{n},0)'), blank(e or clock(q.saved)), HOURS)
        if not e:
            so_far += q.laytime + q.demurrage
    p.lines(f"A{LINE0}:J{end}", f'N($H{LINE0})>0', fill=PatternFill("solid", bgColor="F8CBAD"))
    p.lines(f"A{LINE0}:J{end}", f'AND($L{LINE0}<>"",N($S{LINE0})=0)', font=Font(color="7F7F7F", italic=True))
    p.lines(f"A{LINE0}:J{end}", f'$L{LINE0}<>""', border=THIN)
    p.text(f"A{end + 1}", "Red: on demurrage. Grey italics: does not count. Columns L to V hold the steps in minutes.", color="595959")
    p.ws.print_area = f"A1:J{end + 1}"
    p.ws.print_title_rows = "1:2"
    p.ws.freeze_panes = "A4"
    p.ws.row_breaks.append(Break(id=24))
    p.ws.row_breaks.append(Break(id=LINE0 - 3))
    at["sheet"] = f"'{p.title}'!"
    at["statement"], at["terms"], at["stay"], at["base_date"] = s, terms, stay, base
    return at


# ---------------------------------------------------------------------------------------------------- Claim

LINE_CAUSES = ("Laytime started too early", "Rain counted as laytime", "Sunday or holiday counted", "Ship's own time counted",
               "Exception taken after demurrage began", "Time that counts was left out", "More time than the period has",
               "Several reasons possible", "Time outside the statement of facts")
CLAIM0 = 38                                      # first row of the periods


def write_claim(p: Page, x: Inputs, a: dict) -> dict:
    s, terms, ref = a["statement"], a["terms"], a["sheet"]
    c = x.claims[x.claim_no - 1]
    found = cl.check(c, s, terms)
    end = CLAIM0 + PERIOD_ROWS - 1
    own = lambda k: ref + a[k]
    # claims received, to the right of the print area
    first = 15                                   # column O
    p.head(4, ["Claims received (hours as decimals)"] + [""] * (CLAIM_COLUMNS), first - 1)
    labels = ["Claim", "Laytime allowed, h", "Demurrage rate, USD a day", "Total time counted, h", "Time on demurrage, h", "Amount, USD"]
    for i, name in enumerate(labels):
        p.text(f"N{5 + i}", name)
    p.ws.column_dimensions["N"].width = 30
    last = letter(first + CLAIM_COLUMNS - 1)
    periods = x.claims[0].periods
    for k in range(CLAIM_COLUMNS):
        col = letter(first + k)
        p.ws.column_dimensions[col].width = 13
        q = x.claims[k] if k < len(x.claims) else None
        values = [q.name, q.allowed / 60, q.rate, q.counted / 60, q.on_demurrage / 60, q.amount] if q else [f"{k + 1} your own", None, None, None, None, None]
        for i, value in enumerate(values):
            p.give(f"{col}{5 + i}", value, USD2 if i == 5 else "General")
        p.ws[f"{col}5"].alignment = Alignment(wrap_text=True, vertical="top")
        for i in range(PERIOD_ROWS):
            p.give(f"{col}{CLAIM0 + i}", q.periods[i][2] / 60 if q and i < len(periods) else None)
    p.text(f"N{CLAIM0 - 1}", "Hours counted in each period, typed from the claim", bold=True)
    col = lambda r: f"INDEX($O${r}:${last}${r},$B$4)"

    p.text("A4", "Claim to check: 1 to 10", bold=True)
    p.give("B4", x.claim_no)
    p.put("C4", f"={col(5)}", c.name, bold=True)
    p.text("D5", "Claim 10 is empty: type one of your own in the yellow columns to the right.", color="595959")

    p.head(7, ["The claim as a whole", "", "Claim", "Own time sheet", "Difference"])
    own_counted = s.used + s.on_demurrage
    heads = [("Laytime allowed, h", 6, f"{own('allowed_m')}/60", c.allowed / 60, s.allowed / 60, NUM1),
             ("Total time counted, h", 8, f"({own('r_used')}+{own('r_late')})*24", c.counted / 60, own_counted / 60, NUM1),
             ("Time on demurrage, h", 9, f"{own('r_late')}*24", c.on_demurrage / 60, s.on_demurrage / 60, NUM1),
             ("Demurrage, USD a day", 7, own("dem"), c.rate, terms.demurrage, USD),
             ("Amount, USD", 10, own("r_demusd"), c.amount, round(max(0, s.amount), 2), USD2)]
    for i, (label, r, formula, theirs, ours, fmt) in enumerate(heads, 8):
        p.text(f"A{i}", label, bold=i == 12)
        p.put(f"C{i}", f"={col(r)}", theirs, fmt, bold=i == 12)
        p.put(f"D{i}", f"={formula}", ours, fmt, bold=i == 12)
        p.put(f"E{i}", f"=C{i}-D{i}", theirs - ours, "+#,##0.00;-#,##0.00;0", bold=i == 12)

    p.head(14, ["What is wrong", "", "Hours", "USD", "", "Rests on"])
    names = list(LINE_CAUSES) + [h[0] for h in cl.HEAD.values()]
    basis = {more: why for more, _, why in cl.CAUSES.values()} | {less: why for _, less, why in cl.CAUSES.values() if less != cl.LEFT_OUT[0]}
    basis |= dict((cl.LEFT_OUT, cl.TOO_LONG, cl.SEVERAL, cl.OUTSIDE, *cl.HEAD.values()))
    per_h = f"{own('dem')}/24"
    lines, idx = lambda k: f"${k}${CLAIM0}:${k}${end}", {n: 15 + i for i, n in enumerate(names)}
    every = cl.pieces(c, s, terms)
    p.head(14, ["before the one dollar rule: h", "USD"], 11)
    H = lambda key: idx[cl.HEAD[key][0]]
    for n in names:
        r = idx[n]
        hit = [f for f in found if f.cause == n]
        hours, money = sum(f.minutes for f in hit) / 60, sum(f.money for f in hit)
        p.text(f"A{r}", n)
        p.text(f"F{r}", basis[n], color="595959")
        if n in LINE_CAUSES:
            fh, fm = f'=SUMIF({lines("I")},A{r},{lines("G")})', f"=K{r}*{per_h}"
        elif r == H("missing"):
            fh, fm = f"=ROUND((SUM({lines('F')})-D9)*60,0)/60", f"=K{r}*{per_h}"
        elif r == H("allowed"):
            fh, fm = "=ROUND(-E8*60,0)/60", f"=K{r}*{per_h}"
        elif r == H("adding"):
            fh, fm = f"=ROUND((C9-SUM({lines('E')}))*60,0)/60", f"=K{r}*{per_h}"
        elif r == H("taking"):
            fh, fm = "=ROUND((C10-(C9-C8))*60,0)/60", f"=K{r}*{per_h}"
        elif r == H("rate"):
            fh, fm = "=0", "=C10/24*E11"
        elif r == H("amount"):
            fh, fm = "=0", "=C12-C10/24*C11"
        else:
            fh, fm = "=MIN(0,ROUND((D9-D8)*60,0)/60)", f"=K{r}*{per_h}"
        raw = hit if n in LINE_CAUSES else [f for f in every if f.cause == n]
        p.put(f"K{r}", fh, sum(f.minutes for f in raw) / 60, "+0.00;-0.00;0", grey=True)
        p.put(f"L{r}", fm, sum(f.money for f in raw), "+#,##0.00;-#,##0.00;0", grey=True)
        rule = "={}" if n in LINE_CAUSES else f"=IF(ABS(L{r})<{cl.ONE_DOLLAR},0,{{}})"      # periods have had the one dollar rule already
        p.put(f"C{r}", rule.format(f"K{r}"), hours, "+0.00;-0.00;0")
        p.put(f"D{r}", rule.format(f"L{r}"), money, "+#,##0.00;-#,##0.00;0")
    small = 15 + len(names)                                           # lines below one dollar: heads, and periods that got no name
    p.text(f"A{small}", cl.ROUNDING[0])
    p.text(f"F{small}", cl.ROUNDING[1], color="595959")
    p.put(f"D{small}", f"=SUM(L15:L{small - 1})-SUM(D15:D{small - 1})+SUM({lines('H')})-SUM(L15:L{14 + len(LINE_CAUSES)})", cl.rounding(c, s, terms), "+#,##0.00;-#,##0.00;0")
    t = small + 1
    p.text(f"A{t}", "All differences", bold=True)
    p.put(f"D{t}", f"=SUM(D15:D{t - 1})", sum(f.money for f in every), "+#,##0.00;-#,##0.00;0", bold=True)
    p.put(f"F{t}", f'=IF(ABS(D{t}-E12)<0.01,"adds up to the whole difference","does not add up")', "adds up to the whole difference", bold=True)
    p.lines(f"A15:J{small - 1}", "ABS($D15)>0.004", fill=PatternFill("solid", bgColor="F8CBAD"))
    p.text(f"A{t + 1}", "Every difference is priced at the own demurrage rate; the claimed rate and amount follow in lines of their own. Plus: the claim is too high. A line below one dollar is rounding and is not marked.", color="595959")
    p.text(f"A{t + 2}", "An error that lets laytime run out before a rain period or a Sunday pulls that period in as well, so a second line can follow from the first.", color="595959")

    p.head(CLAIM0 - 1, ["From", "To", "State at from", "Own time sheet at from", "Claim, h", "Own, h", "Difference, h", "USD", "What is wrong", "Rests on"])
    p.head(CLAIM0 - 1, ["own h at from", "own h at to"], 11)
    # steps to the right of the claims: the period in minutes, and the minutes in it that do not count, by reason
    causes = {"AD": ("Before laytime starts",), "AE": ("Rain",), "AF": ("Sunday", "Holiday"), "AG": ("Ship's own time",)}
    p.head(CLAIM0 - 1, ["from min", "to min", "own line at from", "own line at to"] + [cl.CAUSES[r[0]][0] for r in causes.values()], 26)
    for k in ("Z", "AA", "AB", "AC", *causes):
        p.ws.column_dimensions[k].width = 12
    ts = lambda k: f"{ref}${k}${LINE0}:${k}${LINE0 + SHEET_ROWS - 1}"
    for i in range(PERIOD_ROWS):
        n = CLAIM0 + i
        per = periods[i] if i < len(periods) else None
        p.give(f"A{n}", per[0] if per else None, WHEN)
        p.give(f"B{n}", per[1] if per else None, WHEN)
        when = lambda f: f'=IF($A{n}="","",{f})'
        until = lambda t, line: f"(INDEX({ts('T')},{line})+MIN({t}-INDEX({ts('L')},{line}),ROUND((INDEX({ts('F')},{line})+INDEX({ts('H')},{line}))*1440,0)))/60"
        blank = lambda f: f() if per else ""
        claimed = c.periods[i][2] if per else 0
        first = s.lines[0].start
        t0, t1 = (cl.counted_until(s, per[0]), cl.counted_until(s, per[1])) if per else (0, 0)
        u0, u1 = (max(first, per[0]), max(first, per[1])) if per else (first, first)
        at = [[k for k, q in enumerate(s.lines, 1) if q.start <= u][-1] for u in (u0, u1)]
        line = s.lines[at[0] - 1]
        diff = claimed - (t1 - t0)
        cause, rests = cl.cause(s, per[0], per[1], claimed, t1 - t0) if per and abs(diff) / 1440 * terms.demurrage >= cl.ONE_DOLLAR else ("", "")
        mins = lambda t: lt.minutes(a["base_date"], t)
        for k, cell, u in (("Z", "A", u0), ("AA", "B", u1)):
            p.put(f"{k}{n}", when(f"MAX(ROUND(({cell}{n}-{own('base')})*1440,0),{ref}$L${LINE0})"), blank(lambda: mins(u)), grey=True)
        for k, cell, m in (("AB", "Z", at[0]), ("AC", "AA", at[1])):
            p.put(f"{k}{n}", when(f"MATCH({cell}{n},{ts('L')},1)"), blank(lambda: m), grey=True)
        whole = lambda k, r: f'SUMIFS({ts(k)},{ts("J")},"{r}",{ts("L")},">="&$Z{n},{ts("M")},"<="&$AA{n})'
        x, y = (lambda k: f"INDEX({ts(k)},$AB{n})"), (lambda k: f"INDEX({ts(k)},$AC{n})")
        for k, reasons in causes.items():                             # lines that lie inside, then a line cut by the start, then one cut by the end
            parts = "+".join(f'{whole("M", r)}-{whole("L", r)}+IF(AND({x("L")}<$Z{n},{x("J")}="{r}"),MIN({x("M")},$AA{n})-$Z{n},0)'
                             f'+IF(AND({y("L")}>=$Z{n},{y("L")}<$AA{n},{y("M")}>$AA{n},{y("J")}="{r}"),$AA{n}-{y("L")},0)' for r in reasons)
            p.put(f"{k}{n}", when(parts), blank(lambda: sum(max(0, lt.minutes(max(q.start, u0), min(q.end, u1))) for q in s.lines if q.reason in reasons)), grey=True)
        p.put(f"K{n}", when(until(f"Z{n}", f"AB{n}")), blank(lambda: t0 / 60), grey=True)
        p.put(f"L{n}", when(until(f"AA{n}", f"AC{n}")), blank(lambda: t1 / 60), grey=True)
        p.put(f"C{n}", when(f"INDEX({ts('D')},AB{n})"), blank(lambda: line.state))
        p.put(f"D{n}", when(f"INDEX({ts('J')},AB{n})"), blank(lambda: line.reason))
        p.put(f"E{n}", when(f"ROUND({col(n)}*60,0)/60"), blank(lambda: claimed / 60), "0.0")
        p.put(f"F{n}", when(f"ROUND((L{n}-K{n})*60,0)/60"), blank(lambda: (t1 - t0) / 60), "0.0")
        p.put(f"G{n}", when(f"ROUND((E{n}-F{n})*60,0)/60"), blank(lambda: diff / 60), "+0.0;-0.0;0")
        p.put(f"H{n}", when(f"G{n}*{per_h}"), blank(lambda: diff / 1440 * terms.demurrage), "+#,##0;-#,##0;0")
        less = f'IF(ROUND(K{n}*60,0)>={own("allowed_m")},"{cl.CAUSES["On demurrage"][1]}","{cl.LEFT_OUT[0]}")'
        four, names4 = f"$AD{n}:$AG{n}", f"$AD${CLAIM0 - 1}:$AG${CLAIM0 - 1}"
        fits = lambda what: f"INDEX({names4},MATCH({what},{four},0))"
        more = (f'IF(AA{n}<=Z{n},"{cl.OUTSIDE[0]}",IF(ROUND(E{n}*60,0)>AA{n}-Z{n},"{cl.TOO_LONG[0]}",IF(SUM({four})=0,"{cl.OUTSIDE[0]}",'
                f'IF(COUNTIF({four},">0")=1,{fits(f"MAX({four})")},IF(COUNTIF({four},ROUND(G{n}*60,0))=1,{fits(f"ROUND(G{n}*60,0)")},"{cl.SEVERAL[0]}")))))')
        p.put(f"I{n}", when(f'IF(ABS(H{n})<{cl.ONE_DOLLAR},"",IF(G{n}<0,{less},{more}))'), blank(lambda: cause))
        look = f"INDEX('Terms and sources'!$D${CAUSE0}:$D${CAUSE0 + len(cl.CAUSES) - 1},MATCH(D{n},'Terms and sources'!$A${CAUSE0}:$A${CAUSE0 + len(cl.CAUSES) - 1},0))"
        p.put(f"J{n}", when(f'IF(I{n}="","",IF(AND(I{n}="{cl.LEFT_OUT[0]}",ISNUMBER(SEARCH("worked",D{n}))),{look},INDEX($F$15:$F${t - 1},MATCH(I{n},$A$15:$A${t - 1},0))))'), blank(lambda: rests))
    p.lines(f"A{CLAIM0}:J{end}", f'$I{CLAIM0}<>""', fill=PatternFill("solid", bgColor="F8CBAD"))
    p.lines(f"C{CLAIM0}:J{end}", f'$A{CLAIM0}<>""', border=THIN)
    p.ws.print_area = f"A1:J{end}"
    return dict(total=f"Claim!$D${t}", ok=f"Claim!$F${t}", rows=idx | {cl.ROUNDING[0]: small}, found=found, rounding=cl.rounding(c, s, terms), claim=c)


# ---------------------------------------------------------------------------------------------------- Terms and sources

WORDS = [
    ("laytime", "time the charterer may use for loading or discharging without extra pay", "5"),
    ("laycan", "first and last day on which the ship may arrive; later the charterer may cancel", "-"),
    ("notice of readiness (NOR)", "the ship tells the charterer that she has arrived and is ready", "25"),
    ("turn time", "hours after the notice before laytime starts", "20, 21"),
    ("demurrage", "daily sum the charterer pays once laytime has run out; exceptions for rain and Sundays no longer help", "30"),
    ("despatch", "sum the owner pays if the ship is finished early, here half of demurrage", "31 to 33"),
    ("weather working day", "a working day, less the hours in which rain stops the work or would have stopped it", "16 to 18; under 15 rain takes off a share of the day"),
    ("SHINC", "Sundays and holidays included: they count like any day", "14 says what a holiday is"),
    ("SHEX", "Sundays and holidays excepted: they never count, even if work is done", "14 and 19 (excepted)"),
    ("SHEX unless used (UU)", "Sundays and holidays excepted, but hours worked on them count", "22"),
    ("time charter equivalent (TCE)", "what a voyage earns per day after voyage costs, comparable to a daily hire", "-"),
]
CAUSE0 = 8 + len(WORDS)


def write_terms(p: Page, x: Inputs) -> None:
    p.head(4, ["Word", "Meaning here", "", "Definition no."])
    for i, (a, b, c) in enumerate(WORDS, 5):
        p.text(f"A{i}", a, wrap=True, bold=True)
        p.ws.merge_cells(f"B{i}:C{i}")
        p.text(f"B{i}", b, wrap=True)
        p.ws.row_dimensions[i].height = 27
        p.text(f"D{i}", c)
    p.head(CAUSE0 - 1, ["Own time sheet says (used by sheet Claim)", "if the claim counts more", "if the claim counts less", "rests on"])
    for i, (reason, row) in enumerate(cl.CAUSES.items(), CAUSE0):
        p.text(f"A{i}", reason)
        for c, t in zip("BCD", row):
            p.text(f"{c}{i}", t)
    row = CAUSE0 + len(cl.CAUSES) + 1
    p.head(row, ["Input", "Source", "", "Where, and when viewed"])
    sources = [
        ("Ship: size, holds, fuel use at sea", "Baltic Handysize index ship, as printed by BMTI", "https://www.bmti-report.com/baltic-handysize-index-bhsi/ , 28 Dec 2026"),
        ("Fuel prices", "ENGINE, Singapore averages 1 to 22 Dec 2026", "https://engine.online/news/east-of-suez-market-update-22-dec-85e6 , 28 Dec 2026"),
        ("Distances", "US NGA, Pub. 151, 11th edition 2001", "msi.nga.mil, read in the archived copy of 24 May 2024 on web.archive.org; the entries used are listed in docs/sources.md"),
        ("Meaning of the terms", "Laytime Definitions for Charter Parties 2013", "https://bimco.org/media/qy2neqim/laytime-definitions-for-charter-parties-2013-v2.pdf , 28 Dec 2026"),
        ("Cargoes, freight, commissions, port costs, port times", "made up", "freight set so that the round trips earn near the market reported on 18 December 2026; links in docs/sources.md"),
        ("Fuel in port, stores on board, weather margin, stowage", "assumption", ""),
        ("Both port stays and all claims", "made up", ""),
    ]
    for i, (a, b, c) in enumerate(sources, row + 1):
        p.text(f"A{i}", a, wrap=True)
        p.ws.merge_cells(f"B{i}:C{i}")
        p.text(f"B{i}", b, wrap=True)
        p.text(f"D{i}", c, wrap=True)
        p.ws.row_dimensions[i].height = 27
    row += len(sources) + 2
    p.head(row, ["Published example (fixed figures from the Python program)", "Published", "Ours", "Remark"])
    r = published.results()
    shown = [("Voyage, cement Colombo to Livorno: USD per day", r["voyages"]["cement"]["per day"], ""), ("Voyage, coal Kalimantan to India: USD per day", r["voyages"]["coal"]["per day"], "the source rounds to whole tonnes and thousands")]
    for i, (a, q, note) in enumerate(shown, row + 1):
        for c, value in zip("ABCD", (a, q["published"], q["ours"], note)):
            p.text(f"{c}{i}", value, wrap=c in "AD")
    for i, (k, q) in enumerate(r["laytime"].items(), row + 3):
        for c, value in zip("ABCD", (f"Laytime example {k}: USD, minus = despatch", q["published_usd"], q["our_usd"], q["note"])):
            p.text(f"{c}{i}", value, wrap=c in "AD")
        if q["note"]:
            p.ws.row_dimensions[i].height = 40
    for i in range(row + 1, row + 9):
        for c in "BC":
            p.ws[f"{c}{i}"].number_format = USD2
    for cells in p.ws.iter_rows(min_row=5, max_row=row + 8, max_col=4):
        for c in cells:
            if c.fill != HEAD:
                c.alignment = Alignment(wrap_text=c.alignment.wrap_text, vertical="top")
    p.ws.print_area = f"A1:D{row + 8}"


# ---------------------------------------------------------------------------------------------------- Start

def write_start(p: Page, x: Inputs, v: dict, d: dict, a: dict, b: dict, c: dict) -> None:
    rows = decide.compare(x.ship, x.cargoes, x.market)
    p.section(4, "Which cargo earns most per day?", "G")
    p.head(5, ["Cargo", "Freight USD/t", "USD a day, voyage alone", "Rank", "USD a day, round trip", "Rank", "Loads, ends"])
    for i, r in enumerate(rows):
        n, g = 6 + i, x.cargoes[i]
        col = "BCD"[i]
        for cell, src, value, fmt in zip("ABCDEF", "ACEFHI", (r["name"], r["freight"], r["alone"], r["rank_alone"], r["back"], r["rank_back"]), (None, USD2, USD, None, USD, None)):
            p.put(f"{cell}{n}", f"=Decisions!{src}{6 + i}", value, fmt, bold=cell in "EF")
        p.put(f"G{n}", f'=Voyage!{col}{v["from"]}&" to "&Voyage!{col}{v["to"]}', f"{g.load_port} to {g.discharge_port}")
    p.text("A9", f"Round trip: with the empty trip back to {cases.OPEN_PORT}, so that all three start and end at the same place.", color="595959")
    p.section(11, "Laytime", "G")
    p.head(12, ["", "Laytime allowed", "Laytime used", "On demurrage", "Saved", "USD", "Who pays"])
    for n, label, y in ((13, "Load port", a), (14, "Discharge port", b)):
        s, t = y["statement"], y["terms"]
        p.text(f"A{n}", label)
        p.ws[f"A{n}"].border = THIN
        for cell, key, value in zip("BCDE", ("allowed", "used", "late", "saved"), (s.allowed, s.used, s.on_demurrage, s.saved)):
            p.put(f"{cell}{n}", f"={y['sheet']}{y['r_' + key]}", value / 1440, HOURS)
        p.put(f"F{n}", f"={y['sheet']}{y['r_demusd']}+{y['sheet']}{y['r_desusd']}", round(abs(s.amount), 2), USD, bold=True)
        p.put(f"G{n}", f"={y['sheet']}{y['r_who']}", "charterer pays demurrage" if s.on_demurrage else "owner pays despatch" if s.saved else "nothing to pay")
    p.section(16, "Claim against the load port", "G")
    q = c["claim"]
    p.head(17, ["Claim", "Claimed USD", "Own USD", "Too high by"])
    p.put("A18", "=Claim!C4", q.name)
    p.put("B18", "=Claim!C12", q.amount, USD)
    p.put("C18", "=Claim!D12", round(max(0, a["statement"].amount), 2), USD)
    p.put("D18", "=Claim!E12", q.amount - round(max(0, a["statement"].amount), 2), USD, bold=True)
    for i, (name, r) in enumerate(c["rows"].items()):
        cell = 19 + i
        p.text(f"A{cell}", "   " + name, color="404040")
        p.put(f"D{cell}", f"=Claim!D{r}", c["rounding"] if name == cl.ROUNDING[0] else sum(f.money for f in c["found"] if f.cause == name), "+#,##0;-#,##0;-")
    end = 19 + len(c["rows"])
    p.section(end + 1, "Checks", "G")
    checks = [("Both time sheets have enough lines", f'=IF(AND({a["sheet"]}{a["r_ok"]}="yes",{b["sheet"]}{b["r_ok"]}="yes"),"yes","no")', "yes"),
              ("Both statements of facts can be used", f'=IF(AND({a["sheet"]}{a["r_log"]}="yes",{b["sheet"]}{b["r_log"]}="yes"),"yes","no")', "yes"),
              ("The differences add up to the whole difference", f'=IF({c["ok"]}="adds up to the whole difference","yes","no")', "yes")]
    for i, (label, f, value) in enumerate(checks, end + 2):
        p.text(f"A{i}", label)
        p.put(f"D{i}", f, value)
    n = end + 6
    p.section(n, "How to use it", "G")
    for i, t in enumerate(["Voyage: type ship, prices and cargoes in the yellow cells. Every step is one line.",
                           "Decisions: compare the cargoes, ask for the freight you need, look at speed and what-ifs.",
                           "Load port, Discharge port: type the terms, the notice and the statement of facts. The time sheet writes itself.",
                           "Claim: choose a claim by number, or type one. Each difference shows its hours, its money and what it rests on.",
                           "Learning example. Ship name, cargoes, freight, port stays and claims are made up; sources are on the last sheet."], n + 1):
        p.text(f"A{i}", t)
    p.ws.print_area = f"A1:G{n + 5}"
    p.ws.page_setup.fitToHeight = 1


# ---------------------------------------------------------------------------------------------------- file and comparison

def remove_names(path: Path) -> None:
    """Spreadsheet programs store the account name of whoever saved the file. Take it out."""
    with zipfile.ZipFile(path) as z:
        parts = {i: z.read(i) for i in z.infolist() if not i.is_dir() and i.filename != "docProps/custom.xml"}
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for info, data in parts.items():
            if info.filename == "docProps/core.xml":
                data = re.sub(rb"(<cp:lastModifiedBy>).*?(</cp:lastModifiedBy>)", rb"\1" + NAME.encode() + rb"\2", data, flags=re.S)
            if info.filename in ("[Content_Types].xml", "_rels/.rels"):
                data = re.sub(rb"<(Override|Relationship)\b[^>]*docProps/custom\.xml[^>]*/>", b"", data)
            z.writestr(info.filename, data)


def compare(shown, want: dict) -> list[str]:
    """Cells whose stored value is not the expected one. `shown` is the workbook opened with data_only=True."""
    wrong = []
    for (sheet, cell), x in want.items():
        got = shown[sheet][cell].value
        if isinstance(got, timedelta):
            got = got.total_seconds() / 86400
        elif hasattr(got, "hour") and not isinstance(got, datetime):
            got = (got.hour * 60 + got.minute) / 1440
        if x == "":
            ok = got in (None, "")
        elif isinstance(x, datetime):
            ok = isinstance(got, datetime) and abs((got - x).total_seconds()) < 0.5
        elif isinstance(x, (int, float)):
            ok = isinstance(got, (int, float)) and not isinstance(got, bool) and abs(got - x) < 1e-6 * max(1, abs(x))
        else:
            ok = got == x
        if not ok:
            wrong.append(f"{sheet}!{cell}: shows {got!r}, expected {x!r}")
    return wrong
