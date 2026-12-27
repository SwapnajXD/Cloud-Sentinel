import { cpSync, existsSync, mkdirSync } from 'node:fs';
import { createServer } from 'node:net';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

if (!existsSync('.next/standalone/server.js')) {
  throw new Error('Build the dashboard before running the browser smoke test.');
}

mkdirSync('.next/standalone/.next', { recursive: true });
cpSync('.next/static', '.next/standalone/.next/static', { recursive: true, force: true });
if (existsSync('public')) {
  cpSync('public', '.next/standalone/public', { recursive: true, force: true });
}

// Hold both OS-assigned ports simultaneously so they cannot be identical.
function reservePort() {
  return new Promise((resolve, reject) => {
    const server = createServer();
    server.once('error', reject);
    server.listen(0, () => resolve(server));
  });
}

const servers = await Promise.all([reservePort(), reservePort()]);
const [gatewayPort, dashboardPort] = servers.map(server => String(server.address().port));
await Promise.all(servers.map(server => new Promise((resolve, reject) => {
  server.close(error => error ? reject(error) : resolve());
})));

const cli = fileURLToPath(new URL('../node_modules/@playwright/test/cli.js', import.meta.url));
const result = spawnSync(process.execPath, [cli, 'test', ...process.argv.slice(2)], {
  stdio: 'inherit',
  env: { ...process.env, E2E_GATEWAY_PORT: gatewayPort, E2E_DASHBOARD_PORT: dashboardPort },
});
if (result.error) throw result.error;
process.exitCode = result.status ?? 1;
