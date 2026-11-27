/** Header (logo top left) and footer used on every page. */
import { Link, NavLink, useLocation } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { Button } from '../ui';

/* The logo is only ever shown in approved colours, unaltered and in proportion. */
export const Logo = ({ colour = 'blue', className = 'h-5' }) => (
  <img src={`/brand/hexaware-logo-${colour}.png`} alt="Hexaware" width="991" height="125" className={`w-auto ${className}`} />
);

/* Single-colour line icons, as the brand guidelines ask. */
const LineIcon = ({ d }) => (
  <svg aria-hidden="true" viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d={d} />
  </svg>
);

const LINKS = [['/', 'Dashboard'], ['/new', 'New test'], ['/history', 'History']];

export function Header() {
  const { user, signOut } = useAuth();
  // A single run is opened from History, so History stays highlighted there.
  const inRun = useLocation().pathname.startsWith('/runs/');
  return (
    <header className="no-print border-b border-hx-line bg-hx-snow">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-8 gap-y-2 px-4 py-4">
        <Link to="/" className="flex items-center gap-3">
          <Logo />
          <span className="border-l border-hx-line pl-3 font-display text-sm font-medium text-hx-slate">UX Testing</span>
        </Link>
        {user && (
          <>
            <nav aria-label="Main" className="mr-auto flex gap-1">
              {LINKS.map(([to, label]) => (
                <NavLink key={to} to={to} end={to === '/'}
                  className={({ isActive: matches }) => { const isActive = matches || (inRun && to === '/history'); return `transition-colors duration-200 border-b-2 px-3 py-1 font-display text-sm font-medium ${isActive ? 'border-hx-blue text-hx-blue' : 'border-transparent text-hx-dark hover:text-hx-blue'}`; }}>
                  {label}
                </NavLink>
              ))}
            </nav>
            <div className="flex items-center gap-3">
              <span className="flex items-center gap-2 rounded-full border border-hx-line bg-hx-light py-1 pl-1 pr-3" title={`Signed in as ${user.username}`}>
                <span aria-hidden="true" className="grid h-8 w-8 place-items-center rounded-full bg-hx-blue text-hx-snow">
                  <LineIcon d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z" />
                </span>
                <span className="sr-only">Signed in as </span>
                <span className="font-display text-sm font-medium capitalize text-hx-dark">{user.username}</span>
              </span>
              <Button variant="ghost" onClick={signOut} className="flex items-center gap-2">
                <LineIcon d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9" />
                Sign out
              </Button>
            </div>
          </>
        )}
      </div>
    </header>
  );
}

export function Footer() {
  return (
    <footer className="no-print border-t border-hx-line bg-hx-snow">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 px-4 py-4 text-xs text-hx-slate">
        <p>
          <a href="https://www.hexaware.com" target="_blank" rel="noreferrer" className="underline">www.hexaware.com</a>
          {' '}| © 2026 Hexaware Technologies. All rights reserved.
        </p>
      </div>
    </footer>
  );
}
