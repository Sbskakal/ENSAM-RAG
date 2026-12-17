"""Render RAG evaluation results as an HTML visual report and a PDF.

The report functions consume the JSON written by ``evaluation/run_deepeval.py``.

Usage (from the project root):
    python evaluation/rag_report.py evaluation/results/rag_deepeval_results.json
    python evaluation/rag_report.py results.json --html report.html --pdf report.pdf
"""

from __future__ import annotations

import argparse
import html
import json
import textwrap
from pathlib import Path
from typing import Any

OVERALL_METRICS = [
    ("overall_accuracy", "Overall accuracy"),
    ("retrieval_hit_at_k", "Retrieval hit@k"),
    ("retrieval_recall_at_k", "Retrieval recall@k"),
    ("retrieval_mrr", "Retrieval MRR"),
    ("retrieval_top1_hit", "Top-1 retrieval hit"),
    ("graded_relevant_hit", "Jev-graded relevant hit"),
    ("citation_hit", "Citation hit"),
    ("abstention_accuracy", "Abstention accuracy"),
    ("embedding_answer_similarity", "Embedding answer similarity"),
    ("faithfulness", "Faithfulness"),
    ("contextual_precision", "Contextual precision"),
    ("contextual_recall", "Contextual recall"),
    ("correctness", "Correctness (G-Eval)"),
]

CASE_METRICS = [
    ("correctness", "Correctness"),
    ("faithfulness", "Faithfulness"),
    ("contextual_precision", "Ctx precision"),
    ("contextual_recall", "Ctx recall"),
    ("answer_relevancy", "Answer relevancy"),
    ("contextual_relevancy", "Ctx relevancy"),
]


def _get_overall_value(overall: dict, key: str) -> float | None:
    if key in overall:
        return overall.get(key)
    deep_eval = overall.get("deep_eval") or {}
    return (deep_eval.get(key) or {}).get("mean_score")


def _fmt_num(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (int, float)):
        return f"{value:.2f}"
    return str(value)


