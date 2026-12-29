"""results/voyage_desk.xlsx holds live formulas and the values WPS worked out for them. Both must match the program."""
import json
import zipfile

import openpyxl
import pytest

from desk import cases, workbook as w


@pytest.fixture(scope="module")
def made():
    return w.build()


@pytest.fixture(scope="module")
def shown():
    return openpyxl.load_workbook(w.PATH, data_only=True)


@pytest.fixture(scope="module")
def stored():
    return openpyxl.load_workbook(w.PATH)


def result(name):
    return json.loads((w.ROOT / "results" / f"{name}.json").read_text(encoding="utf-8"))


def formulas(book):
    plain = lambda v: v.replace(" ", "").replace("'", "").upper()
    return {(s.title, c.coordinate): plain(c.value) for s in book for row in s.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("=")}


def test_every_formula_cell_shows_the_programs_value(made, shown):
    assert w.compare(shown, made[1]) == []
    assert result("workbook") == dict(formula_cells=len(made[1]), different=0)


def test_the_comparison_notices_changes(made):
    book = openpyxl.load_workbook(w.PATH, data_only=True)
    book["Voyage"]["B65"].value += 0.01
    book["Load port"]["J70"].value = "x"
    book["Claim"]["D16"].value = None
    book["Load port"]["B62"].value = None
    assert sorted(x.split(":")[0] for x in w.compare(book, made[1])) == ["Claim!D16", "Load port!B62", "Load port!J70", "Voyage!B65"]


def test_the_stored_formulas_are_the_ones_this_code_writes(made, stored):
    assert formulas(stored) == formulas(made[0]) and formulas(stored).keys() == made[1].keys()


def test_typed_cells_are_the_example(made, stored):
    typed = lambda book: {(s.title, c.coordinate): c.value for s in book for row in s.iter_rows() for c in row if c.value is not None and not str(c.value).startswith("=")}
    a, b = typed(made[0]), typed(stored)
    assert a.keys() == b.keys()
    assert [k for k in a if a[k] != b[k] and not (isinstance(a[k], float) and a[k] == pytest.approx(b[k])) and str(a[k]) != str(b[k]) and not hasattr(b[k], "hour")] == []


def test_the_formulas_do_not_depend_on_the_inputs(made):
    """So a changed input cell gives what the program gives for that input: see the next test."""
    from dataclasses import replace
    x = w.Inputs(ship=replace(cases.SHIP_H, laden_knots=13), chosen=2, target=1, claim_no=3, load=(cases.DISCHARGE_TERMS, cases.DISCHARGE), discharge=(cases.LOAD_TERMS, cases.LOAD))
    assert formulas(w.build(replace(x, load=(cases.LOAD_TERMS, cases.LOAD)))[0]) == formulas(made[0])


def test_other_inputs_were_recalculated_and_equal_too():
    x = result("workbook_other_inputs")
    assert x["sets"] == len(x["each"]) >= 15 and x["different"] == 0 and x["formula_cells"] > 30000


def test_typing_mistakes_in_the_log_are_pointed_out():
    """Recalculated in WPS by tools/check_other_inputs.py."""
    x = result("workbook_other_inputs")["typing_mistakes"]
    assert len(x) == 7 and [k for k, y in x.items() if not y["as_it_must"]] == []


def test_form(stored, shown):
    assert 1 <= len(stored.sheetnames) <= 7
    assert [(s.title, c.coordinate) for s in shown for row in s.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("#")] == []
    typed = [c for s in stored for row in s.iter_rows() for c in row if c.fill.fgColor.rgb == "FFFFF2CC"]
    assert len(typed) > 300 and not [c for c in typed if isinstance(c.value, str) and c.value.startswith("=")]
    assert all(s.print_area for s in stored) and all(s.sheet_properties.pageSetUpPr.fitToPage for s in stored)


def test_no_macro_no_link_and_nobodys_name():
    with zipfile.ZipFile(w.PATH) as z:
        names = z.namelist()
        text = b"".join(z.read(n) for n in names if n.endswith((".xml", ".rels")))
    assert not [n for n in names if "vba" in n.lower() or "externalLink" in n] and "docProps/custom.xml" not in names
    assert b"C:\\" not in text and b"C:/" not in text and b"Users" not in text
    p = openpyxl.load_workbook(w.PATH, read_only=True).properties
    assert (p.creator, p.lastModifiedBy) == (w.NAME, w.NAME)
