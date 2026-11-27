import { MotionConfig, motion } from 'framer-motion';
import { Link, Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom';
import { Footer, Header } from './components/layout/Chrome';
import { Empty } from './components/ui';
import { AuthProvider, useAuth } from './context/AuthContext';
import DashboardPage from './pages/DashboardPage';
import LoginPage from './pages/LoginPage';
import NewRunPage from './pages/NewRunPage';
import RunPage from './pages/RunPage';
import HistoryPage from './pages/HistoryPage';

function Layout() {
  return (
    <div className="app-shell flex min-h-screen flex-col">
      <Header />
      <div className="flex min-h-0 flex-1 flex-col"><Outlet /></div>
      <Footer />
    </div>
  );
}

function RequireUser() {
  const { user } = useAuth();
  const location = useLocation();
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  // A run page may fill exactly one screen (see data-fit).
  const fill = location.pathname.startsWith('/runs/');
  return (
    <main className={`mx-auto w-full max-w-7xl px-4 ${fill ? 'flex min-h-0 flex-1 flex-col py-3' : 'py-8'}`}>
      <motion.div key={location.pathname} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.28, ease: 'easeOut' }} className={fill ? 'min-h-0 flex-1' : ''}>
        <Outlet />
      </motion.div>
    </main>
  );
}

export default function App() {
  return (
    <MotionConfig reducedMotion="user">
    <AuthProvider>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/login" element={<LoginPage />} />
          <Route element={<RequireUser />}>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/new" element={<NewRunPage />} />
            <Route path="/history" element={<HistoryPage />} />
            <Route path="/runs" element={<Navigate to="/history" replace />} />
            <Route path="/runs/:runId" element={<RunPage />} />
            <Route path="*" element={<Empty>Page not found. <Link className="link" to="/">Go to the dashboard</Link></Empty>} />
          </Route>
        </Route>
      </Routes>
    </AuthProvider>
    </MotionConfig>
  );
}
