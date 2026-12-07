#!/usr/bin/env python3
"""Generate the Deliverable 4 final report PDF with embedded figures."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    Image,
    KeepTogether,
    ListFlowable,
    ListItem,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

RESULTS = ROOT / "results"
FIGS = ROOT / "report" / "figures"
OUT = ROOT / "report" / "Light_Up_Akari_Final_Report.pdf"

TEAL = colors.Color(0.06, 0.41, 0.36)
INK = colors.Color(0.11, 0.14, 0.13)
MUTED = colors.Color(0.36, 0.42, 0.39)
LINE = colors.Color(0.84, 0.80, 0.72)
PAPER = colors.Color(0.98, 0.96, 0.93)


def fmt(v, digits=1):
    if v is None:
        return "-"
    if isinstance(v, float):
        return f"{v:.{digits}f}"
    return str(v)


def build_styles():
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="CoverTitle",
            fontName="Times-Bold",
            fontSize=22,
            leading=26,
            textColor=INK,
            alignment=TA_CENTER,
            spaceAfter=8,
        )
    )
    styles.add(
        ParagraphStyle(
            name="CoverSub",
            fontName="Times-Roman",
            fontSize=12,
            leading=16,
            textColor=MUTED,
            alignment=TA_CENTER,
            spaceAfter=4,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Sec",
            fontName="Times-Bold",
            fontSize=13,
            leading=16,
            textColor=TEAL,
            spaceBefore=12,
            spaceAfter=6,
        )
    )
    styles.add(
        ParagraphStyle(
            name="BodyJust",
            fontName="Times-Roman",
            fontSize=10.5,
            leading=14,
            textColor=INK,
            alignment=TA_JUSTIFY,
            spaceAfter=6,
        )
    )
    styles.add(
        ParagraphStyle(
            name="FigCap",
            fontName="Times-Italic",
            fontSize=9,
            leading=11,
            textColor=MUTED,
            alignment=TA_CENTER,
            spaceBefore=3,
            spaceAfter=10,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Tiny",
            fontName="Times-Roman",
            fontSize=8.5,
            leading=11,
            textColor=MUTED,
            alignment=TA_CENTER,
        )
    )
    return styles


def header_footer(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(LINE)
    canvas.setLineWidth(0.6)
    canvas.line(18 * mm, A4[1] - 12 * mm, A4[0] - 18 * mm, A4[1] - 12 * mm)
    canvas.setFont("Times-Roman", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(18 * mm, A4[1] - 10 * mm, "CS246 Artificial Intelligence, Final Report")
    canvas.drawRightString(A4[0] - 18 * mm, A4[1] - 10 * mm, "Light Up (Akari) CSP")
    canvas.line(18 * mm, 12 * mm, A4[0] - 18 * mm, 12 * mm)
    canvas.drawCentredString(A4[0] / 2, 8 * mm, f"Page {doc.page}")
    canvas.restoreState()


def fig(path: Path, width=6.3 * inch):
    if not path.exists():
        return Paragraph(f"[Missing figure: {path.name}]", getSampleStyleSheet()["Normal"])
    # preserve aspect
    from PIL import Image as PILImage

    im = PILImage.open(path)
    w, h = im.size
    height = width * (h / w)
    return Image(str(path), width=width, height=height)


def main():
    summary_path = RESULTS / "summary.json"
    if not summary_path.exists():
        raise SystemExit("Missing results/summary.json - run experiments/run_experiments.py first")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    methods = summary["methods"]
    by_diff = summary["by_difficulty"]
    n_easy = by_diff.get("easy", {}).get("bt", {}).get("n", 0)
    n_med = by_diff.get("medium", {}).get("bt", {}).get("n", 0)
    n_hard = by_diff.get("hard", {}).get("bt", {}).get("n", 0)
    styles = build_styles()

    doc = SimpleDocTemplate(
        str(OUT),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=16 * mm,
        title="Light Up (Akari): Comparing CSP Search Configurations",
        author="Mari Tadevosyan, Gor Arutiunian, Tigran Karapetyan",
    )

    story = []

    # Cover / title block
    story.append(Spacer(1, 8 * mm))
    story.append(Paragraph("Light Up (Akari): Comparing CSP Search Configurations", styles["CoverTitle"]))
    story.append(
        Paragraph(
            "CS246 Artificial Intelligence - Deliverable 4",
            styles["CoverSub"],
        )
    )
    story.append(
        Paragraph(
            "Mari Tadevosyan, Gor Arutiunian, Tigran Karapetyan",
            styles["CoverSub"],
        )
    )
    story.append(Paragraph("8 December 2026", styles["CoverSub"]))
    story.append(Spacer(1, 4 * mm))

    # 1. Introduction
    story.append(Paragraph("1. Introduction and Problem Statement", styles["Sec"]))
    story.append(
        Paragraph(
            "Light Up (Akari) is a grid logic puzzle: bulbs must be placed on white cells so that "
            "every white cell is illuminated. Light travels along a row or column until blocked by a "
            "black cell or the board edge. Two bulbs may never illuminate one another, and each "
            "numbered black cell must have exactly the indicated number of orthogonally adjacent bulbs. "
            "We model Akari as a binary constraint satisfaction problem (CSP) in which every white cell "
            "is a variable with domain {0,1} (empty or bulb). Constraints encode visibility conflicts, "
            "clue cardinalities, and full illumination of the board. Deciding whether an Akari instance "
            "is solvable is NP-complete [2], which motivates backtracking search with heuristics and "
            "propagation rather than naive enumeration [3,4].",
            styles["BodyJust"],
        )
    )
    story.append(
        Paragraph(
            "Following the course treatment of CSPs (Russell &amp; Norvig, Ch. 5), we implement and "
            "compare four backtracking configurations that share the same representation: (1) basic "
            "chronological backtracking (BT); (2) backtracking with the Minimum Remaining Values (MRV) "
            "heuristic; (3) backtracking with forward checking (FC); and (4) the combination MRV+FC. "
            "This report focuses on experimental design, quantitative results, and interpretation.",
            styles["BodyJust"],
        )
    )

    story.append(Paragraph("1.1 What We Built and How MRV Works", styles["Sec"]))
    story.append(
        Paragraph(
            "All four solvers use the same board encoding and the same local consistency checks; they "
            "differ only in variable ordering and domain pruning. <b>Basic BT</b> assigns white cells "
            "in fixed board order. <b>BT+MRV</b> keeps that search but chooses which cell to assign "
            "next with MRV. <b>BT+FC</b> keeps chronological order but, after each assignment, prunes "
            "domains of still-open cells. <b>MRV+FC</b> combines both. Around the solvers we also "
            "built a Flask demo (load/edit boards, step through decisions, compare all four), a "
            "puzzle catalog including intentionally unsolvable demos, and a batch experiment runner "
            "that produces the metrics and figures in this report.",
            styles["BodyJust"],
        )
    )
    story.append(
        Paragraph(
            "<b>MRV (Minimum Remaining Values)</b> is the classical fail-first heuristic [1,4]: at "
            "each step, branch on the unassigned variable whose current domain is smallest, so "
            "contradictions tend to appear early. In our implementation we scan every open white "
            "cell, count how many values remain legal in its domain, and pick the cell with the "
            "smallest count. Ties are broken by degree (how many visibility/clue neighbours the "
            "cell participates in), then by a stable board index so runs stay reproducible.",
            styles["BodyJust"],
        )
    )
    story.append(
        Paragraph(
            "On Akari this detail matters. Every variable starts with domain {0,1}, so at the root "
            "MRV sees almost no difference between cells. Alone, it mostly becomes a degree-style "
            "reorder plus the cost of recomputing domain sizes - and that can <i>increase</i> nodes "
            "and runtime versus plain BT (see Table 1). Forward checking is what actually shrinks "
            "domains: after placing a bulb we remove value 1 from every cell it can see, and we "
            "force or forbid bulbs next to clues whose remaining quota matches the number of open "
            "neighbours. Once domains are no longer all size 2, MRV has a real signal. That is why "
            "we treat <b>MRV+FC</b> as the full configuration: FC creates the imbalance; MRV uses it.",
            styles["BodyJust"],
        )
    )

    # 2. Experimental design
    story.append(Paragraph("2. Experimental Design", styles["Sec"]))
    story.append(
        Paragraph(
            f"We evaluated all four solvers on <b>{summary['n_puzzles']}</b> valid Akari instances "
            f"({summary['n_runs']} solver runs in total). Instances span board sizes from 3x3 to 9x9 "
            "and difficulty labels easy / medium / hard. The catalog mixes handcrafted boards with "
            "generated boards derived from known-valid bulb placements (walls and clues are then "
            "sampled so that solvability is verified before inclusion). Every solver received identical "
            "instances on the same machine. A run counts as successful only if the returned bulb set "
            "independently satisfies illumination, non-attacking bulbs, and all clue constraints.",
            styles["BodyJust"],
        )
    )
    story.append(
        Paragraph(
            "Metrics (as planned in Deliverable 2): <b>runtime</b> (wall-clock milliseconds from search "
            "start to solution or failure), <b>search nodes</b> (attempted variable-value assignments), "
            "<b>backtracks</b> (returns after a contradiction), and <b>success rate</b>. Node and "
            "backtrack counters are instrumented identically across configurations so that heuristic "
            "overhead appears in runtime rather than in distorted node definitions.",
            styles["BodyJust"],
        )
    )

    # Summary table
    story.append(Paragraph("3. Aggregate Results", styles["Sec"]))
    header = ["Configuration", "Success %", "Median ms", "Median nodes", "Median backtracks"]
    table_data = [header]
    order = ["bt", "mrv", "fc", "mrv_fc"]
    short = {
        "bt": "Basic BT",
        "mrv": "BT + MRV",
        "fc": "BT + FC",
        "mrv_fc": "MRV + FC",
    }
    for m in order:
        s = methods[m]
        table_data.append(
            [
                short[m],
                f"{s['success_rate']:.1f}",
                fmt(s["median_runtime_ms"], 2),
                fmt(s["median_nodes"], 0),
                fmt(s["median_backtracks"], 0),
            ]
        )

    table = Table(table_data, colWidths=[1.5 * inch, 1.0 * inch, 1.1 * inch, 1.2 * inch, 1.4 * inch])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), TEAL),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Times-Roman"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (1, 0), (-1, -1), "CENTER"),
                ("ALIGN", (0, 0), (0, -1), "LEFT"),
                ("GRID", (0, 0), (-1, -1), 0.4, LINE),
                ("BACKGROUND", (0, 1), (-1, -1), PAPER),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [PAPER, colors.white]),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(table)
    story.append(
        Paragraph(
            "Table 1. Overall catalog summary (same idea as the app’s “Overall” table). "
            "Success % uses every run for that solver. Median ms / nodes / backtracks use "
            "successful runs only.",
            styles["FigCap"],
        )
    )
    story.append(
        Paragraph(
            "<b>What Table 1 stands for.</b> It is one blended Overall summary: it pools "
            f"<b>easy + medium + hard</b> boards together ({n_easy} easy, {n_med} medium, "
            f"{n_hard} hard -> {summary['n_puzzles']} solvable puzzles) and also pools every "
            "board size from 3x3 up to 9x9. It is <i>not</i> a single puzzle type or difficulty "
            "class. The same blended view appears in the interactive demo after a full-catalog "
            "benchmark.",
            styles["BodyJust"],
        )
    )
    story.append(
        Paragraph(
            "<b>Why these Overall numbers look skewed.</b> Most of the catalog is easy or medium, "
            "so the <i>median</i> sits near the cheap boards and Overall can look “easy” even when "
            "hard / large instances are expensive. A few hard outliers can blow up the "
            "<i>average</i> (MRV-alone is the clearest case: its average nodes are far above its "
            "median) while barely moving the median. Mixing tiny grids with 8x8 / 9x9 boards has "
            "the same effect. So Table 1 is a headline, not a fair hardness comparison - read "
            "Tables 2-3, Figures 2-3, and Appendix B for where heuristics actually help.",
            styles["BodyJust"],
        )
    )

    # Figures row 1
    story.append(KeepTogether([
        fig(FIGS / "dashboard.png", width=6.2 * inch),
        Paragraph(
            "Figure 1. Dashboard overview: median runtime, nodes, backtracks, and success rate "
            "(same blended Overall catalog as Table 1).",
            styles["FigCap"],
        ),
    ]))

    story.append(KeepTogether([
        fig(FIGS / "runtime_by_difficulty.png", width=5.8 * inch),
        Paragraph(
            "Figure 2. Average runtime by difficulty. Harder boards amplify differences among configurations.",
            styles["FigCap"],
        ),
    ]))

    story.append(KeepTogether([
        fig(FIGS / "nodes_by_difficulty.png", width=5.8 * inch),
        Paragraph(
            "Figure 3. Average search nodes by difficulty. MRV and forward checking typically reduce exploration.",
            styles["FigCap"],
        ),
    ]))

    story.append(KeepTogether([
        fig(FIGS / "runtime_vs_nodes.png", width=5.8 * inch),
        Paragraph(
            "Figure 4. Runtime versus nodes for successful runs. Points toward the lower-left are preferable; "
            "configurations with heavier per-node work may sit rightward or upward even with fewer failures.",
            styles["FigCap"],
        ),
    ]))

    story.append(KeepTogether([
        fig(FIGS / "backtracks_by_size.png", width=5.8 * inch),
        Paragraph(
            "Figure 5. Average backtracks versus board size. Growth with size highlights where pruning pays off.",
            styles["FigCap"],
        ),
    ]))

    # Other tables (match the app panels)
    story.append(Paragraph("3.1 The Other Tables (Report + Demo App)", styles["Sec"]))
    story.append(
        Paragraph(
            "Besides Overall (Table 1), both this report and the web app show several related tables. "
            "They answer different questions; none of them replaces the others.",
            styles["BodyJust"],
        )
    )
    story.append(
        Paragraph(
            "<b>Single-board Comparison table</b> (side panel in the app, button "
            "<i>Compare all four on this board</i>). One puzzle only. Columns: <b>OK</b> (solved?), "
            "<b>ms</b>, <b>Nodes</b>, <b>Back</b> (backtracks). Useful in a live demo: same board, "
            "four configs, immediate side-by-side cost. It is <i>not</i> a catalog summary - if the "
            "board is tiny or unsolvable, the numbers only describe that one instance.",
            styles["BodyJust"],
        )
    )
    story.append(
        Paragraph(
            "<b>By difficulty</b> (app full-catalog panel; Table 2 / Figure 2-3 here). Rows are "
            "easy / medium / hard (and unsolvable in a live app benchmark). Cells are average "
            "nodes (or success % on unsolvable). This is the fair check against Overall skew: "
            "you see where FC and MRV+FC pull ahead as boards get harder.",
            styles["BodyJust"],
        )
    )

    # Nodes by difficulty table in main body
    diffs = sorted(
        by_diff.keys(),
        key=lambda d: {"easy": 0, "medium": 1, "hard": 2}.get(d, 3),
    )
    ndata = [["Difficulty"] + [short[m] for m in order]]
    for d in diffs:
        row = [d.title()]
        for m in order:
            row.append(fmt(by_diff[d][m]["avg_nodes"], 0))
        ndata.append(row)
    ntable = Table(ndata, colWidths=[1.1 * inch] + [1.15 * inch] * 4)
    ntable.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), TEAL),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Times-Roman"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (1, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.4, LINE),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [PAPER, colors.white]),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(ntable)
    story.append(
        Paragraph(
            "Table 2. Mean search nodes by difficulty (successful runs). Same idea as the app’s "
            "“By difficulty” table. Notice MRV-alone often exceeds Basic BT, while FC and MRV+FC "
            "cut nodes - especially on hard.",
            styles["FigCap"],
        )
    )

    story.append(
        Paragraph(
            "<b>By board size</b> (app full-catalog panel; Table 3 / Figure 5 here). Rows are "
            "grid sizes (3x3 ... 9x9); cells are average nodes (or backtracks in Figure 5). This "
            "shows scaling: larger white-cell sets grow the search tree. A method that looks fine "
            "on 4x4 can look expensive on 8x8 / 9x9.",
            styles["BodyJust"],
        )
    )

    by_size = summary.get("by_size", {})
    sizes = sorted(
        by_size.keys(),
        key=lambda s: int(s.split("x")[0]) * int(s.split("x")[1]),
    )
    sdata = [["Size"] + [short[m] for m in order]]
    for sz in sizes:
        row = [sz]
        for m in order:
            row.append(fmt(by_size[sz][m]["avg_nodes"], 0))
        sdata.append(row)
    stable = Table(sdata, colWidths=[0.9 * inch] + [1.2 * inch] * 4)
    stable.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), TEAL),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Times-Roman"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("ALIGN", (1, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.4, LINE),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [PAPER, colors.white]),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(stable)
    story.append(
        Paragraph(
            "Table 3. Mean search nodes by board size (successful runs). Companion to the app’s "
            "“By board size” table and to Figure 5 (backtracks vs size).",
            styles["FigCap"],
        )
    )

    story.append(
        Paragraph(
            "<b>Runtime vs nodes scatter (Figure 4).</b> Each point is a successful run. Lower-left "
            "is better (few nodes, little time). Heuristics that do more work per decision can sit "
            "higher in time even with a smaller tree - that is the runtime vs search-effort trade-off "
            "we want students to notice in the demo.",
            styles["BodyJust"],
        )
    )
    story.append(
        Paragraph(
            "<b>Live-metric strip</b> (Runtime / Nodes / Backtracks / Status under the app controls). "
            "Updates after Solve, Compare, or step playback for the current board - a per-run readout, "
            "not a catalog aggregate.",
            styles["BodyJust"],
        )
    )

    # Analysis
    story.append(Paragraph("4. Analysis and Discussion", styles["Sec"]))

    # Dynamic narrative bits from summary
    best_nodes = min(order, key=lambda m: methods[m]["median_nodes"] or 1e18)
    best_time = min(order, key=lambda m: methods[m]["median_runtime_ms"] or 1e18)
    story.append(
        Paragraph(
            f"Across the catalog, <b>{short[best_nodes]}</b> achieved the lowest median node count "
            f"({fmt(methods[best_nodes]['median_nodes'], 0)}), while <b>{short[best_time]}</b> "
            f"recorded the lowest median runtime ({fmt(methods[best_time]['median_runtime_ms'], 2)} ms). "
            "These winners need not coincide: inference spends extra work per decision to avoid doomed "
            "subtrees. On many small boards the overhead can dominate, so basic backtracking is often "
            "competitive on wall-clock time even when it expands a larger tree.",
            styles["BodyJust"],
        )
    )
    story.append(
        Paragraph(
            "An informative finding for this encoding is that <b>MRV alone is not always helpful</b>. "
            f"Table 1 shows BT median nodes at {fmt(methods['bt']['median_nodes'], 0)} versus "
            f"MRV-alone at {fmt(methods['mrv']['median_nodes'], 0)} - worse, not better - because "
            "every variable begins with domain {0,1} and MRV has little signal until domains shrink. "
            "With only binary domains and a degree-style tie-break, MRV can explore more nodes than "
            "chronological BT and pay extra runtime for domain-size bookkeeping. Forward checking is "
            "the ingredient that actually shrinks domains-removing bulbs from cells seen by a new "
            "lamp, and forcing/forbidding values when a clue’s remaining quota matches the number of "
            "open adjacent cells. Once FC is present, MRV becomes meaningful: <b>MRV+FC</b> attains "
            f"the fewest median nodes ({fmt(methods['mrv_fc']['median_nodes'], 0)}) and fewest median "
            "backtracks in Table 1, matching the classical advice that inference plus informed "
            "ordering beats blind search-especially on harder boards (Figures 2-3) where pruning "
            "compounds. In demos we therefore use MRV+FC as the default “full” solver and "
            "Prepare-steps to show rejects, domain pruning, and unsolvable cases.",
            styles["BodyJust"],
        )
    )
    story.append(
        Paragraph(
            "As difficulty and board size increase, absolute node counts and backtracks rise for all "
            "methods, but the gap between BT and the inferred/heuristic variants widens. This is "
            "expected: larger white-cell sets enlarge the assignment tree, so early pruning compounds. "
            "Success rates are high when instances are pre-filtered for solvability; remaining failures "
            "are attributable to search/time limits on the largest boards rather than incorrect modeling.",
            styles["BodyJust"],
        )
    )

    story.append(Paragraph("4.1 Interesting Findings", styles["Sec"]))
    story.append(
        Paragraph(
            f"<b>1. Fastest ≠ fewest nodes.</b> In Table 1, {short[best_time]} wins median runtime "
            f"({fmt(methods[best_time]['median_runtime_ms'], 2)} ms) while {short[best_nodes]} wins "
            f"median nodes ({fmt(methods[best_nodes]['median_nodes'], 0)}). Inference has a per-node "
            "cost; on easy boards that cost can erase the tree-size win.",
            styles["BodyJust"],
        )
    )
    story.append(
        Paragraph(
            "<b>2. MRV without FC can hurt.</b> On binary Akari domains, MRV-alone often explores "
            "more than chronological BT (Tables 1-3). The heuristic only “wakes up” after FC "
            "shrinks domains - a concrete classroom example that heuristics need the right context.",
            styles["BodyJust"],
        )
    )
    story.append(
        Paragraph(
            "<b>3. Hard boards amplify differences.</b> Table 2 / Figures 2-3 show small gaps on "
            "easy instances and much larger gaps on hard ones. Overall medians hide that story; "
            "difficulty and size tables reveal it.",
            styles["BodyJust"],
        )
    )
    story.append(
        Paragraph(
            "<b>4. Unsolvable demos are still useful.</b> Our catalog includes boards that cannot "
            "be solved (clue overflow, forced visibility conflicts, overconstrained layouts). Every "
            "correct solver should return failure. In the app, Prepare-steps walks through rejects "
            "and exhausted search so “no solution” is visible, not just a boolean.",
            styles["BodyJust"],
        )
    )
    story.append(
        Paragraph(
            "<b>5. Structural failures vs search failure.</b> Some illegal boards fail before search "
            "(e.g. a clue larger than its number of white neighbours). The app reports that "
            "immediately; others need full search to prove unsatisfiability. Both cases support "
            "the CSP story: modeling + search.",
            styles["BodyJust"],
        )
    )

    story.append(Paragraph("5. Interactive Application", styles["Sec"]))
    story.append(
        Paragraph(
            "Deliverable 3 is a browser UI on top of the same solvers used in the experiments. "
            "Locally: <font face='Courier'>./setup.sh</font> then <font face='Courier'>./run_app.sh</font> "
            "-> http://127.0.0.1:5050. Deployed demo: "
            "<font face='Courier'>https://akari-csp-project.vercel.app</font>.",
            styles["BodyJust"],
        )
    )
    story.append(
        Paragraph(
            "<b>Board + editing.</b> Load any catalog puzzle (solvable first; UNSOLVABLE tagged at "
            "the end), or start a blank grid and paint white / wall / clue cells. Validate checks "
            "obvious structural problems before you run search.",
            styles["BodyJust"],
        )
    )
    story.append(
        Paragraph(
            "<b>Solve and step-through.</b> Choose BT / MRV / FC / MRV+FC, hit Solve for a full run, "
            "or Prepare steps + Step / Auto-play to watch assignments, rejects, forward-check "
            "pruning, and backtracks. The step log and board highlights are meant for demos: you "
            "can narrate why a value was refused or why the search died.",
            styles["BodyJust"],
        )
    )
    story.append(
        Paragraph(
            "<b>Compare vs Benchmark.</b> <i>Compare all four on this board</i> fills the side "
            "Comparison table for one instance. <i>Benchmark all puzzles + conclusions</i> runs the "
            "whole catalog and fills Overall / By difficulty / By board size plus short auto "
            "conclusions and the chart thumbnails - the same views Tables 1-3 and Figures 1-3 "
            "explain in this PDF.",
            styles["BodyJust"],
        )
    )
    story.append(
        Paragraph(
            "The app and the report therefore share one story: identical CSP model, identical "
            "metrics, live visualization for teaching, batch numbers for the write-up.",
            styles["BodyJust"],
        )
    )

    story.append(Paragraph("6. Limitations", styles["Sec"]))
    story.append(
        Paragraph(
            "Illumination is a global constraint: unlike pure pairwise visibility or local clue counts, "
            "it is most naturally checked on complete assignments (or via specialized propagation we "
            "did not fully encode). Consequently, solvers may explore complete bulb placements that "
            "still leave a cell dark, inflating backtracks relative to a propagator that maintained "
            "an explicit “must-be-lit” invariant. We also did not implement full arc consistency (AC-3) "
            "or MAC; those remain natural extensions. Finally, generated instances, while verified, "
            "may differ in structure from human-authored magazine puzzles, so absolute runtimes should "
            "be read comparatively rather than as claims about commercial Akari difficulty ratings.",
            styles["BodyJust"],
        )
    )

    story.append(Paragraph("7. Conclusions", styles["Sec"]))
    story.append(
        Paragraph(
            "Akari is an effective CSP testbed for comparing backtracking enhancements taught in "
            "CS246. On ≥30 instances of varying size and difficulty, forward checking reduces search "
            "effort, and MRV helps once domains shrink (MRV+FC). Overall Table 1 is a blended median "
            "and can look skewed toward easy boards - difficulty and size tables (and the matching "
            "app panels) are the fairer read. Runtime vs nodes reminds us that the best tree is not "
            "always the fastest clock time. The interactive application makes those trade-offs "
            "demonstrable live, including unsolvable cases.",
            styles["BodyJust"],
        )
    )

    story.append(Paragraph("References", styles["Sec"]))
    story.append(
        Paragraph(
            "[1] S. Russell and P. Norvig, <i>Artificial Intelligence: A Modern Approach</i>, 4th ed., "
            "Pearson, 2020, Chapter 5 (Constraint Satisfaction Problems).",
            styles["BodyJust"],
        )
    )
    story.append(
        Paragraph(
            "[2] B. McPhail, “Light Up is NP-complete,” Feb. 28, 2005. "
            "http://mountainvistasoft.com/docs/lightup-is-np-complete.pdf",
            styles["BodyJust"],
        )
    )
    story.append(
        Paragraph(
            "[3] B. Pulles, “Analysis of Akari,” Bachelor’s thesis, Radboud University, "
            "Nijmegen, Netherlands, Jan. 9, 2021.",
            styles["BodyJust"],
        )
    )
    story.append(
        Paragraph(
            "[4] R. M. Haralick and G. L. Elliott, “Increasing tree search efficiency for "
            "constraint satisfaction problems,” <i>Artificial Intelligence</i>, vol. 14, no. 3, "
            "pp. 263-313, 1980.",
            styles["BodyJust"],
        )
    )
    story.append(
        Paragraph(
            "[5] D. L. Poole and A. K. Mackworth, <i>Artificial Intelligence: Foundations of "
            "Computational Agents</i>, 2nd ed., Cambridge University Press, 2017, Chapter 4.",
            styles["BodyJust"],
        )
    )
    story.append(
        Paragraph(
            "[6] Nikoli Co., Ltd., “Light Up / Akari” puzzle rules; see also "
            "https://www.puzzle-light-up.com/ for representative instances.",
            styles["BodyJust"],
        )
    )

    # Appendix
    story.append(Paragraph("Appendix A. Reproducibility", styles["Sec"]))
    story.append(
        Paragraph(
            "Repository: <font face='Courier'>https://github.com/GorArutiunian/akari-csp-project</font>. "
            "Setup: <font face='Courier'>./setup.sh</font>. "
            "Demo: <font face='Courier'>./run_app.sh</font> -> http://127.0.0.1:5050 "
            "(or https://akari-csp-project.vercel.app). "
            "Experiments: <font face='Courier'>python experiments/run_experiments.py</font>. "
            "This PDF: <font face='Courier'>python report/generate_report.py</font>. "
            "Puzzles in <font face='Courier'>puzzles/</font>; metrics in <font face='Courier'>results/</font>.",
            styles["BodyJust"],
        )
    )

    story.append(Paragraph("Appendix B. Difficulty Breakdown (average runtime ms)", styles["Sec"]))
    dheader = ["Difficulty"] + [short[m] for m in order]
    ddata = [dheader]
    for d in diffs:
        row = [d.title()]
        for m in order:
            row.append(fmt(by_diff[d][m]["avg_runtime_ms"], 2))
        ddata.append(row)
    dtable = Table(ddata, colWidths=[1.1 * inch] + [1.15 * inch] * 4)
    dtable.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), TEAL),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Times-Roman"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (1, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.4, LINE),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [PAPER, colors.white]),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(dtable)
    story.append(
        Paragraph(
            "Table 4. Mean runtime (ms) by difficulty for successful runs. Companion to Table 2 "
            "(nodes by difficulty): Overall medians are pulled toward easy boards; these rows show "
            "how wall-clock cost grows from easy -> medium -> hard.",
            styles["FigCap"],
        )
    )

    doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer)
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
