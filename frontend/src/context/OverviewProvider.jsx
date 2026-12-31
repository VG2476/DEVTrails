import { useData } from '../hooks/useData';
import { OverviewContext } from './overview';

export const OverviewProvider = ({ children }) => <OverviewContext.Provider value={useData('/dashboard', { on: ['dci', 'claims', 'payouts', 'demo', 'policies'] })}>{children}</OverviewContext.Provider>;
