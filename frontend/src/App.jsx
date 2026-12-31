import { lazy, Suspense } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { Guard, Opening } from './components/common/Guard';
import { ToastProvider } from './components/common/ui';
import { Cursor } from './components/cursor/Cursor';
import { Layout } from './components/layout/Layout';
import Login from './pages/Login';
import { pages } from './pages/staff';

const Story = lazy(() => import('./story/Story'));
const WorkerApp = lazy(() => import('./pages/worker/WorkerApp'));
const SharedLink = lazy(() => import('./pages/worker/SharedLink'));
const { Dashboard, Heatmap, Workers, Payouts, Analytics, Fraud, Demo, Simulator, System, Settings } = pages;

export default function App() {
  return (
    <ToastProvider><Cursor /><Guard>
      <Suspense fallback={<div className="p-6"><Opening /></div>}>
        <Routes>
          <Route path="/" element={<Story />} />
          <Route path="/login" element={<Login />} />
          <Route path="/worker/*" element={<WorkerApp />} />
          <Route path="/link/:token/:page" element={<SharedLink />} />
          <Route element={<Layout />}>
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/heatmap" element={<Heatmap />} />
            <Route path="/workers" element={<Workers />} />
            <Route path="/payouts" element={<Payouts />} />
            <Route path="/analytics" element={<Analytics />} />
            <Route path="/fraud" element={<Fraud />} />
            <Route path="/demo" element={<Demo />} />
            <Route path="/simulator" element={<Simulator />} />
            <Route path="/system" element={<System />} />
            <Route path="/settings" element={<Settings />} />
          </Route>
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </Suspense>
    </Guard></ToastProvider>
  );
}
