"""Build the five-minute defence deck of the research work in the ITMO template.

The template for scientific projects is not part of the repository; its path is an argument.
The six compulsory slides keep the order of the template, with their names translated into
English; the details follow the closing slide as backup slides. All numbers are read from
the registry in results/, and the speaker notes contain the text of the talk.

Usage:
    python scripts/build_slides_itmo.py --template <template.pptx>
"""

from __future__ import annotations

import argparse
from copy import deepcopy
from pathlib import Path

from build_slides import FIG, ROOT, ci, n, v
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Cm, Pt

OUT = ROOT / "build" / "slides_nir_itmo.pptx"
REPO = "https://github.com/dashalinear/crimkg_assertions"
INK = RGBColor(0x1A, 0x1A, 0x1A)
ACCENT = RGBColor(0x6A, 0x1B, 0xD1)
LIGHT = RGBColor(0xF0, 0xE8, 0xFB)
GREY = RGBColor(0xF3, 0xF3, 0xF5)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
TODO = RGBColor(0xC0, 0x30, 0x20)


def write(frame, lines, size: float, gap: float = 6, color=INK, align=None) -> None:
    """Lines of text; a (head, tail) pair is written with a bold head."""
    frame.word_wrap = True
    for i, line in enumerate(lines):
        par = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        head, tail = line if isinstance(line, tuple) else ("", line)
        for text, bold in ((head, True), (tail, False)):
            if text:
                run = par.add_run()
                run.text, run.font.bold = text, bold
                run.font.size = Pt(size)
                run.font.color.rgb = TODO if "[to be" in text else color
        par.space_after = Pt(gap)
        if align is not None:
            par.alignment = align


def text(s, lines, left, top, width, height, size=18, **kw):
    box = s.shapes.add_textbox(Cm(left), Cm(top), Cm(width), Cm(height))
    write(box.text_frame, lines, size, **kw)
    return box


def panel(s, lines, left, top, width, height, size=16, fill=LIGHT, color=INK):
    shape = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Cm(left), Cm(top), Cm(width),
                               Cm(height))
    shape.adjustments[0] = 0.08
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.fill.background()
    shape.shadow.inherit = False
    shape.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    write(shape.text_frame, lines, size, gap=2, color=color, align=PP_ALIGN.CENTER)
    return shape


def arrow(s, left, top, width=0.9, height=0.8):
    shape = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Cm(left), Cm(top), Cm(width), Cm(height))
    shape.fill.solid()
    shape.fill.fore_color.rgb = ACCENT
    shape.line.fill.background()


def table(s, rows, widths, left, top, row_height=1.1, size=15, highlight=None):
    shape = s.shapes.add_table(len(rows), len(rows[0]), Cm(left), Cm(top), Cm(sum(widths)),
                               Cm(row_height * len(rows)))
    for j, w in enumerate(widths):
        shape.table.columns[j].width = Cm(w)
    for i, row in enumerate(rows):
        shape.table.rows[i].height = Cm(row_height)
        for j, value in enumerate(row):
            cell = shape.table.cell(i, j)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = (ACCENT if i == 0 else LIGHT if i == highlight
                                        else WHITE if i % 2 else GREY)
            write(cell.text_frame, [(value, "") if i in (0, highlight) else value], size, gap=0,
                  color=WHITE if i == 0 else INK)


def clear(s, title: str) -> None:
    """Set the title and remove the hints of the template from a content slide."""
    s.shapes.title.text_frame.text = title
    for shape in list(s.shapes):
        keep = shape.is_placeholder and shape.placeholder_format.idx in (0, 12)
        if not keep:
            shape._element.getparent().remove(shape._element)


def notes(s, words: str) -> None:
    s.notes_slide.notes_text_frame.text = words


def backup(prs, model, title: str):
    s = prs.slides.add_slide(model.slide_layout)
    for shape in list(s.shapes):
        shape._element.getparent().remove(shape._element)
    for shape in model.shapes:
        if shape.is_placeholder and shape.placeholder_format.idx in (0, 12):
            s.shapes._spTree.append(deepcopy(shape._element))
    s.shapes.title.text_frame.text = title
    return s


