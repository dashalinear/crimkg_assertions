"""Registry of the numbers used in the thesis text, computed from the results files.

Every number in the thesis is either read directly from a results file or derived from
such numbers by a formula given here. The registry is written to
results/<date>_thesis_numbers_v1.json with the value, the source file and the formula of
each entry. scripts/check_numbers.py then checks that every number marked in the text with
an HTML comment `<!-- num: key -->` matches the registry.

Usage:
    python scripts/thesis_numbers.py
"""

from __future__ import annotations

import json
from pathlib import Path

from crimkg_assertions.review.triples import wilson

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
DATE = "20261127"
OUT = RESULTS / f"{DATE}_thesis_numbers_v1.json"


def load(name: str) -> dict | None:
    path = RESULTS / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def pct(a: float, b: float) -> float:
    return round(100 * a / b, 1)


#: Short names of the methods in the keys of the gold-standard evaluation.
SHORT = {
    "baseline": "baseline", "operative_rule": "operative", "context_rules": "rules",
    "encoder": "encoder", "encoder[no_structure_prefix]": "encoder_noprefix", "llm": "llm",
}
SETS = {"test": "test", "heldout": "heldout", "heldout:26": "heldout26",
        "test+heldout:first": "first", "test+heldout:review": "review"}


def short(name: str) -> str:
    if name in SHORT:
        return SHORT[name]
    if name.startswith("context_rules["):
        return "rules_" + name[len("context_rules["):-1].removeprefix("no_")
    return name


def r3(x):
    return None if x is None else round(x, 3)


