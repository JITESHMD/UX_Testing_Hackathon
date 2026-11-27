import { shownStatus } from './format';

/** Turns run status and the agents' log messages into what the progress screen shows. */
export const STAGES = [
  {
    id: 'scanning', agent: 'crawler', name: 'Crawl', title: 'Exploring the website',
    detail: 'Signs in, opens each screen it can reach, takes screenshots and runs accessibility and keyboard checks.',
  },
  {
    id: 'documenting', agent: 'documenter', name: 'Document', title: 'Writing the functionality document',
    detail: 'Describes every screen, control, input field and user flow that was observed.',
  },
  {
    id: 'generating_tests', agent: 'test_generator', name: 'Test cases', title: 'Preparing test cases',
    detail: 'Builds test cases with checks that are verified by code.',
  },
  {
    id: 'awaiting_approval', agent: 'approval', name: 'Approval', title: 'Ready for your approval',
    detail: 'Review the test cases, choose the personas and approve. Nothing runs until you do.',
  },
  {
    id: 'executing', agent: 'executor', name: 'Run personas', title: 'Personas are testing',
    detail: 'Each persona runs the approved tests in a separate browser with their own zoom, input method and patience.',
  },
  {
    id: 'completed', agent: 'orchestrator', name: 'Complete', title: 'Run complete',
    detail: 'Results, replay, findings and the report are ready.',
  },
];

export const AGENT_NAMES = {
  crawler: 'Crawler', documenter: 'Documenter', test_generator: 'Test designer', approval: 'Approval',
  executor: 'Persona', analyst: 'Findings', orchestrator: 'System', review: 'Review',
};

/** Which stage the run is at. For stopped runs, the last stage that wrote to the log. */
export function currentStage(run, events) {
  const direct = STAGES.findIndex((s) => s.id === shownStatus(run.status));
  if (direct >= 0) return direct;
  for (let i = events.length - 1; i >= 0; i -= 1) {
    const agent = events[i].stage === 'analyst' ? 'executor' : events[i].stage;
    const found = STAGES.findIndex((s) => s.agent === agent && s.agent !== 'orchestrator');
    if (found >= 0) return found;
  }
  return run.status === 'queued' && run.test_cases.length ? 4 : 0;
}

const SCREEN = /^Screen (P\d+): (.+) \((\/.*)\) - (\d+) controls, (\d+) accessibility/;

/** Screens announced by the crawler. Their screenshots exist as soon as they are announced. */
export function capturedScreens(events) {
  const screens = new Map();
  for (const event of events) {
    const match = event.stage === 'crawler' && SCREEN.exec(event.message);
    if (match) {
      const [, id, title, path, controls, issues] = match;
      screens.set(id, { id, title, path, controls: Number(controls), issues: Number(issues), screenshot: `scan/${id}.webp` });
    }
  }
  return [...screens.values()];
}

/** Milliseconds spent in the current phase (the time spent waiting for approval is not counted). */
export function phaseDuration(run, events, now, active) {
  if (!events.length) return 0;
  let start = 0;
  events.forEach((e, i) => { if (e.stage === 'approval' && e.message.startsWith('Approved')) start = i; });
  const end = active ? now : Date.parse(events.at(-1).ts);
  return Math.max(0, end - Date.parse(events[start].ts));
}

/** What one persona is doing in the latest execution, read from the activity log. */
export function personaActivity(events, name) {
  let start = 0;
  events.forEach((e, i) => { if (e.stage === 'approval' && e.message.startsWith('Approved')) start = i; });
  const prefix = `${name.split(',')[0]} `;
  const mine = events.slice(start).filter((e) => e.stage === 'executor' && e.message.startsWith(prefix));
  let current = null;
  for (const event of mine) {
    const text = event.message.slice(prefix.length);
    const started = /^started (\S+):/.exec(text);
    const step = /^(\S+) step (\d+): (.*)$/.exec(text);
    const finished = /^(\S+): (PASS|FAIL|BLOCKED) /.exec(text);
    if (started) current = { testId: started[1], step: 0, action: 'Opening the website' };
    else if (step) current = { testId: step[1], step: Number(step[2]), action: step[3] };
    else if (finished && current?.testId === finished[1]) current = null;
  }
  return { current, events: mine };
}

export const clock = (ms) => {
  const total = Math.floor(ms / 1000);
  return `${String(Math.floor(total / 60)).padStart(2, '0')}:${String(total % 60).padStart(2, '0')}`;
};
