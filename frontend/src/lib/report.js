/** Turns raw results into plain-language summaries for the report. */
import { SEVERITIES } from './format';

const RULES_PREFIX = /^\[Rules, not AI:[^\]]*\]\s*/;
export const usedRulesFallback = (result) => RULES_PREFIX.test(result.reason);

const path = (url) => {
  try {
    const parsed = new URL(url);
    return parsed.pathname + parsed.search;
  } catch {
    return url;
  }
};

/** Why a result happened, in plain words. The repeated "Rules, not AI" prefix is explained once, above. */
export function plainReason(result) {
  const reason = result.reason.replace(RULES_PREFIX, '');
  if (!reason.startsWith('Check failed')) return reason;
  const failed = result.assertions.find((a) => !a.passed);
  if (!failed) return reason;
  if (failed.kind === 'url_contains') return `Expected the address to contain "${failed.value}", but it was ${path(failed.actual)}.`;
  if (failed.kind === 'error_shown') return 'Expected an error message, but none appeared.';
  if (failed.kind === 'text_visible') return `Expected to see text matching "${failed.value}", but it was not on the page.`;
  if (failed.kind === 'text_absent') return `Text matching "${failed.value}" should not be on the page, but it was.`;
  return `Expected a control named "${failed.value}", but there was none.`;
}

const percent = (part, whole) => (whole ? Math.round((part / whole) * 100) : 0);

export function summarise(run) {
  const total = run.results.length;
  const count = (verdict) => run.results.filter((r) => r.verdict === verdict).length;
  const findings = run.findings.filter((f) => f.status !== 'dismissed');
  const severities = Object.fromEntries(SEVERITIES.map((s) => [s, findings.filter((f) => f.severity === s).length]));
  const journeyIds = new Set(run.test_cases.filter((c) => c.type === 'journey').map((c) => c.id));
  const personas = [...new Map(run.results.map((r) => [r.persona_id, r.persona_name]))].map(([id, name]) => {
    const mine = run.results.filter((r) => r.persona_id === id);
    const passed = mine.filter((r) => r.verdict === 'pass').length;
    const blocking = findings.filter((f) => f.personas.includes(id));
    return {
      id, name, passed, total: mine.length, rate: percent(passed, mine.length), results: mine,
      journeys: mine.filter((r) => journeyIds.has(r.test_case_id)),
      topProblem: blocking[0] || null, problems: blocking.length,
    };
  });
  const tests = [...new Map(run.results.map((r) => [r.test_case_id, r.test_title]))].map(([id, title]) => ({
    id, title, results: run.results.filter((r) => r.test_case_id === id),
  }));
  return {
    total, pass: count('pass'), fail: count('fail'), blocked: count('blocked'), passRate: percent(count('pass'), total),
    findings, severities, personas, tests, fallback: run.results.filter(usedRulesFallback).length,
    urgent: severities.critical + severities.high,
  };
}
