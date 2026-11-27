import { config } from '../config';

const SESSION_KEY = 'uxa.session';
export const SESSION_EXPIRED = 'uxa:session-expired';

/** The backend address comes from the build setting VITE_API_URL (default http://localhost:8000). */
export const connection = { apiUrl: config.defaultApiUrl };

/** The session lives in sessionStorage: closing the tab signs the user out of this browser. */
export const sessionStore = {
  read() {
    try {
      const value = JSON.parse(sessionStorage.getItem(SESSION_KEY) || 'null');
      return value && value.expires_at * 1000 > Date.now() ? value : null;
    } catch {
      return null;
    }
  },
  write: (session) => sessionStorage.setItem(SESSION_KEY, JSON.stringify(session)),
  clear: () => sessionStorage.removeItem(SESSION_KEY),
};

export class ApiError extends Error {
  constructor(message, { status = 0, code = 'network_error' } = {}) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function request(path, { method = 'GET', body, signal, raw = false, anonymous = false } = {}) {
  const headers = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  const session = sessionStore.read();
  if (session && !anonymous) headers.Authorization = `Bearer ${session.token}`;
  let response;
  try {
    response = await fetch(`${connection.apiUrl}${path}`, {
      method, headers, signal, body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new ApiError('Cannot reach the server. Check that the backend is running and that your browser allows local network access.');
  }
  if (!response.ok) {
    const info = (await response.json().catch(() => null))?.error ?? {};
    const detail = Array.isArray(info.details)
      ? ` ${info.details.map((d) => (typeof d === 'string' ? d : `${d.field}: ${d.message}`)).join('; ')}`
      : '';
    if (response.status === 401 && !anonymous) {
      sessionStore.clear();
      window.dispatchEvent(new Event(SESSION_EXPIRED));
    }
    throw new ApiError(`${info.message || `Request failed (${response.status}).`}${detail}`,
      { status: response.status, code: info.code });
  }
  return raw ? response : response.json();
}

export const api = {
  health: (signal) => request('/api/health', { signal, anonymous: true }),
  login: (username, password) => request('/api/auth/login', { method: 'POST', body: { username, password }, anonymous: true }),
  logout: () => request('/api/auth/logout', { method: 'POST' }),
  system: () => request('/api/system'),
  stats: (site) => request(`/api/stats${site ? `?site=${encodeURIComponent(site)}` : ''}`),
  personas: () => request('/api/personas'),
  listRuns: () => request('/api/runs'),
  createRun: (body) => request('/api/runs', { method: 'POST', body }),
  getRun: (id) => request(`/api/runs/${id}`),
  execute: (id, body) => request(`/api/runs/${id}/execute`, { method: 'POST', body }),
  deleteRun: (id) => request(`/api/runs/${id}`, { method: 'DELETE' }),
  cancel: (id) => request(`/api/runs/${id}/cancel`, { method: 'POST' }),
  resume: (id) => request(`/api/runs/${id}/resume`, { method: 'POST' }),
  saveTestCases: (id, testCases) => request(`/api/runs/${id}/testcases`, { method: 'PUT', body: { test_cases: testCases } }),
  events: (id, after, signal) => request(`/api/runs/${id}/events?after=${after}`, { signal }),
  stream: (id, after, signal) => request(`/api/runs/${id}/stream?after=${after}`, { signal, raw: true }),
  report: async (id, kind) => (await request(`/api/runs/${id}/report/${kind}`, { raw: true })).blob(),
  /** <img> cannot send headers, so screenshots use a token that can do nothing except read them. */
  shotUrl: (id, path) =>
    `${connection.apiUrl}/api/artifacts/${id}/${path}?media=${encodeURIComponent(sessionStore.read()?.media_token || '')}`,
};
