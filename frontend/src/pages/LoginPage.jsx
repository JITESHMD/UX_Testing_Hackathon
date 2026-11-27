import { motion } from 'framer-motion';
import { useEffect, useState } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { api } from '../api/client';
import ProductIntro from '../components/auth/ProductIntro';
import SignInLoader from '../components/auth/SignInLoader';
import { TermsAgreement, TermsSummary } from '../components/auth/Terms';
import Backdrop from '../components/three/Backdrop';
import { Alert, Button } from '../components/ui';
import { useAuth } from '../context/AuthContext';

export default function LoginPage() {
  const { user, signIn } = useAuth();
  const location = useLocation();
  const [form, setForm] = useState({ username: '', password: '' });
  const [showPassword, setShowPassword] = useState(false);
  const [health, setHealth] = useState(null);
  const [offline, setOffline] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [agreed, setAgreed] = useState(false);
  const [reading, setReading] = useState(false);

  useEffect(() => {
    let alive = true;
    api.health(AbortSignal.timeout(6000))
      .then((h) => { if (alive) { setHealth(h); setOffline(''); } })
      .catch((e) => { if (alive) { setHealth(null); setOffline(e.name === 'TimeoutError' ? 'The server did not answer.' : e.message); } });
    return () => { alive = false; };
  }, []);

  if (user) return <Navigate to={location.state?.from || '/'} replace />;

  const accept = () => {
    setAgreed(true);
    setReading(false);
    setError('');
  };
  const decline = () => {
    setAgreed(false);
    setReading(false);
    setShowPassword(false);
    setForm((f) => ({ ...f, password: '' }));
    setError('You declined the Terms and Conditions, so you cannot sign in.');
  };
  const submit = async (event) => {
    event.preventDefault();
    if (!agreed) {
      setReading(true); // pressing Enter before accepting opens the terms
      return;
    }
    setBusy(true);
    setError('');
    try {
      await signIn(form.username, form.password);
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  };

  return (
    <main className="relative grid flex-1 place-items-center px-4 py-6">
      <Backdrop />
      <div aria-hidden="true" className="absolute inset-0 bg-hx-black/45" />
      <div className="relative grid w-full max-w-7xl items-center gap-8 lg:grid-cols-[minmax(0,1fr)_26rem]">
        {/* on small screens the sign-in card comes first */}
        <div className="order-2 lg:order-1"><ProductIntro /></div>

        <motion.div initial={{ opacity: 0, rotateY: -14, y: 18 }} animate={{ opacity: 1, rotateY: 0, y: 0 }}
          transition={{ duration: 0.6 }} style={{ transformPerspective: 1100 }}
          className={`order-1 overflow-hidden rounded-xl shadow-2xl lg:order-2 ${reading ? 'bg-hx-dark text-hx-snow' : 'bg-hx-snow'}`}>
          <div aria-hidden="true" className={`h-1.5 ${reading ? 'bg-hx-electric' : 'bg-hx-blue'}`} />
          <div className="p-7">
            {reading ? <TermsSummary onAccept={accept} onDecline={decline} /> : (
              <>
                <h2 className="text-3xl">Welcome</h2>
                <p className="hint mt-1">Sign in with your account to continue.</p>
                <form onSubmit={submit} className="mt-5 space-y-4">
                  <div>
                    <label className="label" htmlFor="username">Username</label>
                    <input id="username" className="input !py-3" autoComplete="username" required maxLength={80}
                      placeholder="Enter your username" value={form.username}
                      onChange={(e) => setForm({ ...form, username: e.target.value })} />
                  </div>
                  <div>
                    <label className="label" htmlFor="password">Password</label>
                    <div className="relative">
                      <input id="password" className="input !py-3 !pr-16" type={showPassword ? 'text' : 'password'}
                        autoComplete="current-password" required maxLength={200} placeholder="Enter your password"
                        value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
                      <button type="button" onClick={() => setShowPassword((v) => !v)} aria-pressed={showPassword}
                        aria-label="Show password" className="link absolute right-3 top-1/2 -translate-y-1/2 text-sm">
                        {showPassword ? 'Hide' : 'Show'}
                      </button>
                    </div>
                  </div>
                  <TermsAgreement agreed={agreed} onOpen={() => setReading(true)}
                    onChange={(value) => { setAgreed(value); if (value) setError(''); }} />
                  {offline && <Alert tone="warn">{offline}</Alert>}
                  {health?.setup_required && <Alert tone="warn">No account exists yet. On the server, run <code>./create-admin.sh</code>.</Alert>}
                  {error && <Alert>{error}</Alert>}
                  {busy ? <SignInLoader />
                    : <Button type="submit" disabled={!agreed} className="w-full !py-3 !text-base">Sign in</Button>}
                </form>
                <p className="hint mt-5 border-t border-hx-line pt-3">Authorised users only. Ask your administrator for access.</p>
              </>
            )}
          </div>
        </motion.div>
      </div>
    </main>
  );
}
