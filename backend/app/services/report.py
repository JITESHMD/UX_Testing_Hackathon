"""Report exports: Markdown and Jira-importable CSV."""

from __future__ import annotations

import csv
import io

from app.schemas.run import RunDetail

PRIORITY = {"critical": "Highest", "high": "High", "medium": "Medium", "low": "Low"}


def reportable(run: RunDetail):
    """Every finding, except any that were dismissed earlier."""
    return [f for f in run.findings if f.status != "dismissed"]


def _cell(value: str) -> str:
    """Stop spreadsheet programs from running text that starts like a formula."""
    return f"'{value}" if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value


def engine_label(run: RunDetail) -> str:
    if run.engine == "live":
        return f"AI ({run.model})"
    if run.engine == "mixed":
        return f"Mixed: some tests used AI ({run.model}), others fixed rules because AI was unavailable"
    return "Simulated rule-based personas (no AI)"


def jira_csv(run: RunDetail) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["Summary", "Description", "Priority", "Labels"])
    for f in reportable(run):
        description = (f"{f.description}\n\nPages: {f.path}\nPersonas: {', '.join(f.personas) or 'scan only'}\n"
                       f"Suggested fix: {f.suggested_fix}\nScore: {f.score}")
        writer.writerow([_cell(f.title), _cell(description), PRIORITY[f.severity], f"ux-agent {f.category}"])
    return buffer.getvalue()


def markdown(run: RunDetail) -> str:
    included = reportable(run)
    lines = ["# UX findings report", "", f"**Site:** {run.url}  ", f"**Run:** {run.id}  ",
             f"**Engine:** {engine_label(run)}",
             "", "## Test results", "", "| Test | Persona | Verdict | Reason |", "|---|---|---|---|"]
    lines += [f"| {r.test_case_id} {r.test_title} | {r.persona_name} | {r.verdict.upper()} | "
              f"{r.reason} |".replace("\n", " ") for r in run.results]
    lines += ["", f"## Findings, most severe first ({len(included)})", ""]
    for f in included:
        lines += [f"### {f.id} · {f.severity.upper()} · {f.title}",
                  f"Score {f.score} · Confidence {round(f.confidence * 100)}% · Pages: {f.path}"
                  + (f" · WCAG level {f.wcag}" if f.wcag else ""),
                  f"Personas: {', '.join(f.personas) or 'found by scan only'}", "", f.description, "",
                  f"**Suggested fix:** {f.suggested_fix}", ""]
    return "\n".join(lines)
