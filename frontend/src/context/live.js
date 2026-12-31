import { createContext, useContext } from 'react';

export const LiveContext = createContext({ status: 'polling', subscribe: () => () => {} });
export const useLive = () => useContext(LiveContext);
export const ToastContext = createContext(() => {});
export const useToast = () => useContext(ToastContext);
