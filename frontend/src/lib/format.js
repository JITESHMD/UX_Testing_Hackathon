export const SEVERITIES = ['critical', 'high', 'medium', 'low'];
export const ACTIVE = ['queued', 'scanning', 'documenting', 'generating_tests', 'executing', 'analyzing'];
export const isActive = (status) => ACTIVE.includes(status);
export const pretty = (text = '') => text.replaceAll('_', ' ').replaceAll('-', ' ');
export const shortName = (name = '') => name.split(',')[0];
export const dateTime = (iso) => (iso ? new Date(iso).toLocaleString() : '');
export const seconds = (ms) => `${(ms / 1000).toFixed(1)}s`;

export function download(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = Object.assign(document.createElement('a'), { href: url, download: filename });
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export const downloadJson = (data, filename) =>
  download(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }), filename);

export const engineLabel = (run) => (run.engine === 'live' ? `AI · ${run.model}`
  : run.engine === 'mixed' ? 'Mixed: AI and rules' : 'Simulated (no AI)');

/** Result analysis happens behind the scenes, so the interface shows it as part of running the personas. */
export const shownStatus = (status) => (status === 'analyzing' ? 'executing' : status);

/** What people see: waiting for approval and every working stage are simply "in progress". */
export const statusLabel = (status) => (['completed', 'cancelled', 'failed'].includes(status) ? status : 'in progress');
