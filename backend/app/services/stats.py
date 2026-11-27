"""Dashboard statistics, computed from the stored runs (testing activity, not website traffic)."""

from __future__ import annotations

from collections import Counter

from app.repositories.run_repository import RunRepository
from app.schemas.stats import DashboardStats, DayCount, PersonaStat, RecentRun, SiteStat, Totals
from app.services.url_guard import origin_of

MAX_RUNS = 500


def stage_of(status: str, *, has_scan: bool, has_document: bool, has_cases: bool, was_approved: bool) -> str:
    """The first stage whose output is not saved: where the run is, or where it stopped."""
    if status == "completed":
        return "Complete"
    for done, name in ((has_scan, "Crawl"), (has_document, "Document"), (has_cases, "Test cases"),
                       (was_approved, "Approval")):
        if not done:
            return name
    return "Run personas"


class StatsService:
    def __init__(self, repository: RunRepository) -> None:
        self._repo = repository

    def dashboard(self, personas: dict, site: str = "") -> DashboardStats:
        all_runs = self._repo.list(limit=MAX_RUNS)
        sites = Counter(origin_of(run.url) for run in all_runs)
        runs = [r for r in all_runs if not site or origin_of(r.url) == site]
        totals = Totals(runs=len(runs), sites=len({origin_of(r.url) for r in runs}))
        verdicts, severities, reviews, statuses, days = Counter(), Counter(), Counter(), Counter(), Counter()
        day_verdicts: dict[str, Counter] = {}
        journeys: dict[str, list[int]] = {key: [0, 0] for key in personas}
        recent: list[RecentRun] = []

        for index, run in enumerate(runs):
            statuses[run.status.value] += 1
            days[run.created_at[:10]] += 1
            scan = self._repo.get_scan(run.id)
            cases = {c.id: c for c in self._repo.get_test_cases(run.id)}
            results = self._repo.get_results(run.id)
            findings = self._repo.get_findings(run.id)
            options = self._repo.options(run.id)
            usage = options.get("usage", {})
            screens = len(scan.pages) if scan else 0
            totals.screens += screens
            totals.controls += len(scan.interactions) if scan else 0
            totals.test_cases += len(cases)
            totals.executions += len(results)
            totals.findings += len(findings)
            totals.ai_requests += usage.get("ai_requests", 0)
            totals.ai_tokens += usage.get("ai_tokens", 0)
            for result in results:
                verdicts[result.verdict.value] += 1
                totals.steps += len(result.steps)
                case = cases.get(result.test_case_id)
                if case and case.type == "journey" and result.persona_id in journeys:
                    journeys[result.persona_id][0] += result.verdict.value == "pass"
                    journeys[result.persona_id][1] += 1
            outcome = Counter(r.verdict.value for r in results)
            day_verdicts.setdefault(run.created_at[:10], Counter()).update(outcome)
            for finding in findings:
                severities[finding.severity.value] += 1
                reviews[finding.status] += 1
            if index < 8:
                stage = stage_of(run.status.value, has_scan=scan is not None,
                                 has_document=self._repo.get_document(run.id) is not None, has_cases=bool(cases),
                                 was_approved=bool(options.get("persona_ids")))
                recent.append(RecentRun(**run.model_dump(), screens=screens, findings=len(findings),
                                        passed=outcome["pass"], failed=outcome["fail"], blocked=outcome["blocked"],
                                        executions=len(results), stage=stage))

        return DashboardStats(
            totals=totals, site=site,
            sites=[SiteStat(site=name, runs=count) for name, count in sites.most_common()],
            verdicts={k: verdicts.get(k, 0) for k in ("pass", "fail", "blocked")},
            severities={k: severities.get(k, 0) for k in ("critical", "high", "medium", "low")},
            reviews={k: reviews.get(k, 0) for k in ("pending", "accepted", "edited", "dismissed")},
            statuses=dict(statuses),
            personas=[PersonaStat(id=key, name=personas[key].name, completed=done, attempted=total)
                      for key, (done, total) in journeys.items()],
            activity=[DayCount(date=date, runs=days[date], passed=day_verdicts[date]["pass"],
                               failed=day_verdicts[date]["fail"], blocked=day_verdicts[date]["blocked"])
                      for date in sorted(days)[-14:]],
            recent=recent)
