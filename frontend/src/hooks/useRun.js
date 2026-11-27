import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../api/client';
import { isActive } from '../lib/format';

/** Reads a Server-Sent Events body (fetch is used so the access-code header can be sent). */
async function readStream(response, onMessage) {
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = '';
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    buffer += value;
    const blocks = buffer.split('\n\n');
    buffer = blocks.pop();
    for (const block of blocks) {
      const event = /^event: (.*)$/m.exec(block)?.[1];
      const data = /^data: (.*)$/m.exec(block)?.[1];
      if (event && data) onMessage(event, data);
    }
  }
}

/** Loads a run and follows its live progress while it is active. */
export function useRun(runId) {
  const [run, setRun] = useState(null);
  const [events, setEvents] = useState([]);
  const [error, setError] = useState(null);
  const [version, setVersion] = useState(0);
  const lastSeq = useRef(0);

  const reload = useCallback(async () => {
    try {
      const next = await api.getRun(runId);
      setRun(next);
      setError(null);
      return next;
    } catch (err) {
      setError(err);
      return null;
    }
  }, [runId]);

  /** Call after starting new work so progress is followed again. */
  const follow = useCallback(() => setVersion((v) => v + 1), []);

  useEffect(() => {
    lastSeq.current = 0;
    setEvents([]);
    setRun(null);
  }, [runId]);

  useEffect(() => {
    const controller = new AbortController();
    let timer;
    let refreshTimer;

    const add = (items) => {
      const fresh = items.filter((e) => e.seq > lastSeq.current);
      if (!fresh.length) return;
      lastSeq.current = fresh.at(-1).seq;
      setEvents((old) => [...old, ...fresh]);
    };
    const scheduleReload = () => {
      if (refreshTimer) return;
      refreshTimer = setTimeout(() => {
        refreshTimer = null;
        reload();
      }, 1500);
    };

    const watch = async () => {
      const current = await reload();
      if (!current || controller.signal.aborted) return;
      try {
        if (!isActive(current.status)) {
          add(await api.events(runId, lastSeq.current, controller.signal));
          return;
        }
        await readStream(await api.stream(runId, lastSeq.current, controller.signal), (type, data) => {
          if (type === 'log') add([JSON.parse(data)]);
          if (type !== 'log') scheduleReload();
        });
        const after = await reload();
        if (after && isActive(after.status)) timer = setTimeout(watch, 2000);
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(err);
          timer = setTimeout(watch, 4000); // the connection dropped; try again
        }
      }
    };

    watch();
    return () => {
      controller.abort();
      clearTimeout(timer);
      clearTimeout(refreshTimer);
    };
  }, [runId, reload, version]);

  return { run, events, error, reload, follow };
}
