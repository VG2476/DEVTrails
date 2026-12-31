import { Suspense, useCallback, useEffect, useState } from 'react';
import { LazyMotion, MotionConfig } from 'motion/react';
import { Navigate, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { staff } from '../../api/client';
import { recording } from '../../api/recorded';
import { LiveProvider } from '../../context/LiveProvider';
import { OverviewProvider } from '../../context/OverviewProvider';
import { useReadOnly, useSession } from '../../hooks/useSession';
import { fetchAhead } from '../../pages/staff';
import { at } from '../../utils/format';
import { Guard, Opening } from '../common/Guard';
import { useTour } from '../tour/useTour';
import { Header } from './Header';
import { Sidebar } from './Sidebar';
import { Sky } from './Sky';

const features = () => import('./motionFeatures').then((f) => f.default);
/** Lights the panel under the pointer. One listener for the whole page; the light itself is plain CSS. */
const spotlight = (e) => { const el = e.pointerType === 'mouse' && e.target.closest?.('.card, .rail, .tile'); if (!el) return; const r = el.getBoundingClientRect(); el.style.setProperty('--mx', `${e.clientX - r.left}px`); el.style.setProperty('--my', `${e.clientY - r.top}px`); };
const Banner = ({ children, kind }) => <div role="status" className={`relative px-6 py-2 text-sm text-white ${kind === 'warn' ? 'bg-amber-700' : 'bg-blue-700'}`}>{children}</div>;

export function Layout() {
  const [menu, setMenu] = useState(false);
  const [folded, setFolded] = useState(() => localStorage.getItem('gk.menu') === 'folded');
  const fold = () => { localStorage.setItem('gk.menu', folded ? 'open' : 'folded'); setFolded(!folded); };
  const shut = useCallback(() => setMenu(false), []);
  const [tour, startTour] = useTour();
  const session = useSession(staff);
  const readOnly = useReadOnly();
  const go = useNavigate();
  const { pathname } = useLocation();
  const recorded = recording.isOn();
  const user = recorded ? { name: 'Visitor', role: 'demo' } : session;
  const known = Boolean(user);
  useEffect(() => { if (!known) return undefined; const soon = setTimeout(fetchAhead, 1500); return () => clearTimeout(soon); }, [known]); // after the first page has what it needs
  if (!user) return <Navigate to="/login" replace />;
  const leave = async () => { if (recorded) recording.stop(); else await staff.logout(); go('/login'); };
  return (
    <LiveProvider><OverviewProvider><LazyMotion features={features} strict><MotionConfig reducedMotion="user">
      <div className="app flex min-h-screen">
        <Sidebar user={user} isOpen={menu} folded={folded} onFold={fold} onClose={shut} onLogout={leave} onTour={startTour} />
        <div className="relative flex-1 min-w-0"><Sky>
          <Header menu={menu} onMenu={() => setMenu(true)} onFold={fold} onTour={startTour} />
          {recorded && <Banner>Recorded run from {at(recording.recordedAt())}. The live server is off, so nothing here can be changed.</Banner>}
          {readOnly && <Banner kind="warn">The main database is unavailable. You are seeing the standby copy, and changes are paused.</Banner>}
          <main onPointerMove={spotlight} className="relative max-w-[88rem] mx-auto p-4 sm:px-6 pt-2 sm:pt-2 pb-16"><div key={pathname} className="wash space-y-6"><Guard><Suspense fallback={<div className="pt-52"><Opening /></div>}><Outlet context={user} /></Suspense></Guard></div></main>
        </Sky>
        </div>
        {tour}
      </div>
    </MotionConfig></LazyMotion></OverviewProvider></LiveProvider>
  );
}