def gold_evaluation(put) -> None:
    """Numbers of Chapters 4 and 5 that depend on the gold standard."""
    f = "20261207_evaluation_gold_v1_v4.json"  # main evaluation; classifier v2
    ev = load(f)
    if ev:
        for set_name, s in SETS.items():
            block = ev["sets"][set_name]
            put(f"ev_{s}_n", block["n"], f, f"sets.{set_name}.n")
            put(f"ev_{s}_docs", block["documents"], f, f"sets.{set_name}.documents")
            for name, m in block["methods"].items():
                k = f"ev_{s}_{short(name)}"
                b, ci = m["imposed_binary"], m.get("ci", {})
                for metric, value in (("p", b["precision"]), ("r", b["recall"]),
                                      ("f1", b["f1"])):
                    put(f"{k}_{metric}", r3(value), f, f"sets.{set_name}.{name}.{metric}")
                for metric, cik in (("p", "imposed_precision"), ("r", "imposed_recall"),
                                    ("f1", "imposed_f1"), ("macro", "macro_f1")):
                    if cik in ci:
                        put(f"{k}_{metric}_lo", r3(ci[cik]["ci_low"]), f, f"ci.{cik}.ci_low")
                        put(f"{k}_{metric}_hi", r3(ci[cik]["ci_high"]), f, f"ci.{cik}.ci_high")
                if "macro_f1" in m:
                    put(f"{k}_macro", r3(m["macro_f1"]), f, f"sets.{set_name}.{name}.macro_f1")
                if "coarse" in m:
                    put(f"{k}_coarse", r3(m["coarse"]["macro_f1"]), f, "coarse.macro_f1")
                if m.get("weighted_imposed_precision") is not None:
                    put(f"{k}_wp", r3(m["weighted_imposed_precision"]), f,
                        "weighted_imposed_precision (4.4)")
                for cls, pc in m.get("per_class", {}).items():
                    if set_name == "test":
                        put(f"{k}_cls_{cls.lower()}_f1", r3(pc["f1"]), f, f"per_class.{cls}.f1")
                    put(f"ev_{s}_support_{cls.lower()}", pc["support"], f,
                        f"sets.{set_name}.per_class.{cls}.support")
            for ref in ("baseline", "operative_rule"):
                for name, d in block.get(f"difference_vs_{ref}", {}).items():
                    k = f"diff_{s}_{short(name)}_vs_{SHORT[ref]}"
                    for metric, dk in (("p", "imposed_precision"), ("r", "imposed_recall"),
                                       ("f1", "imposed_f1")):
                        x = d[dk]
                        put(f"{k}_{metric}", r3(x["estimate"]), f, f"difference.{dk}.estimate")
                        put(f"{k}_{metric}_lo", r3(x["ci_low"]), f, f"difference.{dk}.ci_low")
                        put(f"{k}_{metric}_hi", r3(x["ci_high"]), f, f"difference.{dk}.ci_high")
        for name, t in ev["transfer"].items():
            x = t["test_minus_heldout"]
            k = f"drop_{short(name)}"
            put(k, r3(x["estimate"]), f, f"transfer.{name}.estimate (test minus held-out)")
            put(f"{k}_lo", r3(x["ci_low"]), f, f"transfer.{name}.ci_low")
            put(f"{k}_hi", r3(x["ci_high"]), f, f"transfer.{name}.ci_high")
        for name, e in ev["errors_test"].items():
            put(f"errors_{short(name)}", e["errors"], f, f"errors_test.{name}.errors")
            for pair, n in e["confusions"].items():
                gold, pred = (x.strip().lower() for x in pair.split("->"))
                put(f"conf_{short(name)}_{gold}_{pred}", n, f, f"confusions.{pair}")
            for part, n in e["by_part"].items():
                put(f"errors_{short(name)}_part_{part.lower()}", n, f, f"by_part.{part}")
            for rule, n in e.get("by_rule", {}).items():
                put(f"errors_{short(name)}_rule_{rule.replace(':', '_')}", n, f, f"by_rule.{rule}")

    f = "20261206_evaluation_gold_v1_v3.json"  # classifier v1, frozen before the test pools
    ev = load(f)
    if ev:
        for set_name, s in SETS.items():
            m = ev["sets"][set_name]["methods"]
            for name in ("encoder", "encoder[no_structure_prefix]"):
                k = f"v1_{s}_{short(name)}"
                put(f"{k}_f1", r3(m[name]["imposed_binary"]["f1"]), f, f"{set_name}.{name}.f1")
                put(f"{k}_p", r3(m[name]["imposed_binary"]["precision"]), f, "precision")
                put(f"{k}_r", r3(m[name]["imposed_binary"]["recall"]), f, "recall")
                put(f"{k}_macro", r3(m[name]["macro_f1"]), f, f"{set_name}.{name}.macro_f1")
        d = ev["sets"]["test+heldout:review"]["difference_vs_operative_rule"]["encoder"]
        x = d["imposed_f1"]
        put("v1_diff_review_encoder_vs_operative_f1", r3(x["estimate"]), f, "estimate")
        put("v1_diff_review_encoder_vs_operative_f1_lo", r3(x["ci_low"]), f, "ci_low")
        put("v1_diff_review_encoder_vs_operative_f1_hi", r3(x["ci_high"]), f, "ci_high")
        put("v1_drop_encoder", r3(ev["transfer"]["encoder"]["test_minus_heldout"]["estimate"]), f,
            "transfer.encoder.estimate")
        put("v1_errors_encoder", ev["errors_test"]["encoder"]["errors"], f, "errors_test")

    f = "20261207_method_selection_v2.json"
    sel = load(f)
    if sel:
        for set_name, s in (("test", "test"), ("test+heldout:review", "review")):
            for name, d in sel["sets"][set_name]["difference_vs_context_rules"].items():
                for metric, x in d.items():
                    k = f"sel_{s}_{short(name)}_vs_rules_{metric.replace('imposed_', '')}"
                    put(k, r3(x["estimate"]), f, f"{set_name}.{name}.{metric}.estimate")
                    put(f"{k}_lo", r3(x["ci_low"]), f, "ci_low")
                    put(f"{k}_hi", r3(x["ci_high"]), f, "ci_high")
        for block in sel["ablation_test"].values():
            for name, d in block.items():
                for metric in ("macro_f1", "imposed_f1"):
                    x = d[metric]
                    k = f"abl_{short(name)}_{metric.replace('imposed_', '')}"
                    put(k, r3(x["estimate"]), f, f"ablation.{name}.{metric}.estimate")
                    put(f"{k}_lo", r3(x["ci_low"]), f, "ci_low")
                    put(f"{k}_hi", r3(x["ci_high"]), f, "ci_high")

    for f, k in (("20261206_encoder_training_v1.json", "train_v1"),
                 ("20261207_encoder_training_v2.json", "train_v2"),
                 ("20261207_encoder_training_noprefix_v2.json", "train_noprefix_v2")):
        tr = load(f)
        if tr:
            put(f"{k}_epochs", tr["selected_epochs"], f, "selected_epochs")
            put(f"{k}_examples", tr["training_examples"], f, "training_examples")
            put(f"{k}_hours", round(tr["total_seconds"] / 3600, 1), f, "total_seconds / 3600")
            for epochs, score in tr["cv_macro_f1"].items():
                put(f"{k}_cv_{epochs}", r3(score), f, f"cv_macro_f1.{epochs}")

    f = "20261206_llm_timing_gold_v1.json"
    lt = load(f)
    if lt:
        put("llm_calls", lt["model_calls"], f, "model_calls")
        put("llm_seconds_per_call", round(lt["seconds_per_call"], 1), f, "seconds_per_call")
        q = lt["seconds_per_call_quantiles"]
        put("llm_seconds_median", round(q["median"], 1), f, "quantiles.median")
        put("llm_seconds_p90", round(q["p90"], 1), f, "quantiles.p90")
        put("llm_inference_hours", round(lt["inference_seconds"] / 3600, 1), f,
            "inference_seconds / 3600")
        put("llm_unclear_answers", lt["unclear_answers"], f, "unclear_answers")
        put("llm_server_peak_gib", round(lt["server"]["peak_bytes"] / 2**30, 1), f,
            "server.peak_bytes / 2^30")
        cs = load(f"{DATE}_corpus_stats_v1.json")
        if cs:
            rep = cs["baseline_reproduction"]["corpus"]
            n = rep["penalty_assertions"] + rep["outcome_assertions"]
            put("llm_corpus_hours", round(n * lt["seconds_per_call"] / 3600), f,
                "assertions_total * seconds_per_call / 3600")
            put("llm_corpus_days", round(n * lt["seconds_per_call"] / 86400, 1), f,
                "assertions_total * seconds_per_call / 86400")

    f = "20261207_encoder_corpus_v1.json"
    ec = load(f)
    if ec:
        put("encoder_corpus_assertions", ec["assertions"], f, "assertions")
        put("encoder_corpus_min", round(ec["seconds"] / 60, 1), f, "seconds / 60")

    f = "20261208_scenarios_gold_v1.json"  # H5: scenario answers on the gold standard
    sg = load(f)
    if sg:
        short_sc = {"scenario_1_penalties_158_2": "s1", "scenario_3_acquittals": "s3",
                    "scenario_4_final_penalty": "s4"}
        for name, s in short_sc.items():
            block = sg["scenarios"][name]
            put(f"h5_{s}_n", block["assertions"], f, f"{name}.assertions")
            put(f"h5_{s}_docs", block["documents"], f, f"{name}.documents")
            put(f"h5_{s}_gold_imposed", block["gold_imposed"], f, f"{name}.gold_imposed")
            for m in ("context_rules", "encoder"):
                e, k = block[m], f"h5_{s}_{short(m)}"
                for part in ("gold_answer", "before_answer", "after_answer"):
                    if isinstance(e[part], float):
                        put(f"{k}_{part.split('_')[0]}", r3(e[part]), f, f"{name}.{m}.{part}")
                put(f"{k}_err_before", r3(e["error_before"]), f, f"{name}.{m}.error_before")
                put(f"{k}_err_after", r3(e["error_after"]), f, f"{name}.{m}.error_after")
                d = e["decrease"]
                put(f"{k}_dec", r3(d["estimate"]), f, f"{name}.{m}.decrease.estimate")
                put(f"{k}_dec_lo", r3(d["ci_low"]), f, f"{name}.{m}.decrease.ci_low")
                put(f"{k}_dec_hi", r3(d["ci_high"]), f, f"{name}.{m}.decrease.ci_high")
        put("h5_assertions", sg["assertions"], f, "assertions")

    f = "20261207_scenarios_encoder_v1.json"
    se = load(f)
    if se:
        s1 = se["scenario_1_penalties_158_2"]
        for v in ("after_imposed_final", "after_imposed_final_or_upheld"):
            put(f"s1_encoder_{v}_tv", r3(s1[v]["total_variation_to_official"]), f,
                f"scenario_1.{v}.total_variation_to_official")
            put(f"s1_encoder_{v}_n", s1[v]["assertions"], f, f"scenario_1.{v}.assertions")
        s3 = se["scenario_3_acquittals"]["after_first_instance_imposed"]
        put("s3_encoder_after_pct", round(100 * s3["share"], 2), f,
            "100 * scenario_3.after_first_instance_imposed.share")
        put("s3_encoder_after_acquittals", s3["acquittal"], f, "after.acquittal")
        s4 = se["scenario_4_final_penalty"]
        put("s4_encoder_one_after_pct", round(100 * s4["share_with_exactly_one_after"], 1), f,
            "100 * share_with_exactly_one_after")

    f = "20261227_agreement_v1.json"
    ag = load(f)
    if ag:
        for block, k in (("status", "status"), ("coarse", "coarse"),
                         ("binary_imposed", "binary")):
            a = ag[block]
            put(f"agree_{k}_kappa", r3(a["kappa"]), f, f"{block}.kappa")
            put(f"agree_{k}_kappa_lo", r3(a["ci"]["ci_low"]), f, f"{block}.ci.ci_low")
            put(f"agree_{k}_kappa_hi", r3(a["ci"]["ci_high"]), f, f"{block}.ci.ci_high")
            put(f"agree_{k}_observed", r3(a["observed"]), f, f"{block}.observed")
        put("agree_n", ag["n"], f, "n")
        put("agree_unclear", sum(v for pair, v in ag["disagreements"].items()
                                 if pair.endswith("| UNCLEAR")), f,
            "sum of disagreements with UNCLEAR in the repeated pass")
        for pair, k in (("UPHELD | UNCLEAR", "upheld_unclear"),
                        ("PRIOR_CONVICTION | EXECUTED_SENTENCE", "prior_executed"),
                        ("UPHELD | IMPOSED", "upheld_imposed")):
            put(f"agree_dis_{k}", ag["disagreements"][pair], f, f"disagreements.{pair}")
        put("agree_dis_total", sum(ag["disagreements"].values()), f, "sum(disagreements)")

    f = "20261230_gold_stats_v1.json"
    gs = load(f)
    if gs:
        for status, cells in gs["statuses"].items():
            put(f"gold_status_{status.lower()}", cells["total"], f, f"statuses.{status}.total")
            put(f"gold_status_{status.lower()}_pct", pct(cells["total"], gs["assertions"]), f,
                f"100 * statuses.{status}.total / assertions")

    refinement_numbers(put)


