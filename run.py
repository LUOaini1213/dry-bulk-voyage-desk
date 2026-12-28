"""python run.py results | workbook | readme | all"""
import json
import re
import subprocess
import sys
from pathlib import Path

import openpyxl

from desk import study, workbook as w

ROOT = Path(__file__).resolve().parent


def store(name: str, data) -> None:
    (ROOT / "results" / f"{name}.json").write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def results() -> None:
    store("example", study.example())
    store("published", study.published_results())
    store("random_stays", study.random_stays())
    print("results: written")


def recalculate(path: Path, pdf: Path | None = None) -> str:
    """Windows with WPS Spreadsheets; the script starts it hidden and closes it."""
    extra = ["-Pdf", str(pdf)] if pdf else []
    done = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "tools" / "recalculate.ps1"), "-Path", str(path), *extra],
                          capture_output=True, text=True, errors="replace")
    if done.returncode:
        raise SystemExit(done.stdout + done.stderr)
    return done.stdout.strip()


def workbook() -> None:
    book, want = w.build()
    book.save(w.PATH)
    pdf = ROOT / "build" / "workbook.pdf"
    pdf.parent.mkdir(exist_ok=True)
    recalculate(w.PATH, pdf)
    w.remove_names(w.PATH)
    wrong = w.compare(openpyxl.load_workbook(w.PATH, data_only=True), want)
    store("workbook", dict(formula_cells=len(want), different=len(wrong)))
    print(f"workbook: {len(want)} formula cells, {len(wrong)} different", *wrong[:20], sep="\n  ")


def picture() -> None:
    """The time sheet as printed. Needs the package pymupdf."""
    import pymupdf
    page = pymupdf.open(ROOT / "build" / "workbook.pdf")[5]
    page.get_pixmap(dpi=170, clip=pymupdf.Rect(25, 35, 818, 337)).save(ROOT / "docs" / "time_sheet.png")


def render() -> str:
    """README.md is docs/README.in.md with the figures filled in from results/."""
    data = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (ROOT / "results").glob("*.json")}

    def figure(match) -> str:
        x = data
        for key in match[1].split("."):
            x = x[int(key)] if isinstance(x, list) else x[key]
        if isinstance(x, float):
            x = int(x) if x == int(x) else x
        return f"{x:,}" if isinstance(x, (int, float)) else str(x)

    return re.sub(r"\{\{([^}]+)\}\}", figure, (ROOT / "docs" / "README.in.md").read_text(encoding="utf-8"))


def readme() -> None:
    (ROOT / "README.md").write_text(render(), encoding="utf-8", newline="\n")
    print("readme: written")


if __name__ == "__main__":
    steps = dict(results=[results], workbook=[workbook, picture], readme=[readme], all=[results, workbook, picture, readme])
    if len(sys.argv) != 2 or sys.argv[1] not in steps:
        raise SystemExit(__doc__)
    for step in steps[sys.argv[1]]:
        step()
