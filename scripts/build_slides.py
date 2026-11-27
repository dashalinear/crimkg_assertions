"""Skeleton of the presentation for pre-defence 1 (15 minutes), built from the results.

The slides use only numbers from results/20261127_thesis_numbers_v1.json and the figures of
build/figures/. Slides that depend on the gold standard carry a PENDING marker. Speaker
notes give the timing. Output: build/slides_predefence1.pptx (local).

Usage:
    python scripts/build_slides.py
"""

from __future__ import annotations

import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Cm, Pt

ROOT = Path(__file__).resolve().parents[1]
NUMBERS = ROOT / "results" / "20261127_thesis_numbers_v1.json"
FIG = ROOT / "build" / "figures"
OUT = ROOT / "build" / "slides_predefence1.pptx"
INK = RGBColor(0x1F, 0x1F, 0x1E)
PENDING = RGBColor(0xC0, 0x30, 0x20)


def n(key: str) -> str:
    value = json.loads(NUMBERS.read_text(encoding="utf-8"))[key]["value"]
    return f"{value:,}" if isinstance(value, int) else str(value)


def slide(prs, title: str, bullets: list[str], notes: str, image: str | None = None):
    s = prs.slides.add_slide(prs.slide_layouts[5])
    s.shapes.title.text = title
    s.shapes.title.text_frame.paragraphs[0].font.size = Pt(30)
    width = Cm(15.5) if image else Cm(30)
    box = s.shapes.add_textbox(Cm(1.5), Cm(4.2), width, Cm(13))
    tf = box.text_frame
    tf.word_wrap = True
    for i, text in enumerate(bullets):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = text
        p.font.size = Pt(19)
        p.font.color.rgb = PENDING if "PENDING" in text else INK
        p.space_after = Pt(8)
    if image and (FIG / image).exists():
        s.shapes.add_picture(str(FIG / image), Cm(17.5), Cm(4.5), width=Cm(15.5))
    s.notes_slide.notes_text_frame.text = notes
    return s


