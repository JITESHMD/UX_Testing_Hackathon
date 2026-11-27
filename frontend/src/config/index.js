/** Single place that reads build-time configuration. */
const clean = (url) => (url || '').trim().replace(/\/+$/, '');

export const config = Object.freeze({
  defaultApiUrl: clean(import.meta.env.VITE_API_URL) || 'http://localhost:8000',
  healthPollMs: 10000,
});
export { clean as cleanUrl };
