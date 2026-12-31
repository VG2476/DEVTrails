import { Activity, BarChart3, CloudLightning, LayoutDashboard, Map, MessageCircle, Settings, ShieldAlert, Users, Wallet } from 'lucide-react';

/** Every page after sign-in, in groups, for the menu and the command palette. */
export const GROUPS = [
  ['Monitor', [['/dashboard', 'Dashboard', LayoutDashboard, 'Everything at a glance'], ['/heatmap', 'Heatmap', Map, 'Scores on the map'], ['/fraud', 'Claims & fraud', ShieldAlert, 'Claims to decide on'], ['/system', 'System', Activity, 'Speed, queues and errors']]],
  ['Financial', [['/payouts', 'Payouts', Wallet, 'Money sent and on hold'], ['/analytics', 'Analytics', BarChart3, 'Weeks, causes and cities']]],
  ['Workspace', [['/workers', 'Workers', Users, 'Riders and their cover'], ['/demo', 'Demo console', CloudLightning, 'Start a pretend disruption'], ['/simulator', 'Chat simulator', MessageCircle, 'Chat as a worker'], ['/settings', 'Settings', Settings, 'Prices, rules and calendar']]],
];
