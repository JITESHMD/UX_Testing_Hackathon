import { motion } from 'framer-motion';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import Field from '../components/newtest/Field';
import NextSteps from '../components/newtest/NextSteps';
import { Alert, Button, Loader } from '../components/ui';

/** The web address if it is a complete http(s) address, otherwise null. */
function parseUrl(value) {
  try {
    const url = new URL(value.trim());
    return ['http:', 'https:'].includes(url.protocol) && url.hostname ? url : null;
  } catch {
    return null;
  }
}

export default function NewRunPage() {
  const navigate = useNavigate();
  const [form, setForm] = useState({ project: '', url: '', siteUser: '', sitePassword: '' });
  const [touched, setTouched] = useState({});
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const address = parseUrl(form.url);
  const valid = {
    project: !!form.project.trim(), url: !!address, siteUser: !!form.siteUser.trim(), sitePassword: form.sitePassword.length > 0,
  };
  const total = Object.keys(valid).length;
  const complete = Object.values(valid).filter(Boolean).length;
  const ready = complete === total;
  // a problem is shown only after the person has left a field
  const problem = (key, text) => (touched[key] && !valid[key] ? text : '');
  const bind = (key) => ({
    value: form[key], required: true, 'aria-invalid': !!(touched[key] && !valid[key]),
    onChange: (e) => setForm((f) => ({ ...f, [key]: e.target.value })),
    onBlur: () => setTouched((t) => ({ ...t, [key]: true })),
  });

  const submit = async (event) => {
    event.preventDefault();
    if (!ready) {
      setTouched({ project: true, url: true, siteUser: true, sitePassword: true });
      return;
    }
    setError('');
    setBusy(true);
    try {
      const run = await api.createRun({
        project_name: form.project.trim(), url: form.url.trim(), site_username: form.siteUser.trim(), site_password: form.sitePassword,
      });
      navigate(`/runs/${run.id}`);
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="page-title">New test</h1>
        <p>Name your test project, then tell us which website to test and which test account to sign in with.</p>
      </div>
      <div className="grid items-stretch gap-4 lg:min-h-[max(34rem,calc(100dvh-20rem))] lg:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)]">
        <motion.form onSubmit={submit} noValidate initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}
          className="panel card-edge flex flex-col overflow-hidden">
          <div className="h-1.5 bg-hx-light" role="progressbar" aria-label="Form completion" aria-valuemin={0} aria-valuemax={total} aria-valuenow={complete}>
            <motion.div className="h-full bg-hx-blue" animate={{ width: `${(complete / total) * 100}%` }} transition={{ duration: 0.4 }} />
          </div>
          <div className="flex flex-1 flex-col justify-between gap-5 p-7">
            <p className="hint" role="status">{ready ? 'All set. You can start the crawl.' : `${complete} of ${total} required fields complete`}</p>

            <div className="grid flex-1 content-evenly gap-x-6 gap-y-6 md:grid-cols-2">
            <Field id="project" number={1} label="Test project name" valid={valid.project} help="A name you will recognise later in History"
              problem={problem('project', 'Enter a name for this test project')}>
              <input id="project" className="input !py-4 !text-base" maxLength={120} autoComplete="off" placeholder="For example: Checkout usability, Sprint 12"
                aria-describedby="project-note" {...bind('project')} />
            </Field>

            <Field id="url" number={2} label="Website URL" valid={valid.url} help={address ? `The crawler stays on ${address.host}; other websites are not followed.` : 'The full address, starting with https://'}
              problem={problem('url', 'Enter a full address such as https://www.example.com/')}>
              <input id="url" className="input !py-4 !text-base" type="url" placeholder="https://www.example.com/" aria-describedby="url-note" {...bind('url')} />
            </Field>

            <Field id="site-user" number={3} label="Username" valid={valid.siteUser} help="A test account for this website"
              problem={problem('siteUser', 'Enter the username of the test account')}>
              <input id="site-user" className="input !py-4 !text-base" autoComplete="off" maxLength={200} placeholder="Test account username"
                aria-describedby="site-user-note" {...bind('siteUser')} />
            </Field>

            <Field id="site-password" number={4} label="Password" valid={valid.sitePassword} help="Stored encrypted"
              problem={problem('sitePassword', 'Enter the password of the test account')}>
              <div className="relative">
                <input id="site-password" className="input !py-4 !pr-16 !text-base" type={showPassword ? 'text' : 'password'} autoComplete="new-password"
                  maxLength={200} placeholder="Test account password" aria-describedby="site-password-note" {...bind('sitePassword')} />
                <button type="button" aria-label="Show password" aria-pressed={showPassword} onClick={() => setShowPassword((v) => !v)}
                  className="link absolute right-3 top-1/2 -translate-y-1/2 text-sm">{showPassword ? 'Hide' : 'Show'}</button>
              </div>
            </Field>

            </div>

            <p className="rounded-md border border-l-4 border-hx-honey px-4 py-3 text-sm">
              Use test sites and test accounts only. The crawler submits forms and may complete orders or payments.
            </p>
            {error && <Alert>{error}</Alert>}
            {busy ? <Loader label="Starting the crawl" /> : (
              <motion.div animate={ready ? { scale: [1, 1.03, 1] } : { scale: 1 }} transition={{ duration: 0.45 }}>
                <Button type="submit" disabled={!ready} className="w-full !py-4 !text-lg">Start crawl</Button>
              </motion.div>
            )}
          </div>
        </motion.form>

        <NextSteps ready={ready} />
      </div>
    </div>
  );
}
