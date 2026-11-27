/**
 * The run's navigation: each timeline step opens a section.
 * A completed run has its own list of steps; other runs show how far the pipeline has got.
 */
import { STAGES } from './progress';

/** Steps of a completed run. `sections` lists what the step covers; the first one opens on click. */
export function completedSteps(screenCount, findingCount) {
  return [
    { id: 'overview', name: 'Overview', hint: 'Progress', sections: ['progress', 'personas', 'activity'] },
    { id: 'crawl', name: 'Crawl', hint: `${screenCount} screens`, sections: ['screens'] },
    { id: 'document', name: 'Document', hint: 'Functionality', sections: ['document'] },
    { id: 'testcases', name: 'Test cases', hint: 'Approved tests', sections: ['tests'] },
    { id: 'results', name: 'Results', hint: 'Pass and fail', sections: ['overview'] },
    { id: 'replay', name: 'Replay', hint: 'Step by step', sections: ['replay'] },
    { id: 'findings', name: 'Findings', hint: `${findingCount} found`, sections: ['findings'] },
    { id: 'audit', name: 'Audit log', hint: 'Review history', sections: ['audit'] },
    { id: 'complete', name: 'Complete', hint: 'Report', sections: ['report'] },
  ].map((step) => ({ ...step, state: 'done', open: step.sections[0] }));
}

const OPENS = {
  scanning: ['screens'], documenting: ['document'], generating_tests: ['tests'],
  awaiting_approval: ['tests'], executing: ['personas'], completed: [],
};
const WORDS = { done: 'Done', current: 'In progress', stopped: 'Stopped', upcoming: 'Up next' };

/** Steps while a run is working, waiting or stopped. */
export function pipelineSteps(run, stage) {
  const stopped = run.status === 'failed' || run.status === 'cancelled';
  const steps = STAGES.map((item, i) => {
    const state = i < stage ? 'done' : i > stage ? 'upcoming' : stopped ? 'stopped' : 'current';
    const waiting = state === 'current' && run.status === 'awaiting_approval';
    const sections = OPENS[item.id] || [];
    return {
      id: item.id, name: item.name, hint: waiting ? 'Your turn' : WORDS[state], state, waiting,
      // approval happens on the test cases page; that page is highlighted under "Test cases"
      sections: item.id === 'awaiting_approval' ? [] : sections, open: sections[0], title: `${item.title}: ${item.detail}`,
    };
  });
  return [{ id: 'overview', name: 'Overview', hint: 'Progress', state: 'home', sections: ['progress', 'activity'], open: 'progress' }, ...steps];
}
