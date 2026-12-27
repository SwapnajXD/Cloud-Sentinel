#!/usr/bin/env python3
"""Create or update Cloud-Sentinel's dedicated data source and dashboard."""
import json
import os
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
DATASOURCE_UID = 'sentinel-prometheus'
DATASOURCE_NAME = 'Cloud-Sentinel Prometheus'
DASHBOARD_UID = 'sentinel-operations'
DASHBOARD_TITLE = 'Cloud-Sentinel Operations'


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def read_settings():
    values = {}
    env_file = ROOT / 'infra/.env'
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            key, value = line.split('=', 1)
            values[key.strip()] = value.strip().strip('"\'')
    values.update(os.environ)
    return values


def grafana_connection(values):
    required = ('GRAFANA_URL', 'GRAFANA_API_TOKEN')
    missing = [key for key in required if not values.get(key)]
    if missing:
        raise ValueError('Configure ' + ', '.join(missing) + ' in infra/.env.')
    grafana_url = urlsplit(values['GRAFANA_URL'])
    if grafana_url.scheme not in ('http', 'https') or not grafana_url.hostname or grafana_url.username or grafana_url.password or grafana_url.query or grafana_url.fragment:
        raise ValueError('GRAFANA_URL must be an HTTP(S) server URL without credentials or query parameters.')
    return values['GRAFANA_URL'].rstrip('/'), values['GRAFANA_API_TOKEN']


def settings():
    values = read_settings()
    base_url, token = grafana_connection(values)
    missing = [key for key in ('PROMETHEUS_BIND_ADDRESS', 'PROMETHEUS_DATASOURCE_PASSWORD') if not values.get(key)]
    if missing:
        raise ValueError('Configure ' + ', '.join(missing) + ' in infra/.env.')
    address = values['PROMETHEUS_BIND_ADDRESS']
    if address in ('127.0.0.1', 'localhost', '0.0.0.0', '::', '::1'):
        raise ValueError('Use a private address reachable from your remote Grafana server.')
    port = int(values.get('PROMETHEUS_HOST_PORT') or '9090')
    if not 1 <= port <= 65535:
        raise ValueError('PROMETHEUS_HOST_PORT must be a valid TCP port.')
    host = f'[{address}]' if ':' in address else address
    return base_url, token, f'http://{host}:{port}', values['PROMETHEUS_DATASOURCE_PASSWORD']


def grafana_client(base_url, token, extra_headers=None):
    opener = build_opener(NoRedirect())

    def request(method, path, payload=None, allow_missing=False):
        data = json.dumps(payload).encode() if payload is not None else None
        req = Request(base_url + path, data=data, method=method, headers={
            'Authorization': 'Bearer ' + token,
            'Accept': 'application/json',
            'Content-Type': 'application/json',
            **(extra_headers or {}),
        })
        try:
            with opener.open(req, timeout=15) as response:
                body = response.read()
                return json.loads(body) if body else {}
        except HTTPError as error:
            if allow_missing and error.code == 404:
                return None
            raise RuntimeError(f'Grafana returned HTTP {error.code} for {method} {path}.') from None
        except URLError:
            raise RuntimeError('Could not reach Grafana. Check the private network connection and URL.') from None

    return request


def main():
    base_url, token, prometheus_url, password = settings()
    request = grafana_client(base_url, token)
    source_path = f'/api/datasources/uid/{DATASOURCE_UID}'
    existing_source = request('GET', source_path, allow_missing=True)
    if existing_source and (existing_source.get('name') != DATASOURCE_NAME or existing_source.get('type') != 'prometheus'):
        raise RuntimeError('The intended data source UID already belongs to another integration.')
    existing_dashboard = request('GET', f'/api/dashboards/uid/{DASHBOARD_UID}', allow_missing=True)
    if existing_dashboard and existing_dashboard.get('dashboard', {}).get('title') != DASHBOARD_TITLE:
        raise RuntimeError('The intended dashboard UID already belongs to another integration.')

    datasource = {
        'uid': DATASOURCE_UID, 'name': DATASOURCE_NAME, 'type': 'prometheus',
        'access': 'proxy', 'url': prometheus_url, 'isDefault': False,
        'basicAuth': True, 'basicAuthUser': 'sentinel',
        'secureJsonData': {'basicAuthPassword': password},
    }
    if existing_source:
        request('PUT', source_path, datasource)
    else:
        request('POST', '/api/datasources', datasource)

    dashboard = json.loads((ROOT / 'infra/monitoring/grafana/dashboards/operations.json').read_text())
    dashboard.pop('__inputs', None)
    dashboard.pop('__requires', None)
    for panel in dashboard['panels']:
        panel['datasource']['uid'] = DATASOURCE_UID
    dashboard['id'] = existing_dashboard['dashboard']['id'] if existing_dashboard else None
    if existing_dashboard:
        dashboard['version'] = existing_dashboard['dashboard']['version']
    request('POST', '/api/dashboards/db', {'dashboard': dashboard, 'overwrite': bool(existing_dashboard)})
    print('Cloud-Sentinel data source and dashboard configured.')
    health = request('GET', source_path + '/health')
    if health.get('status', '').upper() != 'OK':
        raise RuntimeError('Grafana created the integration, but its Prometheus health check failed. Verify access from the Grafana host.')
    print('Grafana can query Cloud-Sentinel Prometheus.')
    print(f'Dashboard: {base_url}/d/{DASHBOARD_UID}/cloud-sentinel-operations')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, RuntimeError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
