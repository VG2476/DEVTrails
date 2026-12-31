import { createContext, useContext } from 'react';

/** What /dashboard answered, shared by the menu and the dashboard so the two can never disagree. */
export const OverviewContext = createContext({ data: null, error: null, loading: true, reload: () => {} });
export const useOverview = () => useContext(OverviewContext);
