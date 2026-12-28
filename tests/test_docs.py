"""The README quotes results/, and results/ can be made again."""
import json
import re

import run
from desk import study


def stored(name):
    return json.loads((run.ROOT / "results" / f"{name}.json").read_text(encoding="utf-8"))


def test_readme_is_up_to_date():
    text = run.render()
    assert (run.ROOT / "README.md").read_text(encoding="utf-8") == text and "{{" not in text


def test_results_can_be_made_again():
    again = lambda x: json.loads(json.dumps(x))
    assert again(study.example()) == stored("example") and again(study.published_results()) == stored("published")


def test_marks_of_the_design():
    r, m = stored("random_stays"), stored("mutations")
    assert r["stays"] == 500 and r["different"] == r["false_alarms"] == 0 and r["correct_claims"] >= 100
    assert m["planted"] == m["noticed"] >= 20
    p = stored("published")
    assert all(abs(x["difference_percent"]) <= 0.5 for v in p["voyages"].values() for x in v.values())
    assert [k for k, x in p["laytime"].items() if x["published_minutes"] != x["our_minutes"]] == ["3"]


def test_sentences_of_the_readme_that_are_not_figures():
    x = stored("example")
    a, b, c = x["cargoes"]
    assert (a["rank_back"], c["rank_alone"], a["rank_alone"]) == (1, 1, 3) and float(c["freight"]) > float(b["freight"]) > float(a["freight"])
    assert x["claims"][0]["found"] == {} and len(x["claims"][8]["found"]) == 7 and all(len(y["found"]) == 1 for y in x["claims"][1:8])


def test_files_hold_no_path_of_a_computer():
    files = [p for p in run.ROOT.rglob("*") if p.suffix in (".py", ".md", ".json", ".yml", ".ps1", ".txt", ".ini") and not {".git", ".venv", "build"} & set(p.parts)]
    assert len(files) > 20
    assert [p.name for p in files if re.search(r"[A-Z]:[\\/](Users|home)|/c/Users|AppData", p.read_text(encoding="utf-8")) and p.name != "test_docs.py"] == []
