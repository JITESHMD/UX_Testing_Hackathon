import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api, SESSION_EXPIRED, sessionStore } from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [session, setSession] = useState(() => sessionStore.read());

  useEffect(() => {
    const expired = () => setSession(null);
    window.addEventListener(SESSION_EXPIRED, expired);
    return () => window.removeEventListener(SESSION_EXPIRED, expired);
  }, []);

  const signIn = useCallback(async (username, password) => {
    const next = await api.login(username, password);
    sessionStore.write(next);
    setSession(next);
  }, []);

  const signOut = useCallback(async () => {
    try {
      await api.logout();
    } catch (error) {
      console.warn('[auth] the server could not be told about the sign-out', error.message);
    }
    sessionStore.clear();
    setSession(null);
  }, []);

  return <AuthContext.Provider value={{ user: session?.user ?? null, signIn, signOut }}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