def refinement_numbers(put) -> None:
    """Manual check of the refinement rules and the values before and after them."""
    f = "20261231_refinement_check_v2.json"
    check = load(f)
    if check:
        tasks = check["tasks"]
        put("rcheck_sampled", sum(t["sampled"] for t in tasks.values()), f, "sum(tasks.*.sampled)")
        put("rcheck_unclear", sum(t["unclear"] for t in tasks.values()), f, "sum(tasks.*.unclear)")

        def share(key, right, n, formula):
            put(f"rcheck_{key}_right", right, f, formula)
            put(f"rcheck_{key}_n", n, f, formula)
            put(f"rcheck_{key}_lo", r3(wilson(right, n)[0]), f, f"Wilson 95% low, {formula}")

        for task, t in tasks.items():
            strata = t["strata"].values()
            share(task, sum(s["right"] for s in strata), sum(s["n"] for s in strata),
                  f"sum(tasks.{task}.strata)")
        for task, stratum in (("location", "INSTITUTION"), ("location", "UNKNOWN_CONTEXT"),
                              ("provision", "flagged"), ("provision", "other")):
            s = tasks[task]["strata"][stratum]
            share(f"{task}_{stratum.lower()}", s["right"], s["n"], f"{task}.strata.{stratum}")
        common = ("TRIAL", "APPEAL", "CASSATION", "FIRST_INSTANCE_OTHER")
        for name, inside in (("common", True), ("rare", False)):
            s = [v for k, v in tasks["stage"]["strata"].items() if (k in common) == inside]
            share(f"stage_{name}", sum(x["right"] for x in s), sum(x["n"] for x in s),
                  f"stage.strata, {name} classes")
        types = tasks["penalty"]["types"]
        for name, test in (
            ("term", lambda k: k.startswith("IMPRISONMENT:")),
            ("term_changed", lambda k: k.startswith("IMPRISONMENT:") and k.endswith(":changed")),
            ("restriction", lambda k: k.startswith("RESTRICTION_OF_FREEDOM:")),
            ("conditional_other", lambda k: ":conditional:" in k
             and not k.startswith("IMPRISONMENT:")),
        ):
            s = [v for k, v in types.items() if test(k)]
            share(name, sum(x["right"] for x in s), sum(x["n"] for x in s),
                  f"penalty.types, {name}")

    f = "20261231_refinement_applied_v1.json"
    applied = load(f)
    if applied:
        t = applied["imprisonment_terms"]
        put("rapp_terms", t["assertions"], f, "imprisonment_terms.assertions")
        put("rapp_terms_replaced", t["replaced"], f, "imprisonment_terms.replaced")
        put("rapp_terms_replaced_pct", pct(t["replaced"], t["assertions"]), f,
            "100 * replaced / assertions")
        put("rapp_terms_not_read", t["not_read_kept_from_graph"], f, "not_read_kept_from_graph")
        put("rapp_terms_over_30y", t["after"]["longer_than_30_years"], f,
            "imprisonment_terms.after.longer_than_30_years")
        own = t["imposed_by_the_issuing_court"]
        put("rapp_own_terms", own["assertions"], f, "imposed_by_the_issuing_court.assertions")
        for name, block in (("all", t), ("own", own)):
            for side in ("before", "after"):
                put(f"rapp_{name}_median_{side}", int(block[side]["median_months"]), f,
                    f"{name}.{side}.median_months")
                put(f"rapp_{name}_mean_{side}", round(block[side]["mean_months"], 1), f,
                    f"{name}.{side}.mean_months")
        for name in ("provisions", "locations"):
            for k in ("before", "after", "documents_before", "documents_after"):
                put(f"rapp_{name}_{k}", applied[name][k], f, f"{name}.{k}")
            put(f"rapp_{name}_excluded_pct", round(100 * applied[name]["excluded_share"], 1), f,
                f"100 * {name}.excluded_share")
            for k, v in applied[name]["excluded_by_reason"].items():
                put(f"rapp_{name}_{k}", v, f, f"{name}.excluded_by_reason.{k}")
    f = "20261230_refinement_v1.json"
    counts = load(f)
    if counts:
        for k in ("months_dropped", "months_read_as_years"):
            put(f"refine_{k}", counts["tables"]["imprisonment_term_change"][k], f,
                f"tables.imprisonment_term_change.{k}")


