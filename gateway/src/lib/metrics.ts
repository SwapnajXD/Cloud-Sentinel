import { RequestHandler } from 'express';
import { pool } from './database';

const requests = new Map<string, { count: number; seconds: number }>();
const methods = new Set(['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS']);
const statuses = ['queued', 'running', 'done', 'partial', 'error'];

// Use Express route patterns, never raw URLs, identifiers or user inputs.
export const observeRequests: RequestHandler = (req, res, next) => {
  if (req.path === '/metrics') { next(); return; }
  const start = process.hrtime.bigint();
  res.once('finish', () => {
    const method = methods.has(req.method) ? req.method : 'OTHER';
    const route = typeof req.route?.path === 'string' ? req.route.path : 'unmatched';
    const labels = `{method="${method}",route="${route}",status="${Math.floor(res.statusCode / 100)}xx"}`;
    const entry = requests.get(labels) || { count: 0, seconds: 0 };
    entry.count++;
    entry.seconds += Number(process.hrtime.bigint() - start) / 1e9;
    requests.set(labels, entry);
  });
  next();
};

export async function renderMetrics(): Promise<string> {
  const lines = [
    '# TYPE sentinel_gateway_http_requests_total counter',
    ...Array.from(requests, ([labels, value]) => `sentinel_gateway_http_requests_total${labels} ${value.count}`),
    '# TYPE sentinel_gateway_http_request_duration_seconds summary',
    ...Array.from(requests, ([labels, value]) => `sentinel_gateway_http_request_duration_seconds_count${labels} ${value.count}\nsentinel_gateway_http_request_duration_seconds_sum${labels} ${value.seconds}`),
    '# TYPE sentinel_gateway_uptime_seconds gauge',
    `sentinel_gateway_uptime_seconds ${process.uptime()}`,
    '# TYPE sentinel_gateway_postgres_up gauge',
  ];
  try {
    const result = await pool.query('SELECT status, count(*)::text AS count FROM audit_tasks GROUP BY status');
    const health = await pool.query(`SELECT
      (SELECT count(*) FROM worker_heartbeats WHERE updated_at > NOW() - INTERVAL '90 seconds') AS workers,
      (SELECT COALESCE(EXTRACT(EPOCH FROM NOW() - MIN(available_at)), 0) FROM audit_tasks WHERE status='queued' AND available_at<=NOW()) AS oldest`);
    const counts = new Map(result.rows.map(row => [row.status, Number(row.count)]));
    lines.push('sentinel_gateway_postgres_up 1', '# TYPE sentinel_scan_jobs gauge',
      ...statuses.map(status => `sentinel_scan_jobs{status="${status}"} ${counts.get(status) || 0}`),
      '# TYPE sentinel_workers_alive gauge', `sentinel_workers_alive ${Number(health.rows[0].workers)}`,
      '# TYPE sentinel_oldest_ready_job_seconds gauge', `sentinel_oldest_ready_job_seconds ${Number(health.rows[0].oldest)}`);
  } catch {
    lines.push('sentinel_gateway_postgres_up 0');
  }
  return lines.join('\n') + '\n';
}