def main_part(slides) -> None:
    s = slides[1]
    frames = [x.text_frame for x in s.shapes if x.has_text_frame]
    frames[0].paragraphs[0].runs[0].text = "Big Data and Machine Learning"
    for shape in s.placeholders:
        idx = shape.placeholder_format.idx
        frame = shape.text_frame
        frame.clear()
        if idx == 0:
            write(frame, [("Contextual Resolution of Outcome and Penalty Assertions in a "
                           "Knowledge Graph of Russian Court Decisions", "")], 30, color=WHITE,
                  align=PP_ALIGN.CENTER)
        else:
            write(frame, ["Student: Daria Ryzhikova, gr. J4133",
                          "Supervisor: Sergey V. Kovalchuk",
                          "Research work, semester 3, 2027"], 18, color=WHITE,
                  align=PP_ALIGN.LEFT)
            for par in frame.paragraphs:  # the first paragraph keeps the indent of the template
                par._p.get_or_add_pPr().set("marL", "0")
                par._p.get_or_add_pPr().set("indent", "0")
    notes(s, "0:00-0:15. Good afternoon. My name is Daria Ryzhikova. My project is about "
             "statements on outcomes and penalties in a knowledge graph of court decisions.")

    s = slides[2]
    clear(s, "Scientific problem, hypothesis and objective")
    text(s, [
        ("Problem. ", "The extraction pipeline stores every mention of a penalty or an outcome "
         "as a decision of the court. On the test pool only "
         f"{v('ev_test_baseline_p')} of such assertions were imposed by the issuing court."),
        ("Hypothesis. ", "Context triggers combined with the structure of the decision raise the "
         "precision of the status “imposed by this court” without a substantial loss of recall "
         "against the operative-part rule."),
        ("Objective and novelty. ", "A method of contextual rules that differs from existing "
         "assertion-status methods by structural defaults (instance level, part of the "
         "decision, review outcome), which makes it possible to separate the decision of this "
         "court from the decision under review."),
    ], 1.2, 3.4, 31.2, 9, size=20, gap=12)
    panel(s, [("Appellate decision: ", "«приговор, которым назначено 2 года лишения свободы, "
               "оставить без изменения»"),
              "The penalty is true for the case, but this court did not impose it: UPHELD, not "
              "IMPOSED (artificial example)"], 1.4, 14.0, 30.6, 3.0, size=17)
    notes(s, "0:15-1:05. The graph contains more than fifty thousand Russian criminal decisions. "
             "The pipeline takes every penalty in the text as a decision of this court. But an "
             "appellate court retells the verdict, a prosecutor asks for a penalty, and a law "
             "contains a sanction. On the test pool only one assertion in four was really "
             "imposed by the issuing court. My hypothesis is that context triggers together "
             "with the structure of the decision can solve this problem.")

    s = slides[3]
    clear(s, "Existing approaches and proposed contribution")
    table(s, [
        ["Approach", "What it does", "Limitation for this task"],
        ["NegEx, ConText (2001, 2009)", "Triggers with scope for negation, experiencer, time",
         "Clinical texts; no category for the review of a decision by a higher court"],
        ["FactBank, PARC (2009, 2016)", "Factuality and attribution to a source",
         "No instance level and no procedural status"],
        ["Legal knowledge graphs (2025, 2026)", "Extract what a court decision says",
         "Do not separate the decision of the issuing court from decisions it mentions"],
        ["This work", "Ten statuses; triggers and structural defaults",
         "One annotator; Russian criminal decisions only"],
    ], [8.2, 10.6, 12.4], 1.3, 3.5, row_height=1.75, size=16, highlight=4)
    text(s, [("Contribution: ", "a typology of ten statuses, a gold standard of "
              f"{n('gold_selected')} assertions, a rule method, and a comparison of five methods "
              "under one protocol.")], 1.2, 13.4, 31, 3, size=20)
    notes(s, "1:05-1:45. The closest methods come from medicine. ConText finds negation and "
             "the person a statement refers to. FactBank and PARC describe facts and sources. "
             "None of them has a status for a decision that a higher court reviews. Legal "
             "knowledge graphs extract facts but do not separate this court from another one. "
             "I add ten statuses, a gold standard, and rules that use the structure of the "
             "decision.")

    s = slides[4]
    clear(s, "Method and experimental design")
    steps = [("Assertion", "penalty or outcome found by the pipeline"),
             ("Structure", "instance level, part, review outcome"),
             ("Triggers", f"{n('lexicon_triggers')} triggers with scope and termination"),
             ("Default", "if no trigger fires: status by structure"),
             ("Status", "one of ten; IMPOSED counts as main")]
    for i, (head, tail) in enumerate(steps):
        left = 1.3 + i * 6.35
        own = i in (1, 2, 3)
        panel(s, [(head, ""), tail], left, 3.7, 5.3, 3.8, size=15, fill=LIGHT if own else GREY)
        if i < 4:
            arrow(s, left + 5.38, 5.2)
    text(s, [
        ("Data. ", f"{n('gold_selected')} assertions annotated by the author: "
         f"{n('gold_dev_selected')} development, {n('gold_test_selected')} test, "
         f"{n('gold_heldout_selected')} held-out regions; split by case."),
        ("Compared methods. ", "Baseline pipeline, operative-part rule, contextual rules, "
         "fine-tuned rubert-tiny2, local LLM without fine-tuning."),
        ("Metrics. ", "Precision, recall and F1 of IMPOSED, macro-F1; 95% CI from a paired "
         "cluster bootstrap over documents."),
        ("Agreement. ", f"{n('agree_n')} assertions annotated twice by the same annotator: "
         f"Cohen's kappa {v('agree_status_kappa')}."),
    ], 1.2, 8.6, 31.2, 8, size=19, gap=9)
    notes(s, "1:45-2:40. The method works in steps. First, it finds the instance level, the part "
             "of the decision and the result of the review. Then it looks for trigger words "
             "near the assertion. If there is no trigger, the structure gives the status. I "
             "annotated eight hundred assertions and split them by case. Two hundred come from "
             "regions that were not used in development. I also annotated one hundred and fifty "
             "assertions a second time. Kappa is zero point seven one. This shows my own "
             "consistency, not agreement with another person. I compare five methods on the "
             "same data.")

    s = slides[5]
    clear(s, "Experimental results and comparison")
    names = [("Baseline pipeline", "baseline"), ("Operative-part rule", "operative"),
             ("Contextual rules (proposed)", "rules"), ("rubert-tiny2, fine-tuned", "encoder"),
             ("Local LLM, zero-shot", "llm")]
    table(s, [["Method", "Precision", "Recall", "F1, test", "F1, new regions"]] + [
        [label, v(f"ev_test_{k}_p"), v(f"ev_test_{k}_r"), v(f"ev_test_{k}_f1"),
         v(f"ev_heldout_{k}_f1")] for label, k in names],
        [7.6, 3.1, 2.8, 3.0, 4.0], 1.3, 3.6, row_height=1.25, size=16, highlight=3)
    panel(s, [("Precision of IMPOSED", ""),
              (f"{v('ev_test_baseline_p')} → {v('ev_test_rules_p')}", ""),
              f"gain {ci('diff_test_rules_vs_baseline_p')}"], 22.6, 3.6, 10.0, 4.4, size=20,
          fill=ACCENT, color=WHITE)
    text(s, [("Ablation: ", "without structure F1 changes by "
              f"{v('abl_rules_structure_f1')}")], 22.6, 8.4, 10, 2.6, size=17)
    text(s, [
        ("Rules or classifier: ", f"F1 difference {ci('sel_test_encoder_vs_rules_f1')}, not "
         "significant. The rules are more precise, the classifier finds more."),
        ("Note: ", "the epoch grid of the classifier was extended after the first test "
         f"evaluation (F1 {v('v1_test_encoder_f1')} → {v('ev_test_encoder_f1')}), so its "
         "estimate is less independent."),
        ("Local LLM: ", "marks almost every mentioned penalty as imposed."),
    ], 1.2, 11.9, 31.2, 5.5, size=18, gap=7)
    notes(s, "2:40-3:40. The main result: the precision of assertions counted as imposed grows "
             "from zero point two six to zero point nine seven. Recall is zero point seven one, "
             "close to the operative-part rule. The classifier has a higher F1, but the "
             "difference from the rules is not proven: the interval contains zero. The rules "
             "are more precise, and the classifier finds more. I must add that I extended the "
             "training grid of the classifier after the first test result, so this estimate is "
             "less independent. On new regions the results do not fall. If I remove the "
             "structure, the quality drops most.")

    s = slides[6]
    clear(s, "Conclusions of the study")
    text(s, [
        ("Result. ", "The structure of a decision together with context triggers separates "
         "the decision of this court from retold ones."),
        ("Main hypothesis: confirmed. ", "Precision grows by "
         f"{ci('diff_test_rules_vs_baseline_p')}; recall differs from the operative-part rule by "
         f"{v('diff_test_rules_vs_operative_r')}."),
        ("Not confirmed: ", "on appeals and cassation the classifier is not better than the "
         f"operative-part rule ({ci('diff_review_encoder_vs_operative_f1')})."),
        ("Effect on the graph. ", "Weighted share of correct main assertions "
         f"{v('ev_test_baseline_wp')} → {v('ev_test_rules_wp')}; share of acquittals "
         f"{n('s3_before_all_documents_pct')}% → {n('s3_after_first_instance_imposed_pct')}% "
         f"(official {n('s3_official_public_pct')}%)."),
        ("Limitations. ", "One annotator; few examples of rare statuses; mentions missed by the "
         "extractor are not measured."),
        ("Next. ", "Independent second annotator; annotation of review outcomes."),
    ], 1.2, 3.5, 31.2, 13.5, size=20, gap=11)
    notes(s, "3:40-4:35. The main hypothesis is confirmed: precision grows and recall stays "
             "close to the simple rule. The second hypothesis is not confirmed: on appeals the "
             "classifier is not better than the simple rule. In the graph, the share of correct "
             "main assertions grows from about twenty to ninety-five percent. The share of "
             "acquittals becomes much closer to official statistics, but it is still higher. "
             "The main limitation is one annotator. The next step is an independent second "
             "annotator.")

    s = slides[7]
    clear(s, "Results of the research work and artifacts")
    text(s, [
        ("Repository: ", REPO.removeprefix("https://")),
        "Code of all methods, tests, annotation guidelines, results; README with the commands "
        "for reproduction. Court texts are not published because they contain personal data.",
        ("Preprint: ", "draft in the IEEE conference format; link [to be added]"),
        ("Venue: ", "[to be agreed with the supervisor]"),
        ("Earlier paper: ", "semantic validity of CrimKG-RU, accepted at IEEE SIBIRCON 2026"),
    ], 1.2, 3.8, 31.2, 12, size=21, gap=14)
    notes(s, "4:35-5:00. The code, the guidelines and the results are in an open repository. The "
             "court texts are not published because they contain personal data. The preprint is "
             "prepared. Thank you for your attention.")


