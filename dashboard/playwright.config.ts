import { defineConfig, devices } from '@playwright/test';

const databaseUrl = process.env.E2E_DATABASE_URL;
if (!databaseUrl || new URL(databaseUrl).pathname !== '/cloud_sentinel_e2e' || process.env.DATABASE_URL !== databaseUrl) {
  throw new Error('Browser smoke tests require DATABASE_URL and E2E_DATABASE_URL to match a dedicated cloud_sentinel_e2e database.');
}
const gatewayPort = process.env.E2E_GATEWAY_PORT;
const dashboardPort = process.env.E2E_DASHBOARD_PORT;
if (!gatewayPort || !dashboardPort) throw new Error('Run browser tests with npm run test:e2e so unused ports are assigned.');
const gatewayUrl = `http://127.0.0.1:${gatewayPort}`;
const dashboardUrl = `http://127.0.0.1:${dashboardPort}`;

export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: { ...devices['Desktop Chrome'], baseURL: dashboardUrl,
    trace: 'retain-on-failure', screenshot: 'only-on-failure' },
  webServer: [
    { command: 'npm run start --prefix ../gateway', url: `${gatewayUrl}/ready`,
      timeout: 120_000, reuseExistingServer: false,
      env: { DATABASE_URL: databaseUrl, PORT: gatewayPort, REDIS_URL: process.env.REDIS_URL || 'redis://127.0.0.1:6379',
        JWT_SECRET: process.env.JWT_SECRET || 'cloud-sentinel-e2e-only-secret-1234567890' } },
    { command: 'node .next/standalone/server.js', url: `${dashboardUrl}/login`,
      timeout: 120_000, reuseExistingServer: false,
      env: { PORT: dashboardPort, HOSTNAME: '127.0.0.1', BACKEND_URL: gatewayUrl } },
  ],
});
