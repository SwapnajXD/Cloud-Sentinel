"""Optional internal Prometheus endpoint for a single worker process."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os
import threading
import time

_lock = threading.Lock()
_results = {status: 0 for status in ('ok', 'error', 'stale')}
_duration = 0.0
_started = time.monotonic()


def observe_attempt(status, duration):
    global _duration
    with _lock:
        _results[status] += 1
        _duration += duration


def render_metrics():
    with _lock:
        lines = ['# TYPE sentinel_worker_scan_attempts_total counter']
        lines.extend(f'sentinel_worker_scan_attempts_total{{outcome="{status}"}} {count}'
                     for status, count in _results.items())
        lines.extend(['# TYPE sentinel_worker_scan_duration_seconds summary',
                      f'sentinel_worker_scan_duration_seconds_count {sum(_results.values())}',
                      f'sentinel_worker_scan_duration_seconds_sum {_duration}'])
    heartbeat = Path(os.getenv('WORKER_HEARTBEAT_FILE', '/tmp/sentinel-worker-heartbeat'))
    try:
        age = max(0, time.time() - heartbeat.stat().st_mtime)
    except FileNotFoundError:
        age = float('inf')
    lines.extend(['# TYPE sentinel_worker_heartbeat_age_seconds gauge',
                  f'sentinel_worker_heartbeat_age_seconds {age if age != float("inf") else "+Inf"}',
                  '# TYPE sentinel_worker_uptime_seconds gauge',
                  f'sentinel_worker_uptime_seconds {time.monotonic() - _started}'])
    return '\n'.join(lines) + '\n'


class MetricsHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != '/metrics':
            self.send_error(404)
            return
        body = render_metrics().encode()
        self.send_response(200)
        self.send_header('Content-Type', 'text/plain; version=0.0.4; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        pass


def start_metrics_server(port):
    server = ThreadingHTTPServer(('0.0.0.0', port), MetricsHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