def backup_part(prs, model) -> None:
    s = backup(prs, model, "Backup: typology of statuses")
    table(s, [["Status", "Meaning"],
              ["IMPOSED", "Decided by the issuing court"],
              ["UPHELD", "Decision under review, left unchanged"],
              ["MODIFIED_OR_REVERSED", "Decision under review, changed or set aside"],
              ["EXECUTED_SENTENCE", "Verdict that is being executed or replaced"],
              ["PRIOR_CONVICTION", "Penalty of an earlier case"],
              ["PARTY_POSITION", "Request or argument of a party"],
              ["STATUTORY_NORM", "Sanction of an article"],
              ["OTHER_PERSON", "Statement about another person"],
              ["NEGATED", "Penalty or outcome stated as not imposed"],
              ["EXTRACTION_ERROR", "Not a criminal penalty or outcome"]],
          [10, 21], 1.3, 3.4, row_height=1.2, size=16)

    s = backup(prs, model, "Backup: results with 95% intervals")
    names = [("Baseline", "baseline", 0), ("Operative-part rule", "operative", 0),
             ("Contextual rules", "rules", 1), ("rubert-tiny2", "encoder", 1),
             ("Local LLM", "llm", 1)]
    table(s, [["Test pool", "Precision", "Recall", "F1", "Macro-F1"]] + [
        [label] + [ci(f"ev_test_{k}_{m}") for m in ("p", "r", "f1")]
        + [ci(f"ev_test_{k}_macro") if multi else "—"] for label, k, multi in names],
        [6.6, 6.2, 6.2, 6.2, 6.2], 1.2, 3.6, row_height=1.4, size=14)
    text(s, [("Agreement of the repeated annotation ", "(same annotator, "
              f"{n('agree_n')} assertions): statuses {ci('agree_status_kappa')}, "
              f"groups {ci('agree_coarse_kappa')}, imposed vs other "
              f"{ci('agree_binary_kappa')}."),
             f"All {n('agree_unclear')} assertions marked UNCLEAR in the second pass had another "
             "first label."], 1.2, 12.8, 31, 4, size=17)

    s = backup(prs, model, "Backup: ablation and errors of the rules")
    table(s, [["Removed component", "Change of F1 of IMPOSED [95% CI]"],
              ["Structure of the decision", ci("abl_rules_structure_f1")],
              ["Termination of trigger scope", ci("abl_rules_termination_f1")],
              ["Negation triggers", ci("abl_rules_negated_triggers_f1")],
              ["All triggers", ci("abl_rules_triggers_f1")]],
          [14, 15], 1.3, 3.6, row_height=1.4, size=17)
    text(s, [("Errors on the test pool: ", f"rules {n('errors_rules')}, classifier "
              f"{n('errors_encoder')}, LLM {n('errors_llm')} of {n('ev_test_n')}."),
             ("Main error of the rules: ", "imposed penalty read as a quotation of the law "
              f"({n('conf_rules_imposed_statutory_norm')} cases)."),
             ("Main error of the LLM: ", "a penalty that the court declines to impose labelled "
              f"as imposed ({n('conf_llm_negated_imposed')} cases).")],
         1.2, 11.6, 31, 5, size=18, gap=8)

    s = backup(prs, model, "Backup: hypotheses")
    table(s, [["", "Criterion", "Result", "Verdict"],
              ["H1", "Gain in precision of IMPOSED, rules − baseline",
               ci("diff_test_rules_vs_baseline_p"), "confirmed"],
              ["H2", "F1 on review decisions, classifier − operative-part rule",
               ci("diff_review_encoder_vs_operative_f1"), "not confirmed"],
              ["H3", "Drop of macro-F1 on new regions at most 0.05", ci("drop_rules"),
               "confirmed"],
              ["H4", "Corpus on a laptop: rules, classifier < 1 h; LLM > 24 h",
               f"{n('scal_context_rules_100_proc_min')} min; "
               f"{n('scal_encoder_100_proc_min')} min; {n('llm_corpus_hours')} h", "confirmed"],
              ["H5", "Error of scenario answers decreases in at least 3 of 4 scenarios",
               "3 of 3 testable", "confirmed"]],
          [2, 14.6, 9.4, 5.2], 1.3, 3.6, row_height=1.6, size=16)
    text(s, ["H5: scenarios were adapted after the annotation, because only statuses are "
             "annotated; scenario 2 is not testable, and the gold answer of scenario 3 is zero."],
         1.2, 14.0, 31, 3, size=17)

    s = backup(prs, model, "Backup: penalties for theft, Art. 158(2)")
    s.shapes.add_picture(str(FIG / "figure_5_1_scenario1.png"), Cm(1.3), Cm(3.6), width=Cm(19.5))
    text(s, [("Distance to official statistics: ", f"{n('s1_before_all_assertions_tv')} → "
              f"{n('s1_after_imposed_final_or_upheld_tv')}"),
             ("Error against gold statuses: ", f"{v('h5_s1_rules_err_before')} → "
              f"{v('h5_s1_rules_err_after')}"),
             ("Counted penalties per decision: ", f"{n('ppd_baseline_mean')} → "
              f"{n('ppd_context_rules_final_mean')}"),
             "Official statistics count persons in the whole country, so the comparison is "
             "indicative."], 21.6, 3.8, 11, 11, size=18, gap=12)

    s = backup(prs, model, "Backup: references")
    text(s, [
        "Chapman W. W. et al. A simple algorithm for identifying negated findings and diseases "
        "in discharge summaries. 2001.",
        "Harkema H. et al. ConText: an algorithm for determining negation, experiencer, and "
        "temporal status from clinical reports. 2009.",
        "Saurí R., Pustejovsky J. FactBank: a corpus annotated with event factuality. 2009.",
        "Pareti S. PARC 3.0: a corpus of attribution relations. 2016.",
        "Belikov A. V., Raoult S. Knowledge graphs construction from criminal court appeals: "
        "insights from the French Cassation Court. 2025.",
        "Hairurahman H. et al. From unstructured text to structured reasoning: a hybrid "
        "knowledge graph for Indonesian sentencing analysis. 2026.",
    ], 1.2, 3.6, 31, 13, size=17, gap=10)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--template", required=True, type=Path)
    args = parser.parse_args()
    prs = Presentation(str(args.template))
    slides = list(prs.slides)
    main_part(slides)
    for shape in slides[8].slide_layout.shapes:
        if shape.has_text_frame and shape.text_frame.text.strip():
            runs = [r for p in shape.text_frame.paragraphs for r in p.runs]
            runs[0].text = "Thank you for your attention!"
            for run in runs[1:]:
                run.text = ""
    backup_part(prs, slides[9])
    ids = prs.slides._sldIdLst
    for i in (9, 0):  # the empty backup slide and the instructions of the template
        prs.part.drop_rel(ids[i].rId)
        ids.remove(ids[i])
    for number, s in enumerate(prs.slides, start=1):
        for shape in s.placeholders:
            if shape.placeholder_format.idx == 12:  # static numbers in the template
                shape.text_frame.text = str(number)
    prs.core_properties.author = prs.core_properties.last_modified_by = "Daria Ryzhikova"
    prs.core_properties.title = "Research work, semester 3"
    prs.save(str(OUT))
    print(f"written: {OUT.relative_to(ROOT)} ({len(prs.slides)} slides)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