def _fmt_pct(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "100%" if value else "0%"
    if isinstance(value, (int, float)):
        return f"{value * 100:.1f}%"
    return str(value)


def _metric_color(value: float | None) -> str:
    if value is None:
        return "#94a3b8"
    if value >= 0.85:
        return "#059669"
    if value >= 0.7:
        return "#d97706"
    return "#dc2626"


def _sup(value: Any) -> str:
    if value is None:
        return '<span class="na">—</span>'
    return f'<span class="num">{html.escape(str(value))}</span>'


def _score_cell(value: Any, threshold: float) -> str:
    if value is None:
        return '<td class="score na">—</td>'
    css = "good" if value >= threshold else ("warn" if value >= 0.5 else "bad")
    return f'<td class="score {css}">{value:.2f}</td>'


def _case_metric(case: dict, key: str) -> float | None:
    metric = (case.get("metrics") or {}).get(key) or {}
    score = metric.get("score")
    return score if isinstance(score, (int, float)) else None


def _case_metric_reason(case: dict, key: str) -> str:
    metric = (case.get("metrics") or {}).get(key) or {}
    return str(metric.get("reason") or metric.get("error") or "")


def build_html_report(payload: dict) -> str:
    summary = payload.get("summary") or {}
    overall = summary.get("overall") or {}
    cases = payload.get("cases") or []
    threshold = float(payload.get("threshold") or 0.7)

    overall_rows = []
    for key, label in OVERALL_METRICS:
        value = _get_overall_value(overall, key)
        if value is None:
            continue
        pct = max(0.0, min(1.0, float(value))) * 100
        color = _metric_color(float(value))
        overall_rows.append(
            f"""
            <div class="metric-row">
              <div class="metric-label">{html.escape(label)}</div>
              <div class="metric-track"><div class="metric-fill" style="width:{pct:.1f}%;background:{color}"></div></div>
              <div class="metric-value">{_fmt_pct(value)}</div>
            </div>"""
        )
    metric_bars = "\n".join(overall_rows)

    kpi_keys = [
        ("Overall accuracy", overall.get("overall_accuracy"), "accent"),
        ("Retrieval hit@k", overall.get("retrieval_hit_at_k"), "blue"),
        ("Retrieval recall@k", overall.get("retrieval_recall_at_k"), "blue"),
        ("Faithfulness", (overall.get("deep_eval") or {}).get("faithfulness", {}).get("mean_score"), "green"),
        ("Contextual precision", (overall.get("deep_eval") or {}).get("contextual_precision", {}).get("mean_score"), "violet"),
        ("Contextual recall", (overall.get("deep_eval") or {}).get("contextual_recall", {}).get("mean_score"), "violet"),
        ("Correctness", (overall.get("deep_eval") or {}).get("correctness", {}).get("mean_score"), "green"),
        ("Cases", overall.get("count"), "slate"),
    ]
    kpi_cards = []
    for label, value, tone in kpi_keys:
        display = (
            str(value)
            if isinstance(value, int) and label == "Cases"
            else _fmt_pct(value)
        )
        kpi_cards.append(
            f"""<div class="kpi {tone}">
              <div class="kpi-label">{html.escape(label)}</div>
              <div class="kpi-value">{html.escape(display)}</div>
            </div>"""
        )
    kpi_html = "\n".join(kpi_cards)

    category_rows = []
    for category, block in (summary.get("by_category") or {}).items():
        deep = block.get("deep_eval") or {}
        category_rows.append(
            f"""<tr>
              <td class="cat-name">{html.escape(category)}</td>
              <td>{block.get("count")}</td>
              <td>{_fmt_pct(block.get("overall_accuracy"))}</td>
              <td>{_fmt_pct(block.get("retrieval_hit_at_k"))}</td>
              <td>{_fmt_pct(block.get("retrieval_recall_at_k"))}</td>
              <td>{_fmt_num(block.get("retrieval_mrr"))}</td>
              <td>{_fmt_num((deep.get("faithfulness") or {}).get("mean_score"))}</td>
              <td>{_fmt_num((deep.get("contextual_precision") or {}).get("mean_score"))}</td>
              <td>{_fmt_num((deep.get("contextual_recall") or {}).get("mean_score"))}</td>
              <td>{_fmt_num((deep.get("correctness") or {}).get("mean_score"))}</td>
              <td>{_fmt_pct(block.get("abstention_accuracy"))}</td>
            </tr>"""
        )
    category_html = "\n".join(category_rows)

    case_rows = []
    for case in cases:
        passed = case.get("overall_pass")
        if case.get("error"):
            status = '<span class="badge bad">ERROR</span>'
        elif case.get("should_abstain"):
            status = (
                '<span class="badge good">ABSTAIN ✓</span>'
                if case.get("abstention_correct")
                else '<span class="badge bad">ABSTAIN ✗</span>'
            )
        elif passed:
            status = '<span class="badge good">PASS</span>'
        else:
            status = '<span class="badge bad">FAIL</span>'

        retrieval = case.get("retrieval") or {}
        metric_cells = "".join(
            _score_cell(_case_metric(case, key), threshold)
            for key, _ in CASE_METRICS[:4]
        )
        hit = retrieval.get("hit_at_k")
        recall = retrieval.get("recall_at_k")
        citation = retrieval.get("citation_hit")
        hit_html = (
            '<td class="score na">—</td>'
            if hit is None
            else f'<td class="score {"good" if hit else "bad"}">{"✓" if hit else "✗"}</td>'
        )
        recall_html = (
            '<td class="score na">—</td>'
            if recall is None
            else f'<td class="score {"good" if recall >= 0.75 else ("warn" if recall >= 0.5 else "bad")}">{recall:.2f}</td>'
        )
        citation_html = (
            '<td class="score na">—</td>'
            if citation is None
            else f'<td class="score {"good" if citation else "bad"}">{"✓" if citation else "✗"}</td>'
        )

        reasons = []
        for key, label in CASE_METRICS:
            reason = _case_metric_reason(case, key)
            score = _case_metric(case, key)
            if reason:
                reasons.append(
                    f"<p><strong>{html.escape(label)} ({_fmt_num(score)}):</strong> "
                    f"{html.escape(reason)}</p>"
                )
        reasons_html = "".join(reasons) or "<p>No metric details available.</p>"
        details = f"""
        <details class="case-details">
          <summary>Details</summary>
          <div class="detail-grid">
            <div><h4>Question</h4><p>{html.escape(str(case.get('input') or ''))}</p></div>
            <div><h4>Expected answer</h4><p>{html.escape(str(case.get('expected_output') or ''))}</p></div>
            <div><h4>Actual answer</h4><p class="pre">{html.escape(str(case.get('actual_output') or ''))}</p></div>
            <div><h4>Retrieval</h4>
              <p><strong>Expected IDs:</strong> {html.escape(', '.join(case.get('expected_source_ids') or []) or '—')}</p>
              <p><strong>Retrieved IDs:</strong> {html.escape(', '.join(case.get('retrieved_source_ids') or []) or '—')}</p>
              <p><strong>Relevant after Jev:</strong> {html.escape(', '.join(case.get('relevant_source_ids') or []) or '—')}</p>
              <p><strong>Cited ID:</strong> {html.escape(str(case.get('cited_source_id') or '—'))}</p>
              <p><strong>Route:</strong> {html.escape(str(case.get('route') or '—'))} · <strong>Sufficient:</strong> {html.escape(str(case.get('sufficient')))}</p>
            </div>
            <div class="full"><h4>Metric reasons</h4>{reasons_html}</div>
          </div>
        </details>"""

        case_rows.append(
            f"""<tr>
              <td class="case-id">{html.escape(str(case.get('id') or ''))}</td>
              <td class="cat-cell">{html.escape(str(case.get('category') or ''))}</td>
              <td>{status}</td>
              {metric_cells}
              {hit_html}
              {recall_html}
              {citation_html}
              <td class="detail-cell">{details}</td>
            </tr>"""
        )
    cases_html = "\n".join(case_rows)

    evaluated_at = html.escape(str(payload.get("evaluated_at") or ""))
    dataset = html.escape(str(payload.get("dataset_name") or payload.get("dataset") or ""))
    pipeline = html.escape(str(payload.get("pipeline_mode") or ""))
    judge = html.escape(str(payload.get("judge_model") or ""))
    embeddings = html.escape(
        f"{payload.get('embedding_provider', '')}/{payload.get('embedding_model', '')}"
    )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>RAG Evaluation Report — {dataset}</title>
<style>
  :root {{
    --bg: #f8fafc; --card: #ffffff; --ink: #0f172a; --muted: #64748b;
    --line: #e2e8f0; --indigo: #4f46e5; --green: #059669; --amber: #d97706; --red: #dc2626;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: var(--bg); color: var(--ink);
    font-family: Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif;
    font-size: 13px; line-height: 1.5; }}
  .page {{ max-width: 1280px; margin: 0 auto; padding: 28px 24px 48px; }}
  header {{ background: linear-gradient(135deg, #1e1b4b, #4f46e5); color: white;
    border-radius: 16px; padding: 26px 28px; margin-bottom: 20px;
    box-shadow: 0 10px 30px rgba(49, 46, 129, 0.25); }}
  header h1 {{ margin: 0 0 6px; font-size: 24px; letter-spacing: -0.02em; }}
  header p {{ margin: 0; color: #c7d2fe; font-size: 12px; }}
  .chips {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 14px; }}
  .chip {{ background: rgba(255,255,255,.14); border: 1px solid rgba(255,255,255,.2);
    border-radius: 999px; padding: 4px 10px; font-size: 11px; }}
  h2 {{ font-size: 15px; margin: 24px 0 12px; color: #1e293b; }}
  .card {{ background: var(--card); border: 1px solid var(--line); border-radius: 14px;
    padding: 18px; box-shadow: 0 1px 2px rgba(15,23,42,.04); }}
  .kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }}
  .kpi {{ background: white; border: 1px solid var(--line); border-radius: 12px; padding: 12px 14px; }}
  .kpi-label {{ font-size: 10px; text-transform: uppercase; letter-spacing: .06em; color: var(--muted); }}
  .kpi-value {{ font-size: 22px; font-weight: 800; margin-top: 2px; color: var(--ink); }}
  .kpi.accent {{ border-top: 3px solid var(--indigo); }}
  .kpi.blue {{ border-top: 3px solid #2563eb; }}
  .kpi.green {{ border-top: 3px solid var(--green); }}
  .kpi.violet {{ border-top: 3px solid #7c3aed; }}
  .kpi.slate {{ border-top: 3px solid #64748b; }}
  .metric-row {{ display: grid; grid-template-columns: 220px 1fr 70px; gap: 12px;
    align-items: center; padding: 5px 0; }}
  .metric-label {{ color: #334155; font-size: 12px; }}
  .metric-track {{ background: #eef2f7; height: 12px; border-radius: 999px; overflow: hidden; }}
  .metric-fill {{ height: 100%; border-radius: 999px; }}
  .metric-value {{ text-align: right; font-weight: 700; font-size: 12px; color: #334155; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 11.5px; }}
  th {{ text-align: left; font-size: 10px; text-transform: uppercase; letter-spacing: .05em;
    color: var(--muted); padding: 8px 7px; border-bottom: 1px solid var(--line); white-space: nowrap; }}
  td {{ padding: 8px 7px; border-bottom: 1px solid #f1f5f9; vertical-align: top; }}
  tr:hover td {{ background: #fafbff; }}
  .cat-name {{ font-weight: 600; }}
  .score {{ font-weight: 700; text-align: center; }}
  .score.good {{ color: var(--green); }}
  .score.warn {{ color: var(--amber); }}
  .score.bad {{ color: var(--red); }}
  .score.na, .na {{ color: #94a3b8; }}
  .badge {{ display: inline-block; border-radius: 999px; padding: 2px 7px; font-size: 10px;
    font-weight: 700; white-space: nowrap; }}
  .badge.good {{ background: #ecfdf5; color: #047857; }}
  .badge.bad {{ background: #fef2f2; color: #b91c1c; }}
  .case-id {{ font-weight: 600; white-space: nowrap; }}
  .cat-cell {{ color: #475569; max-width: 150px; }}
  .detail-cell {{ min-width: 90px; }}
  details summary {{ cursor: pointer; color: var(--indigo); font-weight: 600; font-size: 11px; }}
  .case-details {{ margin-top: 2px; }}
  .detail-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 10px;
    min-width: 640px; background: #f8fafc; border: 1px solid var(--line); border-radius: 10px; padding: 12px; }}
  .detail-grid h4 {{ margin: 0 0 4px; font-size: 10px; text-transform: uppercase;
    letter-spacing: .05em; color: var(--muted); }}
  .detail-grid p {{ margin: 0 0 6px; font-size: 11px; color: #334155; }}
  .detail-grid .full {{ grid-column: 1 / -1; }}
  .pre {{ white-space: pre-wrap; }}
  .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
  .note {{ font-size: 11px; color: var(--muted); }}
  footer {{ margin-top: 24px; color: var(--muted); font-size: 10px; text-align: center; }}
  @media (max-width: 900px) {{
    .kpis {{ grid-template-columns: repeat(2, 1fr); }}
    .two-col {{ grid-template-columns: 1fr; }}
    .metric-row {{ grid-template-columns: 150px 1fr 56px; }}
  }}
  @media print {{
    body {{ background: white; }}
    .page {{ max-width: none; padding: 0; }}
    header {{ box-shadow: none; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
    .card, .kpi {{ break-inside: avoid; }}
  }}
</style>
</head>
<body>
<div class="page">
  <header>
    <h1>RAG Evaluation Report</h1>
    <p>{dataset} · evaluated {evaluated_at}</p>
    <div class="chips">
      <span class="chip">Pipeline: {pipeline}</span>
      <span class="chip">Judge: {judge}</span>
      <span class="chip">Embeddings: {embeddings}</span>
      <span class="chip">top_k = {payload.get('top_k')}</span>
      <span class="chip">threshold = {payload.get('threshold')}</span>
      <span class="chip">{overall.get('count', 0)} cases</span>
    </div>
  </header>

  <h2>Key metrics</h2>
  <div class="kpis">
    {kpi_html}
  </div>

  <h2>Metric overview</h2>
  <div class="card">
    {metric_bars}
  </div>

  <h2>By category</h2>
  <div class="card" style="overflow-x:auto">
    <table>
      <thead>
        <tr>
          <th>Category</th><th>Cases</th><th>Accuracy</th><th>Hit@k</th><th>Recall@k</th>
          <th>MRR</th><th>Faithfulness</th><th>Ctx precision</th><th>Ctx recall</th>
          <th>Correctness</th><th>Abstention</th>
        </tr>
      </thead>
      <tbody>
        {category_html}
      </tbody>
    </table>
  </div>

  <h2>Case results</h2>
  <div class="card" style="overflow-x:auto">
    <table>
      <thead>
        <tr>
          <th>ID</th><th>Category</th><th>Status</th><th>Correctness</th>
          <th>Faithfulness</th><th>Ctx precision</th><th>Ctx recall</th>
          <th>Hit@k</th><th>Recall@k</th><th>Citation</th><th>Details</th>
        </tr>
      </thead>
      <tbody>
        {cases_html}
      </tbody>
    </table>
  </div>

  <footer>
    Generated from {html.escape(str(payload.get('dataset') or ''))} · elapsed {payload.get('elapsed_seconds', '—')}s<br>
    Metrics: DeepEval LLM-as-a-judge (correctness, faithfulness, contextual precision/recall) · deterministic chunk-ID retrieval metrics · configured embedding similarity
  </footer>
</div>
</body>
</html>
"""


# --------------------------------------------------------------------------- #
# PDF report (matplotlib, no extra dependencies)
# --------------------------------------------------------------------------- #
def _wrap_lines(text: str, width: int = 130, max_lines: int | None = None) -> list[str]:
    lines: list[str] = []
    for paragraph in str(text or "").splitlines():
        if not paragraph.strip():
            lines.append("")
            continue
        lines.extend(textwrap.wrap(paragraph, width=width) or [""])
    if max_lines is not None and len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1][: max(0, width - 3)] + "..."
    return lines


def build_pdf_report(payload: dict, output_path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    summary = payload.get("summary") or {}
    overall = summary.get("overall") or {}
    cases = payload.get("cases") or []

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with PdfPages(output_path) as pdf:
        # ---------------- Page 1: summary + metric bar chart -------------
        fig = plt.figure(figsize=(11.69, 8.27))
        fig.patch.set_facecolor("white")
        fig.text(0.05, 0.94, "RAG Evaluation Report", fontsize=24, weight="bold", color="#1e1b4b")
        fig.text(
            0.05, 0.905,
            f"{payload.get('dataset_name') or payload.get('dataset') or ''}  ·  "
            f"{payload.get('evaluated_at') or ''}",
            fontsize=10, color="#475569",
        )
        meta = (
            f"Pipeline: {payload.get('pipeline_mode', '')}\n"
            f"Judge: {payload.get('judge_model', '')}   |   "
            f"Embeddings: {payload.get('embedding_provider', '')}/{payload.get('embedding_model', '')}\n"
            f"top_k = {payload.get('top_k')}   |   threshold = {payload.get('threshold')}   |   "
            f"{overall.get('count', len(cases))} cases"
        )
        fig.text(0.05, 0.845, meta, fontsize=9, color="#334155", va="top", linespacing=1.5)

        # KPI strip
        kpi_items = [
            ("Overall accuracy", overall.get("overall_accuracy")),
            ("Retrieval hit@k", overall.get("retrieval_hit_at_k")),
            ("Retrieval recall@k", overall.get("retrieval_recall_at_k")),
            (
                "Faithfulness",
                (overall.get("deep_eval") or {}).get("faithfulness", {}).get("mean_score"),
            ),
            (
                "Correctness",
                (overall.get("deep_eval") or {}).get("correctness", {}).get("mean_score"),
            ),
        ]
        for idx, (label, value) in enumerate(kpi_items):
            x = 0.05 + idx * 0.185
            fig.patches.append(
                plt.Rectangle(
                    (x, 0.69), 0.165, 0.095,
                    transform=fig.transFigure, facecolor="#f8fafc",
                    edgecolor="#c7d2fe", linewidth=1.2,
                )
            )
            fig.text(x + 0.012, 0.755, label, fontsize=8, color="#64748b")
            fig.text(
                x + 0.012, 0.71,
                _fmt_pct(value) if value is not None else "—",
                fontsize=17, weight="bold", color=_metric_color(value),
            )

        # Horizontal bar chart for all scalar metrics
        metrics = []
        for key, label in OVERALL_METRICS:
            value = _get_overall_value(overall, key)
            if isinstance(value, (int, float)):
                metrics.append((label, float(value)))
        ax = fig.add_axes([0.30, 0.12, 0.64, 0.50])
        labels = [item[0] for item in metrics][::-1]
        values = [item[1] for item in metrics][::-1]
        colors = [_metric_color(v) for v in values]
        bars = ax.barh(labels, values, color=colors, height=0.62)
        ax.set_xlim(0, 1.05)
        ax.set_facecolor("white")
        ax.grid(axis="x", color="#e2e8f0", linewidth=0.6)
        ax.set_axisbelow(True)
        for spine in ("top", "right", "left"):
            ax.spines[spine].set_visible(False)
        ax.tick_params(axis="y", labelsize=8.5, length=0)
        ax.tick_params(axis="x", labelsize=8)
        for bar, value in zip(bars, values):
            ax.text(
                min(value + 0.012, 1.0), bar.get_y() + bar.get_height() / 2,
                f"{value * 100:.1f}%", va="center", fontsize=8, color="#334155",
            )
        ax.set_title("Overall metrics (0–1)", fontsize=11, color="#1e293b", loc="left", pad=10)
        fig.text(
            0.05, 0.04,
            "Bars show pass rate / mean score. Green ≥ 0.85, amber ≥ 0.70, red below.",
            fontsize=8, color="#64748b",
        )
        pdf.savefig(fig, bbox_inches="tight")
        plt.close(fig)

        # ---------------- Page 2: category breakdown ---------------------
        by_category = summary.get("by_category") or {}
        fig = plt.figure(figsize=(11.69, 8.27))
        fig.patch.set_facecolor("white")
        fig.text(0.05, 0.94, "Category breakdown", fontsize=20, weight="bold", color="#1e1b4b")

        headers = [
            "Category", "N", "Accuracy", "Hit@k", "Recall@k", "MRR",
            "Faithful", "Ctx Prec", "Ctx Rec", "Correct", "Abstain",
        ]
        rows = []
        for category, block in by_category.items():
            deep = block.get("deep_eval") or {}
            rows.append([
                category,
                str(block.get("count", "")),
                _fmt_pct(block.get("overall_accuracy")),
                _fmt_pct(block.get("retrieval_hit_at_k")),
                _fmt_pct(block.get("retrieval_recall_at_k")),
                _fmt_num(block.get("retrieval_mrr")),
                _fmt_num((deep.get("faithfulness") or {}).get("mean_score")),
                _fmt_num((deep.get("contextual_precision") or {}).get("mean_score")),
                _fmt_num((deep.get("contextual_recall") or {}).get("mean_score")),
                _fmt_num((deep.get("correctness") or {}).get("mean_score")),
                _fmt_pct(block.get("abstention_accuracy")),
            ])

        ax_table = fig.add_axes([0.05, 0.50, 0.90, 0.38])
        ax_table.axis("off")
        if rows:
            table = ax_table.table(
                cellText=rows,
                colLabels=headers,
                loc="center",
                cellLoc="left",
                colLoc="left",
            )
            table.auto_set_font_size(False)
            table.set_fontsize(8)
            table.scale(1, 1.55)
            for (r, c), cell in table.get_celld().items():
                cell.set_edgecolor("#e2e8f0")
                cell.set_linewidth(0.6)
                if r == 0:
                    cell.set_facecolor("#eef2ff")
                    cell.set_text_props(weight="bold", color="#1e1b4b")
                elif r % 2 == 0:
                    cell.set_facecolor("#f8fafc")
                else:
                    cell.set_facecolor("white")
        else:
            fig.text(0.05, 0.65, "No category data.", fontsize=11, color="#64748b")

        # Grouped category chart
        chart_categories = [
            (cat, block) for cat, block in by_category.items()
        ]
        labels = [cat for cat, _ in chart_categories]
        series = [
            ("Accuracy", "overall_accuracy", "#4f46e5"),
            ("Hit@k", "retrieval_hit_at_k", "#2563eb"),
            ("Correctness", None, "#059669"),
            ("Faithfulness", None, "#7c3aed"),
        ]
        ax = fig.add_axes([0.08, 0.10, 0.86, 0.32])
        if labels and len(labels) <= 8:
            import numpy as np

            n_series = len(series)
            width = 0.8 / n_series
            positions = np.arange(len(labels))
            for i, (label, key, color) in enumerate(series):
                vals = []
                for _, block in chart_categories:
                    if key:
                        value = block.get(key)
                    else:
                        deep = block.get("deep_eval") or {}
                        value = (
                            deep.get("correctness" if label == "Correctness" else "faithfulness")
                            or {}
                        ).get("mean_score")
                    vals.append(float(value) if isinstance(value, (int, float)) else 0.0)
                ax.bar(
                    positions + (i - (n_series - 1) / 2) * width,
                    vals, width, label=label, color=color,
                )
            ax.set_xticks(positions)
            ax.set_xticklabels(labels, fontsize=8)
            ax.set_ylim(0, 1.05)
            ax.set_ylabel("Score", fontsize=9)
            ax.grid(axis="y", color="#e2e8f0", linewidth=0.6)
            ax.set_axisbelow(True)
            for spine in ("top", "right"):
                ax.spines[spine].set_visible(False)
            ax.legend(ncol=4, fontsize=8, frameon=False, loc="upper center",
                      bbox_to_anchor=(0.5, 1.16))
        pdf.savefig(fig, bbox_inches="tight")
        plt.close(fig)

        # ---------------- Cases overview table ---------------------------
        headers_cases = [
            "ID", "Category", "Result", "Correct", "Faithful",
            "Ctx Prec", "Ctx Rec", "Hit@k", "Recall@k", "Cite", "Route", "Time",
        ]
        case_rows = []
        for case in cases:
            if case.get("error"):
                result = "ERROR"
            elif case.get("should_abstain"):
                result = "ABSTAIN OK" if case.get("abstention_correct") else "ABSTAIN FAIL"
            else:
                result = "PASS" if case.get("overall_pass") else "FAIL"
            retrieval = case.get("retrieval") or {}
            case_rows.append([
                str(case.get("id") or ""),
                str(case.get("category") or ""),
                result,
                _fmt_num(_case_metric(case, "correctness")),
                _fmt_num(_case_metric(case, "faithfulness")),
                _fmt_num(_case_metric(case, "contextual_precision")),
                _fmt_num(_case_metric(case, "contextual_recall")),
                _fmt_pct(retrieval.get("hit_at_k")),
                _fmt_num(retrieval.get("recall_at_k")),
                _fmt_pct(retrieval.get("citation_hit")),
                str(case.get("route") or "—"),
                f"{case.get('elapsed_seconds', '—')}s",
            ])

        chunk_size = 24
        for start in range(0, max(1, len(case_rows)), chunk_size):
            fig = plt.figure(figsize=(11.69, 8.27))
            fig.patch.set_facecolor("white")
            page_no = start // chunk_size + 1
            fig.text(
                0.05, 0.94,
                f"Case results ({page_no})",
                fontsize=18, weight="bold", color="#1e1b4b",
            )
            ax_table = fig.add_axes([0.03, 0.08, 0.94, 0.80])
            ax_table.axis("off")
            rows_page = case_rows[start : start + chunk_size]
            if rows_page:
                table = ax_table.table(
                    cellText=rows_page,
                    colLabels=headers_cases,
                    loc="center",
                    cellLoc="left",
                    colLoc="left",
                )
                table.auto_set_font_size(False)
                table.set_fontsize(7.5)
                table.scale(1, 1.35)
                for (r, c), cell in table.get_celld().items():
                    cell.set_edgecolor("#e2e8f0")
                    cell.set_linewidth(0.5)
                    if r == 0:
                        cell.set_facecolor("#eef2ff")
                        cell.set_text_props(weight="bold", color="#1e1b4b")
                    elif r % 2 == 0:
                        cell.set_facecolor("#f8fafc")
                    else:
                        cell.set_facecolor("white")
            pdf.savefig(fig, bbox_inches="tight")
            plt.close(fig)

        # ---------------- Failure detail pages ----------------------------
        failures = [
            case
            for case in cases
            if case.get("error") or not case.get("overall_pass")
        ]
        for case in failures:
            fig = plt.figure(figsize=(11.69, 8.27))
            fig.patch.set_facecolor("white")
            fig.text(
                0.05, 0.94,
                f"Failure detail: {case.get('id')}  ·  {case.get('category')}",
                fontsize=17, weight="bold", color="#b91c1c",
            )
            y = 0.89
            sections = [
                ("Question", str(case.get("input") or "")),
                ("Expected answer", str(case.get("expected_output") or "")),
                ("Actual answer", str(case.get("actual_output") or "")),
            ]
            for title, text in sections:
                if y < 0.12:
                    break
                fig.text(0.05, y, title.upper(), fontsize=8, weight="bold", color="#64748b")
                y -= 0.025
                lines = _wrap_lines(text, width=138, max_lines=6)
                for line in lines:
                    if y < 0.08:
                        break
                    fig.text(0.05, y, line, fontsize=8.5, color="#1e293b")
                    y -= 0.022
                y -= 0.02

            if y >= 0.20:
                retrieval = case.get("retrieval") or {}
                retr_text = (
                    f"Expected IDs: {', '.join(case.get('expected_source_ids') or []) or '—'}\n"
                    f"Retrieved IDs: {', '.join(case.get('retrieved_source_ids') or []) or '—'}\n"
                    f"Relevant after Jev: {', '.join(case.get('relevant_source_ids') or []) or '—'}\n"
                    f"Cited ID: {case.get('cited_source_id') or '—'}   |   "
                    f"Sufficient: {case.get('sufficient')}   |   "
                    f"hit@k: {_fmt_pct(retrieval.get('hit_at_k'))}   |   "
                    f"recall@k: {_fmt_num(retrieval.get('recall_at_k'))}   |   "
                    f"citation hit: {_fmt_pct(retrieval.get('citation_hit'))}"
                )
                fig.text(0.05, y, "RETRIEVAL", fontsize=8, weight="bold", color="#64748b")
                y -= 0.025
                for line in _wrap_lines(retr_text, width=138, max_lines=6):
                    if y < 0.12:
                        break
                    fig.text(0.05, y, line, fontsize=8.5, color="#1e293b")
                    y -= 0.022
                y -= 0.02

            if y >= 0.15:
                fig.text(0.05, y, "METRIC REASONS", fontsize=8, weight="bold", color="#64748b")
                y -= 0.025
                for key, label in CASE_METRICS:
                    reason = _case_metric_reason(case, key)
                    if not reason:
                        continue
                    score = _case_metric(case, key)
                    line = f"{label} ({_fmt_num(score)}): {reason}"
                    for wrapped in _wrap_lines(line, width=132, max_lines=3):
                        if y < 0.07:
                            break
                        fig.text(0.05, y, wrapped, fontsize=7.7, color="#334155")
                        y -= 0.02
                    y -= 0.008
            pdf.savefig(fig, bbox_inches="tight")
            plt.close(fig)

        # ---------------- Metadata / footer page --------------------------
        fig = plt.figure(figsize=(11.69, 4.0))
        fig.patch.set_facecolor("white")
        fig.text(0.05, 0.78, "Report metadata", fontsize=15, weight="bold", color="#1e1b4b")
        meta_lines = [
            f"Dataset: {payload.get('dataset')}",
            f"Evaluated at: {payload.get('evaluated_at')}",
            f"Pipeline mode: {payload.get('pipeline_mode')}",
            f"Judge model: {payload.get('judge_model')}",
            f"Embedding provider/model: {payload.get('embedding_provider')}/{payload.get('embedding_model')}",
            f"top_k: {payload.get('top_k')}   |   threshold: {payload.get('threshold')}   |   elapsed: {payload.get('elapsed_seconds')}s",
        ]
        fig.text(0.05, 0.68, "\n".join(meta_lines), fontsize=9, color="#334155", va="top", linespacing=1.7)
        pdf.savefig(fig, bbox_inches="tight")
        plt.close(fig)


def generate_reports(
    payload: dict,
    json_output: Path,
    html_output: Path | None = None,
    pdf_output: Path | None = None,
) -> dict[str, Path]:
    json_output = Path(json_output)
    stem = json_output.with_suffix("")
    html_path = Path(html_output) if html_output else Path(f"{stem}_report.html")
    pdf_path = Path(pdf_output) if pdf_output else Path(f"{stem}_report.pdf")
    written: dict[str, Path] = {}

    html_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(build_html_report(payload), encoding="utf-8")
    written["html"] = html_path

    try:
        build_pdf_report(payload, pdf_path)
        written["pdf"] = pdf_path
    except Exception as exc:  # pragma: no cover - matplotlib optional
        print(f"Warning: PDF report generation failed: {type(exc).__name__}: {exc}")
    return written


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate HTML/PDF reports from a RAG evaluation results JSON."
    )
    parser.add_argument("results", type=Path, help="Path to results JSON.")
    parser.add_argument("--html", type=Path, default=None)
    parser.add_argument("--pdf", type=Path, default=None)
    args = parser.parse_args()

    payload = json.loads(args.results.read_text(encoding="utf-8"))
    written = generate_reports(payload, args.results, args.html, args.pdf)
    for kind, path in written.items():
        print(f"{kind.upper()} report written to {path}")


if __name__ == "__main__":
    main()
