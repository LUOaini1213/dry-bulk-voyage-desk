"""Plant one mistake at a time in a copy of the code and confirm that the tests notice it. Result: results/mutations.json"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V, L, C, D, W, P = (f"desk/{n}.py" for n in ("voyage", "laytime", "claim", "decide", "workbook", "published"))
FAST = ["tests/test_voyage.py", "tests/test_laytime.py", "tests/test_claim.py", "tests/test_published.py"]
MUTANTS = [
    ("commission forgotten", V, "return self.gross - self.commission", "return self.gross"),
    ("weather margin taken off, not added", V, "* (1 + margin)", "* (1 - margin)"),
    ("fuel grows with the square of the speed", V, "return constant + factor * knots ** 3", "return constant + factor * knots ** 2"),
    ("the largest limit decides the cargo", V, "min(limits, key=limits.get)", "max(limits, key=limits.get)"),
    ("ballast and laden fuel swapped", V, "empty, full = fuel_at(ship.ballast_curve, ship.ballast_knots), fuel_at(ship.laden_curve, ship.laden_knots)",
     "full, empty = fuel_at(ship.ballast_curve, ship.ballast_knots), fuel_at(ship.laden_curve, ship.laden_knots)"),
    ("laden leg at ballast speed", V, "sea_days(cargo.laden_nm, ship.laden_knots, margin)", "sea_days(cargo.laden_nm, ship.ballast_knots, margin)"),
    ("canal costs left out", V, "+ cargo.canal_cost + cargo.other_cost", "+ cargo.other_cost"),
    ("waiting burns as much as working cranes", V, 'Part("waiting to load", cargo.wait_load, ship.fuel_waiting', 'Part("waiting to load", cargo.wait_load, ship.fuel_working'),
    ("the trip back is not counted", V, "    if back:\n", "    if False:\n"),
    ("freight needed without commission", V, "/ (e.cargo_t * (1 - commission))", "/ e.cargo_t"),
    ("fuel level ignored in the speed table", D, "return price(replace(ship, ballast_knots=knots, laden_knots=knots), cargo, m, True, fuel_x)", "return price(replace(ship, ballast_knots=knots, laden_knots=knots), cargo, m, True)"),
    ("what-if leaves the trip back out", D, "replace(m, margin=m.margin + x.margin), True, x.fuel_x)", "replace(m, margin=m.margin + x.margin), False, x.fuel_x)"),
    ("rain stops the clock on demurrage", L, "    if left <= 0:\n        return True,", '    if left <= 0:\n        return state != RAIN,'),
    ("a Sunday stops the clock on demurrage", L, "    if left <= 0:\n        return True,", "    if left <= 0:\n        return not excepted,"),
    ("ship's own time is paid on demurrage", L, "    if state == SHIP:\n", "    if state == SHIP and left > 0:\n"),
    ("rain always counts", L, "    if state == RAIN and terms.rain_excepted:\n", "    if False:\n"),
    ("SHEX read as unless used", L, "used = state == WORKING and terms.sundays == SHEX_UU", "used = state == WORKING"),
    ("unless used: the whole Sunday counts", L, "used = state == WORKING and terms.sundays == SHEX_UU", "used = terms.sundays == SHEX_UU"),
    ("Sundays excepted under SHINC", L, "excepted = bool(rest) and terms.sundays != SHINC", "excepted = bool(rest)"),
    ("holidays forgotten", L, "return d.weekday() != 6 and d not in terms.holidays", "return d.weekday() != 6"),
    ("Saturday treated like a weekday in the office", L, "closes = terms.saturday_closes if d.weekday() == 5 else terms.closes", "closes = terms.closes"),
    ("a notice at the closing minute is too late", L, "or t > closes:", "or t >= closes:"),
    ("a notice at noon counts as afternoon", L, "<= 12 * 60:", "< 12 * 60:"),
    ("turn time forgotten", L, "return counted + timedelta(minutes=whole(terms.turn_hours * 60))", "return counted"),
    ("work before laytime starts always counts", L, "not (terms.used_before_start and state == WORKING)", "not (state == WORKING)"),
    ("the line does not end when laytime runs out", L, "            ends.append(now + timedelta(minutes=left))", "            pass"),
    ("the line does not end at midnight", L, "ends = [at(now.date(), DAY), stay.completed", "ends = [at(now.date(), 40 * DAY), stay.completed"),
    ("full despatch in place of half", L, "terms.demurrage * terms.despatch_share", "terms.demurrage"),
    ("all time saved paid under laytime saved", L, "(counts or terms.all_time_saved)", "True"),
    ("laytime allowed cut to whole hours", L, "whole(terms.cargo_t / terms.rate_t_day * DAY)", "whole(terms.cargo_t / terms.rate_t_day * 24) * 60"),
    ("half a minute rounded to the even minute", L, "return math.floor(round(x, 6) + 0.5)", "return round(x)"),
    ("a log that begins after laytime starts is accepted", L, "    if times[0] > starts:\n", "    if False:\n"),
    ("a log out of order is accepted", L, "if any(b <= a for a, b in zip(times, times[1:])):", "if False:"),
    ("a claim that counts too little is not listed", C, "if claimed != own:", "if claimed > own:"),
    ("the claim's own sum is not checked", C, 'head("adding", adding, adding * per_minute)', "pass"),
    ("periods missing from the claim are not noticed", C, 'head("missing", missing, missing * per_minute)', "pass"),
    ("differences priced at the claimed rate", C, "per_minute = terms.demurrage / DAY", "per_minute = claim.rate / DAY"),
    ("rate difference on own time, not claimed time", C, "claim.on_demurrage / DAY * (claim.rate - terms.demurrage)", "s.on_demurrage / DAY * (claim.rate - terms.demurrage)"),
    ("the reason is read from the line before", C, "if x.start <= start][-1]", "if x.start < start or x is s.lines[0]][-1]"),
    ("a day of a claim is named after its first line", C, "    if not not_counted:\n        return OUTSIDE\n", "    return CAUSES[reason][0], CAUSES[reason][2]\n"),
    ("two reasons in one day: the first is taken", C, "return fits[0] if len(fits) == 1 else SEVERAL", "return (fits or list(not_counted))[0]"),
    ("rain taken off on demurrage passes as time left out", C, "if counted_until(s, start) >= s.allowed:", "if False:"),
    ("a correct claim in whole dollars is flagged", C, "return abs(x.money) >= ONE_DOLLAR", "return abs(x.money) >= 0.01"),
    ("two dollars pass as rounding", C, "ONE_DOLLAR = 0.999999", "ONE_DOLLAR = 1.999999"),
    ("the small lines vanish without being shown", C, "return sum(x.money for x in pieces(claim, s, terms) if not matters(x))", "return 0.0"),
    ("the extra day of the published example taken over", P, "31 * DAY + 16 * 60 + 40", "30 * DAY + 16 * 60 + 40"),
    ("workbook: rain excepted also on demurrage", W, 'IF(OR(P{n}=1,AND(D{n}="Rain",{at["rain"]}="yes")),"On demurrage, no exceptions"', 'IF(OR(P{n}=1,AND(D{n}="Rain",{at["rain"]}="yes")),"Rain"'),
    ("workbook: weather margin missing on the laden leg", W, "{nl}/(24*[vl])*(1+[margin])", "{nl}/(24*[vl])"),
    ("workbook: needed freight without the trip back", W, "{cargo('fc', c)}+{cargo('frc', c)}+", "{cargo('fc', c)}+"),
    ("workbook: the calendar begins with the log, not the notice", W, "=INT(MIN({at['nor']},B{FACT0}))", "=INT(B{FACT0})"),
    ("workbook: minutes of rain in a day are not looked up", W, '"AE": ("Rain",)', '"AE": ("rain?",)'),
    ("the comparison of cells skips text", W, "            ok = got == x\n", "            ok = True\n"),
    ("one stored value in the workbook is old", "results/voyage_desk.xlsx", None, None),
    ("the account name stays in the file", "results/voyage_desk.xlsx", None, None),
]


def damage(folder: Path, what: str, name: str, old: str, new: str) -> None:
    if name.endswith("xlsx"):                                        # changed inside the zip, so that all other stored values stay as they are
        with zipfile.ZipFile(folder / name) as z:
            parts = {i: z.read(i) for i in z.namelist()}
        part, pattern, by = (("docProps/core.xml", rb"(<cp:lastModifiedBy>)[^<]*", rb"\1somebody") if "name" in what else
                             ("xl/worksheets/sheet2.xml", rb'(<c r="B65"[^>]*>.*?<v>)[^<]*', rb"\g<1>21.5"))
        parts[part], times = re.subn(pattern, by, parts[part], count=1, flags=re.S)
        if times != 1:
            raise SystemExit(f"cannot plant {what!r}")
        with zipfile.ZipFile(folder / name, "w", zipfile.ZIP_DEFLATED) as z:
            for i, data in parts.items():
                z.writestr(i, data)
        return
    code = (folder / name).read_text(encoding="utf-8")
    if code.count(old) != 1:
        raise SystemExit(f"cannot plant {what!r}: pattern found {code.count(old)} times")
    (folder / name).write_text(code.replace(old, new), encoding="utf-8", newline="\n")


def run(job) -> tuple[str, int]:
    folder, what, name, old, new = job
    shutil.copytree(ROOT, folder, ignore=shutil.ignore_patterns(".venv", ".git", "__pycache__", "build"))
    tests = FAST + ["tests/test_workbook.py"] if name is None else ["tests/test_workbook.py"] if name in (W, "results/voyage_desk.xlsx") else FAST
    if name:
        damage(folder, what, name, old, new)
    try:
        code = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", *tests], cwd=folder, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=240, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}).returncode
    except subprocess.TimeoutExpired:
        code = 99                                                    # hangs: not counted as noticed
    shutil.rmtree(folder, ignore_errors=True)
    print(code, what, flush=True)
    return what, code


def main() -> None:
    with tempfile.TemporaryDirectory() as t, ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [(Path(t) / "control", "nothing changed", None, None, None)] + [(Path(t) / str(i), *m) for i, m in enumerate(MUTANTS)]
        results = list(pool.map(run, jobs))
    if results[0][1] != 0:
        raise SystemExit("the unchanged copy does not pass its own tests, so nothing below would mean anything")
    # exit code 1 means that tests ran and failed; any other code does not show that the mistake was noticed
    each = {what: code == 1 for what, code in results[1:]}
    (ROOT / "results" / "mutations.json").write_text(json.dumps(dict(planted=len(each), noticed=sum(each.values()), each=each), indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{sum(each.values())} of {len(each)} planted mistakes noticed")
    if not all(each.values()):
        raise SystemExit("not noticed:\n  " + "\n  ".join(k for k, v in each.items() if not v))


if __name__ == "__main__":
    main()
