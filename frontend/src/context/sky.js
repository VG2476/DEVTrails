import { createContext } from 'react';

/** How a page tells the sky above it what to show. */
export const SkyContext = createContext({ show: null, open: [] });
