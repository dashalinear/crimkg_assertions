"""Figures of the thesis, drawn from the results files.

Colours are the first slots of a validated categorical palette in fixed order; every
figure has a legend and direct labels, so identity does not depend on colour alone
(the thesis may be printed in grayscale). Figures are written to build/figures/.

Usage:
    python scripts/make_figures.py
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
OUT = ROOT / "build" / "figures"
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]
INK, MUTED, GRID = "#1f1f1e", "#5f5e58", "#e4e3de"
HATCHES = ["", "//", "..", "xx"]

plt.rcParams.update({
    "font.family": "Times New Roman",
    "font.size": 11,
    "axes.edgecolor": MUTED,
    "axes.labelcolor": INK,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "svg.fonttype": "none",
})


def load(name: str) -> dict | None:
    path = RESULTS / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def figure_parts() -> Path | None:
    stats = load("20261127_corpus_stats_v1.json")
    if not stats:
        return None
    table = stats["heuristic_structure"]["penalties_by_instance_and_part"]
    rows = [("First instance", "FIRST"), ("Appellate", "APPELLATE"),
            ("Cassation and supervisory", "CASSATION")]
    parts = [("Introductory part", "INTRODUCTORY"),
             ("Descriptive-motivational part", "DESCRIPTIVE"),
             ("Operative part", "OPERATIVE"), ("Part not found", "UNKNOWN")]
    fig, ax = plt.subplots(figsize=(6.5, 2.6), dpi=300)
    for y, (_, key) in enumerate(rows):
        counts = table.get(key, {})
        total = sum(counts.values())
        left = 0.0
        for i, (_, part) in enumerate(parts):
            share = 100 * counts.get(part, 0) / total
            ax.barh(y, share, left=left, color=SERIES[i], hatch=HATCHES[i], edgecolor="white",
                    linewidth=1.5, height=0.6)
            if share >= 8:
                ax.text(left + share / 2, y, f"{share:.1f}%", ha="center", va="center",
                        color=INK, fontsize=10,
                        bbox={"boxstyle": "round,pad=0.2", "fc": "white", "ec": "none"})
            left += share
    ax.set_yticks(range(len(rows)), [r[0] for r in rows])
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("Share of penalty assertions, %")
    ax.legend([p[0] for p in parts], ncols=2, frameon=False, loc="upper center",
              bbox_to_anchor=(0.45, -0.32), fontsize=10)
    fig.tight_layout()
    path = OUT / "figure_2_1_parts.png"
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def figure_scalability() -> Path | None:
    data = load("20261127_scalability_v1.json")
    if not data:
        return None
    encoder = load("20261127_scalability_encoder_v2.json")
    if encoder:  # measured again without concurrent load
        data["runs"] = [r for r in data["runs"] if r["method"] != "encoder"] + encoder["runs"]
    names = {"baseline": "Baseline pipeline", "operative_rule": "Operative-part rule",
             "context_rules": "Contextual rules", "encoder": "Classifier (rubert-tiny2)"}
    fig, ax = plt.subplots(figsize=(6.5, 3.4), dpi=300)
    markers = ["o", "s", "^", "D"]
    ends: list[tuple[float, float]] = []
    for i, (method, label) in enumerate(names.items()):
        runs = sorted((r for r in data["runs"] if r["method"] == method and r["repeat"] == 0),
                      key=lambda r: r["fraction"])
        if not runs:
            continue
        x = [100 * r["fraction"] for r in runs]
        y = [r["processing_seconds"] / 60 for r in runs]
        ax.plot(x, y, color=SERIES[i], linewidth=2, marker=markers[i], markersize=6, label=label)
        ends.append((y[-1], x[-1]))
    # end labels, moved apart vertically so that close lines do not overlap
    placed: list[float] = []
    for value, x_end in sorted(ends):
        pos = max([value] + [p + 0.7 for p in placed])
        placed.append(pos)
        ax.annotate(f"{value:.1f} min", (x_end, value), xytext=(x_end + 3, pos),
                    textcoords="data", va="center", fontsize=10, color=INK)
    ax.set_xticks([10, 25, 50, 100])
    ax.set_xlim(0, 115)
    ax.set_ylim(bottom=0)
    ax.set_xlabel("Share of the corpus, %")
    ax.set_ylabel("Processing time, min")
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.legend(frameon=False, fontsize=10)
    fig.tight_layout()
    path = OUT / "figure_4_1_scalability.png"
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def figure_scenario1() -> Path | None:
    data = load("20261127_scenarios_v1.json")
    if not data:
        return None
    s1 = data["scenario_1_penalties_158_2"]
    cats = [("imprisonment", "Imprisonment"),
            ("conditional_imprisonment", "Conditional\nimprisonment"),
            ("correctional_labor", "Correctional\nlabour"),
            ("compulsory_labor", "Compulsory\nlabour"),
            ("fine", "Fine"), ("restriction_of_freedom", "Restriction\nof freedom")]
    series = [("Graph before resolution", s1["before_all_assertions"]["shares"]),
              ("Graph after resolution", s1["after_imposed_final_or_upheld"]["shares"]),
              ("Official statistics, 2025", s1["official_form_10_3_2025_shares"])]
    fig, ax = plt.subplots(figsize=(6.5, 3.4), dpi=300)
    width = 0.26
    for i, (label, shares) in enumerate(series):
        xs = [j + (i - 1) * width for j in range(len(cats))]
        ys = [100 * (shares[c] or 0) for c, _ in cats]
        ax.bar(xs, ys, width=width - 0.03, color=SERIES[i], hatch=HATCHES[i], edgecolor="white",
               linewidth=1.0, label=label)
    ax.set_xticks(range(len(cats)), [c[1] for c in cats], fontsize=10)
    ax.set_ylabel("Share of counted penalties, %")
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=10)
    fig.tight_layout()
    path = OUT / "figure_5_1_scenario1.png"
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for make in (figure_parts, figure_scalability, figure_scenario1):
        path = make()
        print(f"{make.__name__}: {path.relative_to(ROOT) if path else 'results missing'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
