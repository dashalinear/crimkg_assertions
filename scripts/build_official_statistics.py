"""Official judicial statistics of 2010-2016 from the XLS forms of the Judicial Department.

The forms are downloaded by hand from https://cdep.ru (section "Data of judicial statistics",
national summary of all courts) into one folder; the site does not serve programs. The script
reads the cells by the names of rows and columns, checks the totals, and writes one row per
figure with the address of the form, the cell and the SHA-256 of the file.

Indicators:
* form No. 10.1: persons convicted and acquitted, in total and in cases of private prosecution
  (tried by justices of the peace, whose verdicts are not in the corpus);
* form No. 10.3: main penalties for the most serious offence, Art. 158(2) CC;
* form No. 6 (2013-2016): appeals and prosecutor's submissions against convictions, and
  convictions reversed and modified on appeal, all by the number of persons.

Needs xlrd (dependency group `statistics`). Usage:
    python scripts/build_official_statistics.py data/official_forms
"""

from __future__ import annotations

import csv
import hashlib
import re
import sys
from pathlib import Path

import xlrd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "references" / "official_statistics" / "cdep_2010_2016_v1.csv"
SITE = "https://cdep.ru/userimages/"
FOLDERS = {2014: "Statistika_2014/", 2015: "Statistika_2015/", 2016: "Statistika_2016/"}
FORM_NUMBER = {"k4": "10.1", "k7": "10.3", "f6": "6"}
#: Column headings of form No. 10.3 (start of the heading) for the main penalties.
PENALTIES = {
    "imprisonment": "Лишение свободы",
    "conditional_imprisonment": "Условное осуждение к лишению свободы",
    "correctional_labor": "Исправительные работы",
    "compulsory_labor": "Обязательные работы",
    "fine": "Штраф",
    "restriction_of_freedom": "Ограничение свободы",
}


def clean(value) -> str:
    return re.sub(r"\s+", " ", str(value)).strip()


def find_forms(folder: Path) -> dict[tuple[str, int], Path]:
    forms = {}
    for path in sorted(folder.glob("*.xls")):
        match = re.match(r"(k4|k7|f6)-.*?(20\d\d)\.xls$", path.name, re.I)
        if match:
            forms[(match.group(1).lower(), int(match.group(2)))] = path
    return forms


def url(path: Path, year: int) -> str:
    return SITE + FOLDERS.get(year, f"Statistika_2014/Statistika_{year}/") + path.name


class Form:
    def __init__(self, path: Path, name: str, year: int):
        self.name, self.year, self.path = name, year, path
        data = path.read_bytes()
        self.sha256 = hashlib.sha256(data).hexdigest()
        self.book = xlrd.open_workbook(file_contents=data)
        self.rows: list[dict] = []

    def number(self, sheet, row: int, col: int) -> int:
        value = sheet.cell_value(row, col)
        assert isinstance(value, float) and value == int(value), (self.path.name, row, col, value)
        return int(value)

    def put(self, indicator: str, article: str, sheet, row: int, col: int) -> int:
        value = self.number(sheet, row, col)
        self.rows.append({
            "indicator": indicator, "article": article, "year": self.year, "value": value,
            "unit": "persons", "form": FORM_NUMBER[self.name], "sheet": clean(sheet.name),
            "cell": f"R{row + 1}C{col + 1}", "file_url": url(self.path, self.year),
            "file_sha256": self.sha256,
        })
        return value


def heading_column(sheet, start: str) -> int:
    """Column whose own heading begins with `start` (the first one from the left)."""
    for col in range(sheet.ncols):
        for row in range(8):
            if clean(sheet.cell_value(row, col)).startswith(start):
                return col
    raise KeyError(start)


def row_with(sheet, pattern: str, columns: int = 3) -> int:
    regex = re.compile(pattern, re.I)
    for row in range(8, sheet.nrows):
        if regex.search(" ".join(clean(sheet.cell_value(row, c)) for c in range(columns))):
            return row
    raise KeyError(pattern)


def form_10_1(form: Form) -> int:
    sheet = form.book.sheet_by_index(1)
    convicted = heading_column(sheet, "ВСЕГО ОСУЖДЕНО")
    acquitted = heading_column(sheet, "Оправдано")
    total = row_with(sheet, r"^ИТОГО")
    private = row_with(sheet, r"частного обвинения")
    n = form.put("convicted_total", "all", sheet, total, convicted)
    form.put("acquitted", "all", sheet, total, acquitted)
    form.put("convicted_private_prosecution", "all", sheet, private, convicted)
    form.put("acquitted_private_prosecution", "all", sheet, private, acquitted)
    return n


def form_10_3(form: Form) -> None:
    sheet = form.book.sheet_by_index(1)
    row = next(r for r in range(8, sheet.nrows)
               if clean(sheet.cell_value(r, 0)).replace(" ", "") == "158ч.2")
    total = form.put("convicted_most_serious", "158-2", sheet, row,
                     heading_column(sheet, "ВСЕГО ОСУЖДЕНО"))
    known = sum(form.put(k, "158-2", sheet, row, heading_column(sheet, h))
                for k, h in PENALTIES.items())
    assert 0.75 * total <= known <= total, (form.year, known, total)


def form_6(form: Form) -> None:
    sheet = form.book.sheet_by_name("Раздел 4")
    row = row_with(sheet, r"^ВСЕГО \(сумма строк")
    flow = form.book.sheet_by_name("Разделы 1, 2, 3")
    column = next(c for r in range(flow.nrows) for c in range(flow.ncols)
                  if clean(flow.cell_value(r, c)).replace("-", "").startswith("обвинительные"))
    appealed = form.put("appeals_against_convictions", "all", flow,
                        row_with(flow, r"Всего рассмотрено жалоб"), column)
    reversed_ = form.put("convictions_reversed", "all", sheet, row,
                         heading_column(sheet, "всего отме-нено"))
    modified = form.put("convictions_modified", "all", sheet, row,
                        heading_column(sheet, "всего изменено"))
    assert reversed_ + modified < appealed


def main(argv: list[str] | None = None) -> int:
    folder = Path((argv or sys.argv[1:])[0])
    rows: list[dict] = []
    for (name, year), path in sorted(find_forms(folder).items()):
        form = Form(path, name, year)
        {"k4": form_10_1, "k7": form_10_3, "f6": form_6}[name](form)
        rows += form.rows
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} figures from {len({r['file_sha256'] for r in rows})} forms -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
