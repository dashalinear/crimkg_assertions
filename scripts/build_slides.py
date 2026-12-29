"""Slide decks built from the results: pre-defence 1 (15 minutes) and the defence of the
research work of semester 3 (problem, typology, preliminary results).

The slides use only numbers from results/20261127_thesis_numbers_v1.json and the figures of
build/figures/. Slides that depend on the annotation carry a PENDING marker. Speaker notes
give the timing. Output: build/slides_predefence1.pptx or build/slides_nir.pptx (local).

Usage:
    python scripts/build_slides.py                 # pre-defence 1
    python scripts/build_slides.py --deck nir      # defence of the research work
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Cm, Pt

ROOT = Path(__file__).resolve().parents[1]
NUMBERS = ROOT / "results" / "20261127_thesis_numbers_v1.json"
FIG = ROOT / "build" / "figures"
OUT = ROOT / "build" / "slides_predefence1.pptx"
OUT_NIR = ROOT / "build" / "slides_nir.pptx"
INK = RGBColor(0x1F, 0x1F, 0x1E)
PENDING = RGBColor(0xC0, 0x30, 0x20)


def n(key: str) -> str:
    value = json.loads(NUMBERS.read_text(encoding="utf-8"))[key]["value"]
    return f"{value:,}" if isinstance(value, int) else str(value)


def v(key: str, digits: int = 3) -> str:
    """A decimal from the registry with a fixed number of digits and a typographic minus."""
    value = json.loads(NUMBERS.read_text(encoding="utf-8"))[key]["value"]
    return f"{value:.{digits}f}".replace("-", "\u2212")


def ci(key: str) -> str:
    """Estimate with its 95% interval: keys `key`, `key_lo`, `key_hi`."""
    return f"{v(key)} [{v(key + '_lo')}, {v(key + '_hi')}]"


def table_slide(prs, title: str, header: list[str], rows: list[list[str]], notes: str,
                footer: list[str] | None = None, widths: list[float] | None = None):
    s = prs.slides.add_slide(prs.slide_layouts[5])
    s.shapes.title.text = title
    s.shapes.title.text_frame.paragraphs[0].font.size = Pt(30)
    height = Cm(1.1) * (len(rows) + 1)
    shape = s.shapes.add_table(len(rows) + 1, len(header), Cm(1.5), Cm(4.2), Cm(30.8), height)
    for j, w in enumerate(widths or []):
        shape.table.columns[j].width = Cm(w)
    for j, text in enumerate(header):
        cell = shape.table.cell(0, j)
        cell.text = text
        cell.text_frame.paragraphs[0].font.size = Pt(15)
        cell.text_frame.paragraphs[0].font.bold = True
    for i, row in enumerate(rows, start=1):
        for j, text in enumerate(row):
            cell = shape.table.cell(i, j)
            cell.text = text
            cell.text_frame.paragraphs[0].font.size = Pt(15)
    if footer:
        box = s.shapes.add_textbox(Cm(1.5), Cm(4.6) + height, Cm(30.8), Cm(4))
        tf = box.text_frame
        tf.word_wrap = True
        for i, text in enumerate(footer):
            par = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            par.text = text
            par.font.size = Pt(17)
            par.font.color.rgb = PENDING if "PENDING" in text else INK
    s.notes_slide.notes_text_frame.text = notes
    return s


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


def new_presentation():
    prs = Presentation()
    prs.slide_width, prs.slide_height = Cm(33.867), Cm(19.05)
    return prs


def fit_titles(prs) -> None:
    """Place titles across the wide slide; the default layouts are made for 4:3."""
    for i, s in enumerate(prs.slides):
        shape = s.shapes.title
        shape.left, shape.width = Cm(1.5), Cm(30.8)
        shape.top, shape.height = (Cm(4.5), Cm(4.5)) if i == 0 else (Cm(0.8), Cm(2.6))
        if i == 0:
            sub = s.placeholders[1]
            sub.left, sub.width, sub.top, sub.height = Cm(1.5), Cm(30.8), Cm(10.0), Cm(4.0)


def save(prs, out: Path, title: str) -> None:
    fit_titles(prs)
    prs.core_properties.author = "Daria Ryzhikova"
    prs.core_properties.last_modified_by = "Daria Ryzhikova"
    prs.core_properties.title = title
    out.parent.mkdir(exist_ok=True)
    prs.save(out)
    print(f"written: {out.relative_to(ROOT)} ({len(prs.slides)} slides)")


def nir_deck() -> None:
    """Defence of the research work (semester 3): problem, typology, preliminary results."""
    prs = new_presentation()
    title = prs.slides.add_slide(prs.slide_layouts[0])
    title.shapes.title.text = ("Assertion Statuses of Case Outcomes and Penalties in a "
                               "Knowledge Graph of Court Decisions")
    title.placeholders[1].text = ("Daria Ryzhikova, J4133 — Supervisor: S. V. Kovalchuk\n"
                                  "Research work, semester 3 — ITMO University, 2027")
    title.notes_slide.notes_text_frame.text = (
        "0:00–0:30. Topic of the thesis and of this semester: the typology and the first "
        "experiment. Check the time limit of the defence with the curator.")
    slide(prs, "From the semester 2 study to the thesis", [
        "Semester 2: semantic validity of the CrimKG-RU graph (SIBIRCON 2026, accepted "
        "for publication)",
        "Finding: the pipeline stores every mention of an outcome or a penalty as a fact "
        "of the decision",
        "Thesis: determine the contextual status of each extracted assertion and measure "
        "the effect on the graph",
        "Working scenario: case outcomes and penalties",
    ], "0:30–1:30. Conference slides can be reused here.")
    slide(prs, "Problem in numbers", [
        f"{n('documents')} decisions; {n('penalty_assertions')} penalty and "
        f"{n('outcome_assertions')} outcome assertions",
        f"Appellate decisions: only {n('penalties_appellate_operative_pct')}% of penalty "
        "assertions lie in the operative part",
        f"{n('negation_cue_pct_of_penalties')}% of penalty assertions are negated "
        "(«без ограничения свободы»)",
        f"Penalties per decision with a penalty: {n('ppd_baseline_mean')}",
        f"Acquittals: {n('s3_before_all_documents_pct')}% over the graph vs "
        f"{n('s3_official_public_pct')}% in official statistics (2010–2016)",
    ], "1:30–3:00. Figure: part of the decision that contains the assertion.",
        "figure_2_1_parts.png")
    slide(prs, "Typology of assertion statuses", [
        "IMPOSED — decided by the issuing court",
        "UPHELD, MODIFIED_OR_REVERSED — the reviewed decision (Art. 389.20 CPC RF)",
        "EXECUTED_SENTENCE — the verdict under execution; PRIOR_CONVICTION — Art. 86 CC RF",
        "PARTY_POSITION, STATUTORY_NORM, OTHER_PERSON",
        "NEGATED; EXTRACTION_ERROR (not a criminal penalty or outcome)",
        "Grounded in CPC RF; inherits ConText (negation, experiencer, time), FactBank, PARC",
    ], "3:00–5:00. Explain the difference from clinical typologies: the review dimension "
        "and the execution stage.")
    slide(prs, "Gold standard and annotation", [
        "Decision order: extraction error → negation → norm → other person → party → "
        "prior conviction → executed sentence → modified or reversed → upheld → imposed",
        "Guidelines in English and Russian with artificial examples (revision 5)",
        f"Gold standard: {n('gold_selected')} assertions annotated by the author "
        f"(development {n('gold_dev_selected')} / test {n('gold_test_selected')} / "
        f"held-out regions {n('gold_heldout_selected')}), split by case group",
        "Stratified sample with design weights: review decisions and scenario cells "
        "oversampled",
        f"Repeated annotation of {n('agree_n')} assertions by the same annotator without access "
        f"to the first labels: Cohen's kappa {v('agree_status_kappa')} (statuses), "
        f"{v('agree_binary_kappa')} (imposed vs other)",
    ], "5:00–6:00. Why the order: first what is not a fact about a person, then another "
        "voice, then an earlier decision. Say that this is intra-annotator agreement.")
    slide(prs, "Five methods on a common interface", [
        "Baseline pipeline: every mention is a decision",
        "Operative-part rule: structure of the decision only",
        f"Contextual rules: {n('lexicon_triggers')} triggers with scope + structural defaults",
        f"rubert-tiny2 ({n('encoder_params_m')} M parameters): span markers, structural prefix, "
        f"{n('train_v2_epochs')} epochs chosen by cross-validation",
        "Local LLM: Qwen2.5-7B-Instruct, 4-bit, llama.cpp, zero-shot, CPU only",
    ], "6:00–7:00. Gradient of reliance on data: no data, rules, 400 training examples, "
        "no training at all.")
    table_slide(prs, "Results on the test pool (200 assertions)", [
        "Method", "Precision of IMPOSED [95% CI]", "Recall", "F1", "Macro-F1"], [
        ["Baseline pipeline", ci("ev_test_baseline_p"), v("ev_test_baseline_r"),
         v("ev_test_baseline_f1"), "—"],
        ["Operative-part rule", ci("ev_test_operative_p"), v("ev_test_operative_r"),
         v("ev_test_operative_f1"), "—"],
        ["Contextual rules", ci("ev_test_rules_p"), v("ev_test_rules_r"),
         v("ev_test_rules_f1"), v("ev_test_rules_macro")],
        ["rubert-tiny2", ci("ev_test_encoder_p"), v("ev_test_encoder_r"),
         v("ev_test_encoder_f1"), v("ev_test_encoder_macro")],
        ["Local LLM", ci("ev_test_llm_p"), v("ev_test_llm_r"), v("ev_test_llm_f1"),
         v("ev_test_llm_macro")],
    ], "7:00–8:30. Rules: precision 0.97. rubert: best F1 through recall; the difference "
        "to the rules in F1 is not significant, the rules are significantly more precise. "
        "LLM: marks almost every penalty as imposed.", [
        f"Rules − baseline, precision: {ci('diff_test_rules_vs_baseline_p')} (H1)",
        f"rubert − rules: F1 {ci('sel_test_encoder_vs_rules_f1')}, precision "
        f"{ci('sel_test_encoder_vs_rules_precision')}",
        f"rubert: epoch grid extended after the first test evaluation "
        f"(F1 {v('v1_test_encoder_f1')} → {v('ev_test_encoder_f1')}), less independent estimate",
    ])
    slide(prs, "What makes the difference", [
        f"Without structure of the decision, F1 of IMPOSED changes by "
        f"{v('abl_rules_structure_f1')}",
        f"Without termination of trigger scope: {v('abl_rules_termination_f1')}; "
        f"without negation triggers: {v('abl_rules_negated_triggers_f1')}",
        f"Review decisions: rules {v('ev_review_rules_f1')}, operative rule "
        f"{v('ev_review_operative_f1')}, rubert {v('ev_review_encoder_f1')}, LLM "
        f"{v('ev_review_llm_f1')}",
        f"Held-out regions: macro-F1 of the rules {v('ev_test_rules_macro')} → "
        f"{v('ev_heldout_rules_macro')}, no drop (H3)",
        f"Main error of the rules: imposed penalty read as a quotation of the law "
        f"({n('conf_rules_imposed_statutory_norm')} of {n('errors_rules')} errors)",
    ], "8:30–9:30. Structure is the key component; on appeals no learned method beats it.")
    slide(prs, "Effect on the graph and scenarios", [
        f"Share of correct main penalties in the graph (design-weighted): "
        f"{v('ev_test_baseline_wp')} → {v('ev_test_rules_wp')}",
        f"Penalties per decision: {n('ppd_baseline_mean')} → "
        f"{n('ppd_context_rules_final_mean')} (final)",
        f"Art. 158(2), distance to official distribution: {n('s1_before_all_assertions_tv')} → "
        f"{n('s1_after_imposed_final_or_upheld_tv')}; to the gold answer: "
        f"{v('h5_s1_rules_err_before')} → {v('h5_s1_rules_err_after')}",
        f"Acquittals: {n('s3_before_all_documents_pct')}% → "
        f"{n('s3_after_first_instance_imposed_pct')}% (official {n('s3_official_public_pct')}%)",
        f"rubert instead of rules: distance {n('s1_encoder_after_imposed_final_or_upheld_tv')}, "
        f"acquittals {n('s3_encoder_after_pct')}% — the answers are nearly the same",
    ], "9:30–10:30. Official statistics: 2010–2016, the years of the corpus.",
        "figure_5_1_scenario1.png")
    table_slide(prs, "Hypotheses", ["", "Test", "Result", "Verdict"], [
        ["H1", "precision of IMPOSED, rules − baseline", ci("diff_test_rules_vs_baseline_p"),
         "confirmed"],
        ["H2", "F1 on review decisions, rubert − operative rule",
         ci("diff_review_encoder_vs_operative_f1"), "not confirmed"],
        ["H3", "drop of macro-F1 on held-out regions ≤ 0.05", v("drop_rules"), "confirmed"],
        ["H4", "corpus on a laptop: rules, rubert < 1 h; LLM > 24 h",
         f"{n('scal_context_rules_100_proc_min')} min, {n('scal_encoder_100_proc_min')} min; "
         f"{n('llm_corpus_hours')} h", "confirmed"],
        ["H5", "error of scenario answers vs gold, 3 of 4 scenarios",
         "decrease in 3 of 3 testable", "confirmed"],
    ], "10:30–11:30. H2: the encoder was first undertrained; after retraining it is equal "
        "to the operative rule on appeals, not better. Scenario 2 is not testable without "
        "annotated review outcomes.", widths=[2.0, 13.0, 10.3, 5.5])
    slide(prs, "Plan for semester 4", [
        "February: second annotator if available; review outcome and final penalty "
        "in the gold standard (scenario 2)",
        "March–April: revision of chapters 2–5, pre-defence 1",
        "May: preprint, full text, pre-defence 2",
    ], "11:30–12:00. Thank the audience.")
    save(prs, OUT_NIR, "Research work, semester 3")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--deck", choices=("predefence1", "nir"), default="predefence1")
    if parser.parse_args().deck == "nir":
        nir_deck()
        return 0
    prs = new_presentation()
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
        f"{n('s3_official_public_pct')}% in official statistics (2010–2016)",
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
        f"Repeated annotation of {n('agree_n')} assertions by the same annotator: "
        f"Cohen's kappa {v('agree_status_kappa')}",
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
        f"{n('s3_after_first_instance_imposed_pct')}% (official {n('s3_official_public_pct')}%)",
        "PENDING: comparison with the gold standard (H5)",
    ], "11:30–13:00.", "figure_5_1_scenario1.png")
    slide(prs, "Statements for defence", [
        "1. A typology of ten statuses grounded in criminal procedure (intra-annotator "
        f"kappa {v('agree_status_kappa')})",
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
    save(prs, OUT, "Pre-defence 1")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
