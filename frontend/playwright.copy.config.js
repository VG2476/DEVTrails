import base, { toured } from './playwright.config.js';

// The tests that press every button. They change data, so they run on a separate copy: scripts/test-buttons.sh
// The outage tests also need the standby database, so only scripts/test-system.sh runs them.
export default { ...base, testDir: 'e2e/copy', testIgnore: process.env.SYSTEM_DIR ? [] : ['outages.spec.js'], timeout: 120000, workers: 1, fullyParallel: false, use: { ...base.use, baseURL: 'http://localhost:8090', storageState: toured('http://localhost:8090') } };