def main() -> int:
    prs = Presentation()
    prs.slide_width, prs.slide_height = Cm(33.867), Cm(19.05)
    title = prs.slides.add_slide(prs.slide_layouts[0])
    title.shapes.title.text = ("Contextual Resolution of Extracted Assertions in a Knowledge "
                               "Graph of Court Decisions")
    title.placeholders[1].text = ("Daria Ryzhikova, J4133 — Supervisor: S. V. Kovalchuk\n"
                                  "ITMO University, Big Data and Machine Learning, 2027")
    title.notes_slide.notes_text_frame.text = "0:00–0:30. Topic and the working scenario."
    slide(prs, "Problem: mentions are stored as decisions", [
        "The extraction pipeline stores every mention of an outcome or a penalty "
        "as a fact of the decision",
        f"Appellate decisions: only {n('penalties_appellate_operative_pct')}% of penalty "
        "assertions lie in the operative part",
        f"{n('negation_cue_pct_of_penalties')}% of all penalty assertions are negated "
        "(«без ограничения свободы»)",
        f"Share of acquittals over the graph: {n('s3_before_all_documents_pct')}% vs "
        f"{n('s3_official_2025_pct')}% in official statistics (2025)",
    ], "0:30–2:00. Why the graph gives wrong answers; artificial example.")
    slide(prs, "Objective, tasks and hypotheses", [
        "Objective: increase the reliability of outcome and penalty assertions by "
        "determining their contextual status",
        "Tasks: typology → gold standard → 4 methods → comparison → application to the graph",
        "H1 precision gain; H2 trainable > structural on appeals; H3 small drop on new "
        "regions; H4 laptop scalability; H5 scenarios closer to the gold standard",
    ], "2:00–3:00.")
    slide(prs, "Corpus and knowledge graph", [
        f"{n('documents')} court decisions, {n('regions')} regions",
        f"{n('penalty_assertions')} penalty and {n('outcome_assertions')} outcome assertions; "
        "the baseline reproduces the graph exactly",
        f"{n('docs_instance_appellate')} appellate and {n('docs_instance_cassation')} "
        "cassation decisions dominate the corpus",
    ], "3:00–4:00. Figure: position of penalty assertions by part.", "figure_2_1_parts.png")
    slide(prs, "Typology of ten assertion statuses", [
        "IMPOSED — decided by this court",
        "UPHELD / MODIFIED_OR_REVERSED — the reviewed decision (Art. 389.20 CPC RF)",
        "EXECUTED_SENTENCE / PRIOR_CONVICTION — earlier verdicts",
        "PARTY_POSITION, STATUTORY_NORM, OTHER_PERSON, NEGATED, EXTRACTION_ERROR",
        "Inherits ConText, FactBank, PARC; adds review and execution from criminal procedure",
    ], "4:00–5:30. Decision tree order.")
    slide(prs, "Gold standard", [
        f"{n('gold_selected')} assertions from {n('gold_documents')} decisions, "
        f"{n('gold_strata')} strata",
        f"Development {n('gold_dev_selected')} / test {n('gold_test_selected')} / "
        f"held-out regions {n('gold_heldout_selected')}; split by case group",
        f"Second annotator: {n('second_selected')} assertions; Cohen's kappa — PENDING",
        f"Pilot: {n('pilot_selected')} assertions",
    ], "5:30–6:30.")
    slide(prs, "Methods", [
        "Baseline pipeline (all mentions are main)",
        "Operative-part rule (structure only)",
        f"Contextual rules: {n('lexicon_triggers')} triggers + structural defaults",
        f"rubert-tiny2 ({n('encoder_params_m')} M parameters) with span markers and a "
        "structural prefix",
        "Local LLM: Qwen2.5-7B-Instruct, zero-shot, CPU only",
    ], "6:30–8:00. Gradient of reliance on data.")
    slide(prs, "Results on the test pool", [
        "PENDING: precision and recall of IMPOSED with 95% CI (paired cluster bootstrap)",
        "PENDING: macro-F1 of the multi-class methods",
        "PENDING: verdicts on H1 and H2",
    ], "8:00–9:30.")
    slide(prs, "Ablation and transfer", [
        "PENDING: contribution of triggers, structure, termination, review outcome",
        "PENDING: drop on held-out regions (H3); first instance vs review",
    ], "9:30–10:30.")
    slide(prs, "Scalability on a laptop", [
        f"Baseline on the full corpus: {n('scal_baseline_100_proc_s')} s",
        f"Contextual rules: {n('scal_context_rules_100_proc_s')} s",
        f"rubert-tiny2 inference: {n('scal_encoder_100_proc_s')} s",
        "Local LLM: PENDING (model not yet installed), extrapolated from a sample",
    ], "10:30–11:30.", "figure_4_1_scalability.png")
    slide(prs, "Effect on the graph and scenarios", [
        f"Penalties per decision: {n('ppd_baseline_mean')} → "
        f"{n('ppd_context_rules_final_mean')} (final)",
        f"Art. 158(2): distance to official distribution {n('s1_before_all_assertions_tv')} → "
        f"{n('s1_after_imposed_final_or_upheld_tv')}",
        f"Acquittals: {n('s3_before_all_documents_pct')}% → "
        f"{n('s3_after_first_instance_imposed_pct')}% (official {n('s3_official_2025_pct')}%)",
        "PENDING: comparison with the gold standard (H5)",
    ], "11:30–13:00.", "figure_5_1_scenario1.png")
    slide(prs, "Statements for defence", [
        "1. A typology of ten statuses grounded in criminal procedure (kappa PENDING)",
        "2. Most assertions of the graph do not express the decision of the issuing court",
        "3. Contextual resolution increases precision of main assertions (PENDING)",
        "4. Rules and a compact encoder scale to the corpus on a laptop",
        "5. Scenario answers move towards official statistics (gold comparison PENDING)",
    ], "13:00–14:15.")
    slide(prs, "Novelty, significance, materials", [
        "Review dimension and execution stage in an assertion-status typology",
        "Rules with structural defaults; common protocol for five methods",
        "Scenario-based evaluation of a legal knowledge graph",
        "Code and results: github.com/dashalinear/crimkg_assertions (MIT)",
    ], "14:15–15:00. Thank the audience.")
    prs.core_properties.author = "Daria Ryzhikova"
    prs.core_properties.last_modified_by = "Daria Ryzhikova"
    prs.core_properties.title = "Pre-defence 1"
    OUT.parent.mkdir(exist_ok=True)
    prs.save(OUT)
    print(f"written: {OUT.relative_to(ROOT)} ({len(prs.slides)} slides)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
