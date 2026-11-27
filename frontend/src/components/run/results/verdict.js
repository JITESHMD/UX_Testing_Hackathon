/* The verdict is always written out; colour only supports it. */
export const VERDICT = {
  pass: { word: 'PASS', band: 'bg-hx-blue text-hx-snow', border: 'border-hx-blue' },
  fail: { word: 'FAIL', band: 'bg-hx-error text-hx-snow', border: 'border-hx-error' },
  blocked: { word: 'BLOCKED', band: 'bg-hx-canary text-hx-black', border: 'border-hx-honey' },
  none: { word: 'NOT RUN', band: 'bg-hx-light text-hx-slate', border: 'border-hx-line' },
};

/** One word for the whole test case: the worst result among the personas. */
export const overallOf = (results) => (results.some((r) => r.verdict === 'fail') ? 'fail'
  : results.some((r) => r.verdict === 'blocked') ? 'blocked'
    : results.length ? 'pass' : 'none');