def main() -> int:
    reg: dict[str, dict] = {}

    def put(key, value, source, formula):
        reg[key] = {"value": value, "source": source, "formula": formula}

    # -- corpus statistics ---------------------------------------------------------------
    f = f"{DATE}_corpus_stats_v1.json"
    cs = load(f)
    if cs:
        h = cs["heuristic_structure"]
        rep = cs["baseline_reproduction"]["corpus"]
        put("documents", cs["documents"], f, "documents")
        put("regions", len(cs["documents_by_region"]), f, "len(documents_by_region)")
        put("courts", cs.get("courts"), f, "courts")
        put("penalty_assertions", rep["penalty_assertions"], f, "baseline_reproduction")
        put("outcome_assertions", rep["outcome_assertions"], f, "baseline_reproduction")
        put("documents_with_penalty", rep["documents_with_penalty"], f, "baseline_reproduction")
        put("assertions_total", rep["penalty_assertions"] + rep["outcome_assertions"], f,
            "penalty_assertions + outcome_assertions")
        put("reproduction_identical", cs["baseline_reproduction"]["identical"], f, "identical")
        for k, v in rep["penalties_by_type"].items():
            put(f"penalties_{k.lower()}", v, f, f"penalties_by_type.{k}")
        for k, v in rep["outcomes_by_type"].items():
            put(f"outcomes_{k.lower()}", v, f, f"outcomes_by_type.{k}")
        put("acquittal_share_of_outcomes_pct",
            pct(rep["outcomes_by_type"]["ACQUITTAL"], rep["outcome_assertions"]), f,
            "100 * ACQUITTAL / outcome_assertions")
        lengths = cs["text_length_chars"]
        put("text_length_median", lengths["median"], f, "text_length_chars.median")
        put("text_length_p90", lengths["p90"], f, "text_length_chars.p90")
        for k, v in h["documents_by_group"].items():
            put(f"docs_group_{k.lower()}", v, f, f"documents_by_group.{k}")
        for k, v in h["documents_by_court_level"].items():
            put(f"docs_court_{k}", v, f, f"documents_by_court_level.{k}")
        for k, v in h["documents_by_instance"].items():
            put(f"docs_instance_{k.lower()}", v, f, f"documents_by_instance.{k}")
        markers = h["documents_by_markers"]
        no_op = markers.get("no_operative+established", 0) + markers.get(
            "no_operative+no_established", 0)
        put("docs_without_operative_marker", no_op, f, "documents_by_markers no_operative*")
        put("docs_without_operative_marker_pct", pct(no_op, cs["documents"]), f,
            "100 * docs_without_operative_marker / documents")
        for k, v in h["review_decisions_by_outcome"].items():
            put(f"review_docs_{k.lower()}", v, f, f"review_decisions_by_outcome.{k}")
        review_total = sum(h["review_decisions_by_outcome"].values())
        put("review_docs_total", review_total, f, "sum(review_decisions_by_outcome)")
        for k, v in h["review_decisions_by_reviewed_decision"].items():
            put(f"review_docs_reviewing_{k.lower()}", v, f,
                f"review_decisions_by_reviewed_decision.{k}")
        for inst, parts in h["penalties_by_instance_and_part"].items():
            total = sum(parts.values())
            put(f"penalties_{inst.lower()}_total", total, f,
                f"sum(penalties_by_instance_and_part.{inst})")
            for part, v in parts.items():
                put(f"penalties_{inst.lower()}_{part.lower()}", v, f,
                    f"penalties_by_instance_and_part.{inst}.{part}")
                put(f"penalties_{inst.lower()}_{part.lower()}_pct", pct(v, total), f,
                    f"100 * {part} / total of {inst}")
        for inst, parts in h["outcomes_by_instance_and_part"].items():
            total = sum(parts.values())
            put(f"outcomes_{inst.lower()}_total", total, f,
                f"sum(outcomes_by_instance_and_part.{inst})")
            for part, v in parts.items():
                put(f"outcomes_{inst.lower()}_{part.lower()}", v, f,
                    f"outcomes_by_instance_and_part.{inst}.{part}")
                put(f"outcomes_{inst.lower()}_{part.lower()}_pct", pct(v, total), f,
                    f"100 * {part} / total of {inst}")
        acq = h["outcomes_by_type_and_group"]["ACQUITTAL"]
        conv = h["outcomes_by_type_and_group"]["CONVICTION"]
        fv_total = sum(v.get("FIRST_VERDICT", 0) for v in h["outcomes_by_type_and_group"].values())
        put("acquittals_first_verdict", acq.get("FIRST_VERDICT", 0), f,
            "outcomes_by_type_and_group.ACQUITTAL.FIRST_VERDICT")
        put("outcomes_first_verdict_total", fv_total, f, "sum over types, FIRST_VERDICT")
        put("acquittals_first_verdict_pct", pct(acq.get("FIRST_VERDICT", 0), fv_total), f,
            "100 * acquittals_first_verdict / outcomes_first_verdict_total")
        put("acquittals_appellate_ruling", acq.get("APPELLATE_RULING", 0), f,
            "outcomes_by_type_and_group.ACQUITTAL.APPELLATE_RULING")
        put("acquittals_outside_first_verdict", rep["outcomes_by_type"]["ACQUITTAL"]
            - acq.get("FIRST_VERDICT", 0), f, "ACQUITTAL - acquittals_first_verdict")
        put("convictions_first_verdict", conv.get("FIRST_VERDICT", 0), f,
            "outcomes_by_type_and_group.CONVICTION.FIRST_VERDICT")
        ppd = cs["penalties_per_document_with_penalty"]
        put("penalties_per_document_mean", round(ppd["mean"], 2), f, "mean")
        dist = ppd["distribution"]
        many = sum(v for k, v in dist.items() if k != "1")
        put("docs_more_than_one_penalty", many, f, "sum(distribution) - distribution['1']")
        put("docs_more_than_one_penalty_pct", pct(many, sum(dist.values())), f,
            "100 * docs_more_than_one_penalty / documents_with_penalty")
        put("docs_ten_or_more_penalties", dist.get("10", 0), f, "distribution['10']")
        neg = cs["negation_cue"]
        put("negation_cue_total", neg["total"], f, "negation_cue.total")
        put("negation_cue_pct_of_penalties", pct(neg["total"], rep["penalty_assertions"]), f,
            "100 * negation_cue.total / penalty_assertions")
        put("negation_cue_pct_of_restriction",
            pct(neg["total"], rep["penalties_by_type"]["RESTRICTION_OF_FREEDOM"]), f,
            "100 * negation_cue.total / RESTRICTION_OF_FREEDOM")
        put("months_read_as_years", cs["baseline_value_indicator"]["assertions"], f,
            "baseline_value_indicator.assertions")
        put("srok_mentions", cs["baseline_recall_indicator"]["mentions"], f,
            "baseline_recall_indicator.mentions")
        put("srok_documents", cs["baseline_recall_indicator"]["documents"], f,
            "baseline_recall_indicator.documents")
        sc = cs["scenario_cells"]["documents_with_penalty"]
        for cell in ("158-2", "228-2"):
            put(f"scenario_{cell}_docs_with_penalty", sum(sc.get(cell, {}).values()), f,
                f"sum(scenario_cells.documents_with_penalty.{cell})")
            for region, v in sc.get(cell, {}).items():
                code = region.split()[0]
                put(f"scenario_{cell}_docs_with_penalty_r{code}", v, f,
                    f"scenario_cells.documents_with_penalty.{cell}.{region}")
        for region, v in cs["documents_by_region"].items():
            put(f"docs_region_{region.split()[0]}", v, f, f"documents_by_region.{region}")

    # -- samples ---------------------------------------------------------------------------
    for name, prefix in (("pilot_v2", "pilot"), ("gold_v1", "gold")):
        f = f"{DATE}_{name}_manifest.json"
        m = load(f)
        if not m:
            continue
        put(f"{prefix}_selected", m["selected"], f, "selected")
        put(f"{prefix}_documents", m["documents_selected"], f, "documents_selected")
        put(f"{prefix}_strata", len(m["strata"]), f, "len(strata)")
        put(f"{prefix}_frame", m["assertions_in_frame"], f, "assertions_in_frame")
        pools: dict[str, list[int]] = {}
        for key, s in m["strata"].items():
            p = key.split("|")[0]
            pools.setdefault(p, [0, 0])
            pools[p][0] += s["frame_size"]
            pools[p][1] += s["selected"]
        for p, (frame, selected) in pools.items():
            put(f"{prefix}_{p}_frame", frame, f, f"sum(frame_size) of pool {p}")
            put(f"{prefix}_{p}_selected", selected, f, f"sum(selected) of pool {p}")
    f = f"{DATE}_gold_v1_second_manifest.json"
    m = load(f)
    if m:
        put("second_selected", m["selected"], f, "selected")
        for p, v in m["by_pool"].items():
            put(f"second_{p}", v, f, f"by_pool.{p}")

    # -- sampling design ------------------------------------------------------------------
    f = "../configs/gold_v1.json"
    g = json.loads((ROOT / "configs" / "gold_v1.json").read_text(encoding="utf-8"))
    put("config_context_before", g["context_before"], f, "context_before")
    put("config_context_after", g["context_after"], f, "context_after")
    put("config_max_per_document", g["max_per_document"], f, "max_per_document")
    put("config_small_region_threshold", g["split"]["small_region_threshold"], f,
        "split.small_region_threshold")
    put("config_heldout_regions", len(g["split"]["heldout_regions"]), f,
        "len(split.heldout_regions)")

    # -- methods ---------------------------------------------------------------------------
    f = f"{DATE}_encoder_model_v1.json"
    em = load(f)
    if em:
        put("encoder_params_m", round(em["parameters_total"] / 1e6, 1), f, "parameters_total / 1e6")
        for k in ("hidden_size", "layers", "attention_heads", "max_position_embeddings"):
            put(f"encoder_{k}", em[k], f, k)
        put("encoder_left", em["input"]["left"], f, "input.left")
        put("encoder_right", em["input"]["right"], f, "input.right")
        put("encoder_max_length", em["input"]["max_length"], f, "input.max_length")
    f = f"{DATE}_trigger_lexicon_v1.csv"
    path = RESULTS / f
    if path.exists():
        import csv

        rows = list(csv.DictReader(path.read_text(encoding="utf-8-sig").splitlines()))
        put("lexicon_triggers", len(rows), f, "rows")
        statuses = {}
        for r in rows:
            statuses[r["status"]] = statuses.get(r["status"], 0) + 1
        put("lexicon_statuses", len(statuses), f, "distinct status")
        for k, v in statuses.items():
            put(f"lexicon_{k.strip('_').lower()}", v, f, f"rows with status {k}")

    # -- references -----------------------------------------------------------------------
    f = "../references/summary.json"
    r = json.loads((ROOT / "references" / "summary.json").read_text(encoding="utf-8"))
    for k in ("sources_total", "recent_scientific_2022_2027", "vak_confirmed",
              "scopus_wos_confirmed", "legal_and_policy", "classics_tools_own"):
        put(f"refs_{k}", r[k], f, k)
    put("refs_vak_pct", round(100 * r["vak_share"], 1), f, "100 * vak_share")
    put("refs_scopus_pct", round(100 * r["scopus_wos_share"], 1), f, "100 * scopus_wos_share")

    # -- status distribution --------------------------------------------------------------
    f = f"{DATE}_status_distribution_v1.json"
    sd = load(f)
    if sd:
        main = sd["main_penalties_per_document"]
        for method in ("baseline", "operative_rule", "context_rules", "context_rules_final"):
            a = main[method]["all"]
            put(f"ppd_{method}_mean", round(a["mean"], 2), f, f"{method}.all.mean")
            put(f"ppd_{method}_docs", a["documents"], f, f"{method}.all.documents")
            put(f"ppd_{method}_assertions", a["assertions"], f, f"{method}.all.assertions")
            put(f"ppd_{method}_multi_pct", round(100 * a["share_with_more_than_one"], 1), f,
                f"100 * {method}.all.share_with_more_than_one")
            put(f"ppd_{method}_docs_without_main",
                main[method]["documents_with_penalty_and_no_main_penalty"], f,
                f"{method}.documents_with_penalty_and_no_main_penalty")
        totals: dict[str, dict[str, int]] = {}
        for method, groups in sd["status_by_method_and_group"].items():
            for statuses in groups.values():
                for status, v in statuses.items():
                    totals.setdefault(method, {}).setdefault(status, 0)
                    totals[method][status] += v
        for method, statuses in totals.items():
            n = sum(statuses.values())
            for status, v in statuses.items():
                put(f"status_{method}_{status.lower()}", v, f, f"sum over groups of {status}")
                put(f"status_{method}_{status.lower()}_pct", pct(v, n), f, f"100 * {status} / all")
        put("status_assertions", sd["assertions"], f, "assertions")
        rules = sd["context_rules_fired"]
        defaults = sum(v for k, v in rules.items() if k.startswith("default:"))
        put("rules_default_fired", defaults, f, "sum of default:* rules")
        put("rules_trigger_fired", sd["assertions"] - defaults, f, "assertions - defaults")
        put("rules_trigger_pct", pct(sd["assertions"] - defaults, sd["assertions"]), f,
            "100 * rules_trigger_fired / assertions")
        put("rules_distinct_fired", len(rules), f, "len(context_rules_fired)")
        for k in ("without", "asks", "criminal_record", "provides", "previous_verdict"):
            put(f"rule_{k}", rules.get(k, 0), f, f"context_rules_fired.{k}")

    # -- years of the corpus ---------------------------------------------------------------
    f = "20261203_decision_years_v1.json"
    dy = load(f)
    if dy:
        put("years_2010_2016_pct", round(100 * dy["share_2010_2016"], 1), f,
            "100 * share_2010_2016")
        put("cassation_second_instance", dy["cassation_second_instance"], f,
            "cassation_second_instance")

    # -- scenarios -------------------------------------------------------------------------
    f = "20261204_scenarios_v2.json"  # official figures of the same years as the corpus
    sc = load(f)
    if sc:
        s1 = sc["scenario_1_penalties_158_2"]
        for variant in ("before_all_assertions", "after_imposed_final",
                        "after_imposed_final_or_upheld"):
            v = s1[variant]
            put(f"s1_{variant}_n", v["assertions"], f, f"{variant}.assertions")
            put(f"s1_{variant}_docs", v["documents"], f, f"{variant}.documents")
            put(f"s1_{variant}_tv", round(v["total_variation_to_official"], 3), f,
                f"{variant}.total_variation_to_official")
            for k, x in v["shares"].items():
                put(f"s1_{variant}_{k}_pct", None if x is None else round(100 * x, 1), f,
                    f"100 * {variant}.shares.{k}")
        for k, x in s1["official_form_10_3_shares"].items():
            put(f"s1_official_{k}_pct", round(100 * x, 1), f, f"100 * official shares.{k}")
        s2 = sc["scenario_2_appellate_review"]
        put("s2_docs", s2["appellate_decisions_on_verdicts"], f, "appellate_decisions_on_verdicts")
        for k, x in s2["shares"].items():
            put(f"s2_{k.lower()}_pct", round(100 * x, 1), f, f"100 * shares.{k}")
        for k in ("reversed", "modified"):
            put(f"s2_official_{k}_pct", round(100 * s2["official_form_6"][f"{k}_share"], 1), f,
                f"100 * official_form_6.{k}_share")
        s3 = sc["scenario_3_acquittals"]
        for variant in ("before_all_documents", "before_first_instance_documents",
                        "after_first_instance_imposed"):
            v = s3[variant]
            put(f"s3_{variant}_acq", v["acquittal"], f, f"{variant}.acquittal")
            put(f"s3_{variant}_conv", v["conviction"], f, f"{variant}.conviction")
            put(f"s3_{variant}_pct", None if v["share"] is None else round(100 * v["share"], 2),
                f, f"100 * {variant}.share")
        official = s3["official_form_10_1"]
        public = official["share_without_private_prosecution"]
        put("s3_official_all_pct", round(100 * official["share_all_cases"], 2), f,
            "100 * official_form_10_1.share_all_cases")
        put("s3_official_public_pct", round(100 * public, 2), f,
            "100 * official_form_10_1.share_without_private_prosecution")
        for name, variant in (("before_first", "before_first_instance_documents"),
                              ("after", "after_first_instance_imposed"),
                              ("before_all", "before_all_documents")):
            put(f"s3_{name}_ratio", round(s3[variant]["share"] / public, 1), f,
                f"{variant}.share / share_without_private_prosecution")
        s4 = sc["scenario_4_final_penalty"]
        put("s4_docs", s4["appellate_decisions_that_modify_with_penalty_assertions"], f,
            "appellate_decisions_that_modify_with_penalty_assertions")
        for label, value in s4["penalties_per_decision_before"].items():
            put(f"s4_before_{label.replace('+', 'plus')}", value, f,
                f"penalties_per_decision_before.{label}")
        for label, value in s4["final_penalties_per_decision_after"].items():
            put(f"s4_after_{label.replace('+', 'plus')}", value, f,
                f"final_penalties_per_decision_after.{label}")
        after = s4["final_penalties_per_decision_after"]
        put("s4_after_2_or_more", after.get("2", 0) + after.get("3+", 0), f,
            "final_penalties_per_decision_after: 2 + 3+")
        put("s4_one_before_pct", round(100 * s4["share_with_exactly_one_before"], 1), f,
            "100 * share_with_exactly_one_before")
        put("s4_one_after_pct", round(100 * s4["share_with_exactly_one_after"], 1), f,
            "100 * share_with_exactly_one_after")

    # -- scalability ----------------------------------------------------------------------
    f = f"{DATE}_scalability_v1.json"
    sl = load(f)
    if sl:
        # The encoder was measured again without concurrent load (v2); its runs replace the
        # encoder runs of v1, whose 50% and 100% runs overlapped with other work.
        f2 = f"{DATE}_scalability_encoder_v2.json"
        v2 = load(f2)
        for run in sl["runs"]:
            run["_source"] = f
        if v2:
            for run in v2["runs"]:
                run["_source"] = f2
            sl["runs"] = [r for r in sl["runs"] if r["method"] != "encoder"] + v2["runs"]
        for run in sl["runs"]:
            if run["repeat"] != 0:
                continue
            f = run["_source"]
            tag = f"{run['method']}_{int(round(run['fraction'] * 100))}"
            put(f"scal_{tag}_proc_s", round(run["processing_seconds"], 1), f,
                f"runs[{tag}].processing_seconds")
            put(f"scal_{tag}_wall_s", round(run["wall_seconds"], 1), f,
                f"runs[{tag}].wall_seconds")
            put(f"scal_{tag}_mem_mib", round(run["peak_memory_bytes"] / 2**20), f,
                f"runs[{tag}].peak_memory_bytes / 2**20")
            put(f"scal_{tag}_assertions", run["assertions"], f, f"runs[{tag}].assertions")
            put(f"scal_{tag}_per_s", round(run["assertions"] / run["processing_seconds"]), f,
                "assertions / processing_seconds")
        small = {}
        for run in sl["runs"]:
            if run["fraction"] == 0.1:
                small.setdefault(run["method"], []).append(run["processing_seconds"])
        sources = {r["method"]: r["_source"] for r in sl["runs"]}
        for method, values in small.items():
            spread = (max(values) - min(values)) / min(values) if min(values) else None
            put(f"scal_{method}_10_spread_pct", round(100 * spread, 1), sources[method],
                "100 * (max - min) / min over repeats at 10%")
        first = {(r["method"], r["fraction"]): r for r in sl["runs"] if r["repeat"] == 0}
        for method in {r["method"] for r in sl["runs"]}:
            small, full = first.get((method, 0.1)), first.get((method, 1.0))
            f = sources[method]
            if small and full:
                put(f"scal_{method}_ratio_100_10",
                    round(full["processing_seconds"] / small["processing_seconds"], 1), f,
                    "processing_seconds at 100% / at 10%")
                put(f"scal_{method}_100_proc_min", round(full["processing_seconds"] / 60, 1), f,
                    "processing_seconds at 100% / 60")
                put(f"scal_{method}_100_wall_min", round(full["wall_seconds"] / 60, 1), f,
                    "wall_seconds at 100% / 60")
        base, rules = first.get(("baseline", 1.0)), first.get(("context_rules", 1.0))
        if base and rules:
            put("scal_rules_minus_baseline_100_s",
                round(rules["processing_seconds"] - base["processing_seconds"], 1),
                f"{DATE}_scalability_v1.json", "context_rules - baseline at 100%")
        m = sl["machine"]
        f = f"{DATE}_scalability_v1.json"
        put("machine_logical_cpus", m["logical_cpus"], f, "machine.logical_cpus")
        put("machine_memory_gib", round(m["memory_bytes"] / 2**30, 1), f, "machine.memory_bytes")
        put("machine_physical_cpus", m["physical_cpus"], f, "machine.physical_cpus")

    gold_evaluation(put)

    OUT.write_text(json.dumps(reg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(reg)} numbers -> {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
