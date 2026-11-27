"""Build the thesis as a Word document formatted after the ITMO requirements (GOST 7.32-2017).

Input: the Markdown drafts in thesis/ (local only), the annotation guidelines, the
formatted references (references/gost.json) and the figures (build/figures/).
Output: build/thesis.docx and build/citations.json (cited keys in order and the shares of
VAK and Scopus/WoS sources among the cited recent sources).

Formatting: A4; margins left 30 mm, right 15 mm, top and bottom 20 mm; Times New Roman
14 pt; line spacing 1.5; justified text with a first-line indent of 1.25 cm; page numbers
at the bottom centre; an automatic table of contents; every chapter and structural element
on a new page; "Table N – Title" above a table on the left; "Figure N – Title" below a
figure in the centre; formulas centred with the number in parentheses on the right;
references numbered in the order of first citation and cited in square brackets.

The table of contents and the page numbers are filled in by Word (scripts/render_pdf.ps1).

Usage:
    python scripts/build_thesis.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
THESIS = ROOT / "thesis"
BUILD = ROOT / "build"
FONT = "Times New Roman"
INDENT = Cm(1.25)
TEXT_WIDTH = Mm(210 - 30 - 15)

PARTS = [
    ("front_matter.md", None),
    ("introduction.md", None),
    ("chapter_1.md", None),
    ("chapter_2.md", None),
    ("chapter_3.md", None),
    ("chapter_4.md", None),
    ("chapter_5.md", None),
    ("conclusion.md", None),
    ("__references__", None),
    ("__appendix_a__", "A"),
    ("appendix_b.md", "B"),
    ("appendix_c.md", "C"),
    ("appendix_d.md", "D"),
    ("appendix_e.md", "E"),
]
STRUCTURAL = {"CONTENTS", "ABBREVIATIONS", "TERMS AND DEFINITIONS", "INTRODUCTION",
              "CONCLUSION", "REFERENCES"}

CITE = re.compile(r"\[(@[^\]]+)\]")
COMMENT = re.compile(r"<!--.*?-->", re.S)
INLINE = re.compile(
    r"(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|`[^`]+`|\[\[[^\]]+\]\]|\[ПРОВЕРИТЬ[^\]]*\]"
    r"|\[([^\]]+)\]\(([^)]+)\))"
)


class Citations:
    def __init__(self, gost: dict[str, str]):
        self.gost = gost
        self.order: list[str] = []
        self.missing: set[str] = set()

    def number(self, key: str) -> int:
        if key not in self.gost:
            self.missing.add(key)
        if key not in self.order:
            self.order.append(key)
        return self.order.index(key) + 1

    def render(self, inner: str) -> str:
        keys = [k.strip().lstrip("@") for k in inner.split(";")]
        nums = sorted({self.number(k) for k in keys})
        parts, i = [], 0
        while i < len(nums):
            j = i
            while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
                j += 1
            parts.append(str(nums[i]) if j == i else (
                f"{nums[i]}, {nums[j]}" if j == i + 1 else f"{nums[i]}–{nums[j]}"))
            i = j + 1
        return "[" + ", ".join(parts) + "]"


# -- low-level formatting ---------------------------------------------------------------

def set_run_font(run, size=14, bold=None, italic=None, mono=False):
    run.font.name = "Courier New" if mono else FONT
    run.font.size = Pt(size)
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        fonts.set(qn(attr), "Courier New" if mono else FONT)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def paragraph_format(p, indent=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY, spacing=1.5,
                     before=0, after=0):
    f = p.paragraph_format
    f.first_line_indent = INDENT if indent else Cm(0)
    f.alignment = align
    f.line_spacing = spacing
    f.space_before = Pt(before)
    f.space_after = Pt(after)
    f.widow_control = True


def add_inline(p, text: str, cites: Citations, size=14, base_bold=False, base_italic=False):
    text = CITE.sub(lambda m: cites.render(m.group(1)), text)
    text = text.replace("\\|", "|")
    pos = 0
    for m in INLINE.finditer(text):
        if m.start() > pos:
            set_run_font(p.add_run(text[pos:m.start()]), size, base_bold, base_italic)
        token = m.group(0)
        if token.startswith("**"):
            set_run_font(p.add_run(token[2:-2]), size, True, base_italic)
        elif token.startswith("`"):
            set_run_font(p.add_run(token[1:-1]), size - 2, base_bold, base_italic, mono=True)
        elif token.startswith("[[") or token.startswith("[ПРОВЕРИТЬ"):
            run = p.add_run(token)
            set_run_font(run, size, base_bold, base_italic)
            run.font.highlight_color = WD_COLOR_INDEX.YELLOW
        elif token.startswith("["):
            set_run_font(p.add_run(m.group(2)), size, base_bold, base_italic)
        else:
            set_run_font(p.add_run(token[1:-1]), size, base_bold, True)
        pos = m.end()
    if pos < len(text):
        set_run_font(p.add_run(text[pos:]), size, base_bold, base_italic)


def add_field(paragraph, instruction: str, placeholder: str = ""):
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    begin.set(qn("w:dirty"), "true")
    run._element.append(begin)
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction
    run._element.append(instr)
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    run._element.append(sep)
    text = OxmlElement("w:t")
    text.text = placeholder
    run._element.append(text)
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._element.append(end)
    set_run_font(run)
    return run


def configure(doc: Document) -> None:
    section = doc.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    section.left_margin, section.right_margin = Mm(30), Mm(15)
    section.top_margin, section.bottom_margin = Mm(20), Mm(20)
    section.footer_distance = Mm(10)
    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(14)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    paragraph_format(normal)
    for level, name in ((1, "Heading 1"), (2, "Heading 2"), (3, "Heading 3")):
        style = doc.styles[name]
        style.font.name = FONT
        style.font.size = Pt(14)
        style.font.bold = True
        style.font.italic = False
        style.font.color.rgb = RGBColor(0, 0, 0)
        rpr = style.element.get_or_add_rPr()
        fonts = rpr.find(qn("w:rFonts"))
        if fonts is None:
            fonts = OxmlElement("w:rFonts")
            rpr.append(fonts)
        for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            fonts.set(qn(attr), FONT)
        for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
            if fonts.get(qn(attr)) is not None:
                del fonts.attrib[qn(attr)]
        f = style.paragraph_format
        f.line_spacing = 1.5
        f.space_before = Pt(0 if level == 1 else 12)
        f.space_after = Pt(12 if level == 1 else 6)
        f.keep_with_next = True
        f.first_line_indent = INDENT
        f.alignment = WD_ALIGN_PARAGRAPH.LEFT
    props = doc.core_properties
    props.author = "Daria Ryzhikova"
    props.last_modified_by = "Daria Ryzhikova"
    props.title = ("Investigation of Methods for Contextual Resolution of Extracted Assertions "
                   "and Evaluation of Their Effectiveness Based on a Knowledge Graph for "
                   "Structuring a Corpus of Court Decisions")
    props.subject = "Master's thesis, ITMO University"
    props.comments = ""
    props.keywords = "knowledge graph; court decisions; assertion status"


def page_numbers(section, show: bool) -> None:
    footer = section.footer
    footer.is_linked_to_previous = False
    p = footer.paragraphs[0]
    for run in list(p.runs):
        run._element.getparent().remove(run._element)
    if show:
        paragraph_format(p, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, spacing=1.0)
        add_field(p, "PAGE", "1")


# -- blocks -------------------------------------------------------------------------------

class Builder:
    def __init__(self, cites: Citations):
        self.doc = Document()
        configure(self.doc)
        self.cites = cites
        self.appendix: str | None = None
        self.appendix_tables = 0
        self.pending_caption = None

    # headings
    def heading(self, level: int, text: str):
        doc = self.doc
        if level == 1:
            p = doc.add_paragraph(style="Heading 1")
            p.paragraph_format.page_break_before = True
            centred = text in STRUCTURAL or text.startswith("APPENDIX")
            if centred:
                p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.first_line_indent = Cm(0)
            add_inline(p, text, self.cites, base_bold=True)
            if text.startswith("APPENDIX"):
                p.paragraph_format.space_after = Pt(0)
            return
        style = "Heading 2" if level == 2 else "Heading 3"
        p = doc.add_paragraph(style=style)
        if self.appendix and level == 2 and self.pending_appendix_title:
            p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.space_before = Pt(0)
            self.pending_appendix_title = False
        add_inline(p, text, self.cites, base_bold=True)

    def paragraph(self, text: str, indent=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY, italic=False):
        p = self.doc.add_paragraph()
        paragraph_format(p, indent=indent, align=align)
        add_inline(p, text, self.cites, base_italic=italic)
        return p

    def caption(self, text: str, figure: bool = False):
        p = self.doc.add_paragraph()
        if figure:
            paragraph_format(p, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, after=6)
        else:
            paragraph_format(p, indent=False, align=WD_ALIGN_PARAGRAPH.LEFT, before=6)
            p.paragraph_format.keep_with_next = True
        add_inline(p, text, self.cites)

    def formula(self, expr: str, number: str):
        p = self.doc.add_paragraph()
        paragraph_format(p, indent=False, align=WD_ALIGN_PARAGRAPH.LEFT, before=6, after=6)
        tabs = p.paragraph_format.tab_stops
        tabs.add_tab_stop(int(TEXT_WIDTH / 2), WD_TAB_ALIGNMENT.CENTER)
        tabs.add_tab_stop(int(TEXT_WIDTH), WD_TAB_ALIGNMENT.RIGHT)
        set_run_font(p.add_run("\t" + expr + "\t" + number))

    def code(self, lines: list[str]):
        for line in lines:
            p = self.doc.add_paragraph()
            paragraph_format(p, indent=False, align=WD_ALIGN_PARAGRAPH.LEFT, spacing=1.0)
            set_run_font(p.add_run(line if line else " "), 10, mono=True)

    def table(self, rows: list[list[str]]):
        doc = self.doc
        ncols = max(len(r) for r in rows)
        t = doc.add_table(rows=len(rows), cols=ncols)
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, row in enumerate(rows):
            for j in range(ncols):
                cell = t.cell(i, j)
                cell.paragraphs[0].text = ""
                p = cell.paragraphs[0]
                paragraph_format(p, indent=False, align=WD_ALIGN_PARAGRAPH.LEFT, spacing=1.0)
                value = row[j] if j < len(row) else ""
                add_inline(p, value, self.cites, size=12, base_bold=(i == 0))
        # header row repeats on every page
        trpr = t.rows[0]._tr.get_or_add_trPr()
        header = OxmlElement("w:tblHeader")
        header.set(qn("w:val"), "true")
        trpr.append(header)
        spacer = doc.add_paragraph()
        paragraph_format(spacer, indent=False, spacing=1.0)

    def figure(self, caption: str, path: str):
        image = ROOT / path
        p = self.doc.add_paragraph()
        paragraph_format(p, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, before=6)
        p.paragraph_format.keep_with_next = True
        if image.exists():
            p.add_run().add_picture(str(image), width=Cm(16))
        else:
            add_inline(p, f"[[RESULT: figure {path} not built]]", self.cites)
        self.caption(caption, figure=True)

    # markdown -------------------------------------------------------------------------
    def markdown(self, text: str, appendix: str | None = None):
        self.appendix = appendix
        self.pending_appendix_title = appendix is not None
        text = re.sub(r"[ \t]*<!--.*?-->", "", text, flags=re.S)
        lines = text.split("\n")
        i = 0
        para: list[str] = []

        def flush():
            if para:
                joined = " ".join(s.strip() for s in para).strip()
                if joined:
                    if re.match(r"^(Table|Figure) [A-Z0-9]+\.\d+ – ", joined):
                        self.caption(joined)
                    else:
                        self.paragraph(joined)
                para.clear()

        while i < len(lines):
            line = lines[i]
            stripped = line.strip()
            if not stripped:
                flush()
                i += 1
                continue
            if stripped.startswith("```"):
                flush()
                block = []
                i += 1
                while i < len(lines) and not lines[i].strip().startswith("```"):
                    block.append(lines[i].rstrip())
                    i += 1
                self.code(block)
                i += 1
                continue
            m = re.match(r"^(#{1,4})\s+(.*)$", stripped)
            if m:
                flush()
                self.heading(len(m.group(1)), m.group(2).strip())
                i += 1
                continue
            if stripped.startswith("|"):
                flush()
                rows = []
                while i < len(lines) and lines[i].strip().startswith("|"):
                    cells = [c.strip() for c in re.split(r"(?<!\\)\|", lines[i].strip())[1:-1]]
                    if not all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
                        rows.append(cells)
                    i += 1
                if self.appendix and not self._last_is_caption():
                    self.appendix_tables += 1
                    self.caption(f"Table {self.appendix}.{self.appendix_tables} – "
                                 f"{self._last_heading_text()}")
                self.table(rows)
                continue
            m = re.match(r"^!\[(.*)\]\((.*)\)$", stripped)
            if m:
                flush()
                self.figure(m.group(1), m.group(2))
                i += 1
                continue
            m = re.match(r"^\$\$\s*(.*?)\s*\$\$\s*(\(\S+\))\s*$", stripped)
            if m:
                flush()
                self.formula(m.group(1), m.group(2))
                i += 1
                continue
            if stripped.startswith(">"):
                flush()
                quote = []
                while i < len(lines) and lines[i].strip().startswith(">"):
                    quote.append(lines[i].strip().lstrip(">").strip())
                    i += 1
                self.paragraph(" ".join(quote), italic=True)
                continue
            m = re.match(r"^(\d+\.|[-*])\s+(.*)$", stripped)
            if m:
                flush()
                marker = m.group(1) if m.group(1)[0].isdigit() else "–"
                item = [m.group(2)]
                i += 1
                while i < len(lines) and lines[i].startswith("  ") and lines[i].strip() \
                        and not re.match(r"^(\d+\.|[-*])\s+", lines[i].strip()):
                    item.append(lines[i].strip())
                    i += 1
                self.paragraph(f"{marker} " + " ".join(item))
                continue
            para.append(line)
            i += 1
        flush()

    def _last_is_caption(self) -> bool:
        paragraphs = self.doc.paragraphs
        return bool(paragraphs) and paragraphs[-1].text.startswith("Table ")

    def _last_heading_text(self) -> str:
        for p in reversed(self.doc.paragraphs):
            if p.style.name.startswith("Heading") and not p.text.startswith("APPENDIX"):
                return re.sub(r"^\d+\.\s*", "", p.text)
        return "Table"


def appendix_a_text() -> str:
    text = (ROOT / "annotation" / "guidelines_en.md").read_text(encoding="utf-8")
    text = re.sub(r"^# .*\n", "", text, count=1)
    text = re.sub(r"^## ", "### ", text, flags=re.M)
    intro = (
        "# APPENDIX A\n\n## Annotation guidelines\n\n"
        "This appendix reproduces the annotation guidelines used for the pilot set and the "
        "gold standard (version 0.2-pilot); the Russian version is published in the "
        "repository. The decision tree is given in Table A.1, the borderline cases in "
        "Table A.2.\n\n"
    )
    return intro + text


def title_pages(builder: Builder) -> None:
    doc = builder.doc
    stubs = [
        ("TITLE PAGE", "The title page is generated in ISU (my.itmo) and inserted here."),
        ("ASSIGNMENT",
         "The assignment for the thesis is issued in ISU (my.itmo) and inserted here."),
        ("ABSTRACT", "The abstract is filled in ISU (my.itmo) and inserted here."),
    ]
    for k, (title, note) in enumerate(stubs):
        p = doc.add_paragraph()
        paragraph_format(p, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER)
        if k:
            p.paragraph_format.page_break_before = True
        set_run_font(p.add_run(title), bold=True)
        builder.paragraph(f"[[{note}]]", indent=False, align=WD_ALIGN_PARAGRAPH.CENTER)
    page_numbers(doc.sections[0], show=False)
    section = doc.add_section(WD_SECTION.NEW_PAGE)
    page_numbers(section, show=True)
    p = doc.add_paragraph(style="Heading 1")
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    set_run_font(p.add_run("CONTENTS"), bold=True)
    # CONTENTS is not listed in itself
    p.style = doc.styles["Normal"]
    paragraph_format(p, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, after=12)
    toc = doc.add_paragraph()
    paragraph_format(toc, indent=False, align=WD_ALIGN_PARAGRAPH.LEFT)
    add_field(toc, 'TOC \\o "1-2" \\h \\z \\u', "[the table of contents is updated by Word]")


def references(builder: Builder) -> None:
    builder.heading(1, "REFERENCES")
    for n, key in enumerate(builder.cites.order, 1):
        entry = builder.cites.gost.get(key, f"[[missing reference {key}]]")
        p = builder.doc.add_paragraph()
        paragraph_format(p, indent=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
        set_run_font(p.add_run(f"{n}. {entry}"))


def citation_report(cites: Citations) -> dict:
    import csv

    rows = {r["key"]: r for r in csv.DictReader(
        (ROOT / "references" / "verification.csv").read_text(encoding="utf-8-sig").splitlines())}
    recent = [k for k in cites.order if rows.get(k, {}).get("category") == "recent"]
    return {
        "cited_total": len(cites.order),
        "cited_recent_2022_2027": len(recent),
        "cited_recent_vak": sum(rows[k]["vak"] == "yes" for k in recent),
        "cited_recent_scopus_wos": sum(rows[k]["scopus_wos"] == "yes" for k in recent),
        "cited_legal_and_policy": sum(rows.get(k, {}).get("category") == "legal_or_policy"
                                      for k in cites.order),
        "not_cited": sorted(set(rows) - set(cites.order)),
        "missing_keys": sorted(cites.missing),
        "order": cites.order,
    }


def main() -> int:
    gost = json.loads((ROOT / "references" / "gost.json").read_text(encoding="utf-8"))
    cites = Citations(gost)
    builder = Builder(cites)
    title_pages(builder)
    for name, appendix in PARTS:
        if name == "__references__":
            references(builder)
            continue
        text = appendix_a_text() if name == "__appendix_a__" else (THESIS / name).read_text(
            encoding="utf-8")
        builder.appendix_tables = 0
        builder.markdown(text, appendix)
    BUILD.mkdir(exist_ok=True)
    out = BUILD / "thesis.docx"
    builder.doc.save(out)
    report = citation_report(cites)
    (BUILD / "citations.json").write_text(json.dumps(report, ensure_ascii=False, indent=1),
                                          encoding="utf-8")
    print(f"written: {out.relative_to(ROOT)}; cited {report['cited_total']} sources, "
          f"recent {report['cited_recent_2022_2027']} (VAK {report['cited_recent_vak']}, "
          f"Scopus/WoS {report['cited_recent_scopus_wos']}); "
          f"missing keys: {report['missing_keys']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
