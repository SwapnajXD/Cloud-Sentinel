#!/usr/bin/env python3
"""Configure only the Cloud-Sentinel alert folder and its operational rules."""
import sys
from urllib.parse import urlencode
from connect_homelab_grafana import DATASOURCE_UID, DASHBOARD_UID, grafana_client, grafana_connection, read_settings

FOLDER_UID = 'cloud-sentinel-observability'
FOLDER_TITLE = 'Cloud-Sentinel'
GROUP = 'cloud-sentinel-operations'
RULES = [
    ('sentinel-gateway-unavailable', 'Cloud-Sentinel gateway unavailable',
     'max(up{job="gateway"} == bool 0) or max(absent(up{job="gateway"}))',
     '2m', 'critical', 'Gateway scrape unavailable', 1),
    ('sentinel-database-unavailable', 'Cloud-Sentinel PostgreSQL unavailable',
     'max(sentinel_gateway_postgres_up == bool 0)',
     '2m', 'critical', 'PostgreSQL unavailable to the gateway', 10),
    ('sentinel-no-workers', 'Cloud-Sentinel no live workers',
     'max(sentinel_workers_alive) == bool 0',
     '2m', 'critical', 'No live scan worker heartbeats', 5),
    ('sentinel-queue-delayed', 'Cloud-Sentinel scan queue delayed',
     'max(sentinel_oldest_ready_job_seconds) > bool 600',
     '5m', 'warning', 'A ready scan has waited more than ten minutes', 4),
    ('sentinel-worker-scrape', 'Cloud-Sentinel worker telemetry unavailable',
     'max(up{job="worker"} == bool 0) or max(absent(up{job="worker"}))',
     '2m', 'warning', 'One or more worker scrape targets are unavailable', 9),
    ('sentinel-worker-stale', 'Cloud-Sentinel worker heartbeat stale',
     'max(sentinel_worker_heartbeat_age_seconds) > bool 90',
     '2m', 'warning', 'A worker heartbeat is older than 90 seconds', 9),
    ('sentinel-gateway-5xx', 'Cloud-Sentinel gateway elevated 5xx rate',
     '(sum(rate(sentinel_gateway_http_requests_total{status="5xx"}[5m])) or (0 * sum(up{job="gateway"} == 1))) > bool 0.05',
     '5m', 'warning', 'Gateway server errors exceed three responses per minute', 2),
]


def alert_rule(definition, receiver, org_id):
    uid, title, expr, duration, severity, summary, panel_id = definition
    gateway = uid == 'sentinel-gateway-unavailable'
    return {
        'uid': uid, 'title': title, 'folderUID': FOLDER_UID, 'ruleGroup': GROUP, 'orgId': org_id,
        'condition': 'B', 'for': duration, 'isPaused': False,
        'noDataState': 'NoData' if gateway else 'OK',
        'execErrState': 'Error' if gateway else 'OK',
        'labels': {'project': 'cloud-sentinel', 'environment': 'local', 'severity': severity},
        'annotations': {'summary': summary, '__dashboardUid__': DASHBOARD_UID, '__panelId__': str(panel_id)},
        'notification_settings': {'receiver': receiver},
        'data': [
            {'refId': 'A', 'queryType': '', 'relativeTimeRange': {'from': 300, 'to': 0},
             'datasourceUid': DATASOURCE_UID,
             'model': {'expr': expr, 'instant': True, 'intervalMs': 15000, 'maxDataPoints': 1000, 'refId': 'A'}},
            {'refId': 'B', 'queryType': '', 'relativeTimeRange': {'from': 0, 'to': 0},
             'datasourceUid': '__expr__',
             'model': {'refId': 'B', 'type': 'classic_conditions', 'intervalMs': 1000, 'maxDataPoints': 43200,
                       'conditions': [{'type': 'query', 'evaluator': {'type': 'gt', 'params': [0]},
                                       'operator': {'type': 'and'}, 'query': {'params': ['A']},
                                       'reducer': {'type': 'last', 'params': []}}]}},
        ],
    }


def main():
    values = read_settings()
    base_url, token = grafana_connection(values)
    receiver = values.get('GRAFANA_ALERT_RECEIVER')
    if not receiver:
        raise ValueError('Set GRAFANA_ALERT_RECEIVER to an existing Grafana contact point in infra/.env.')
    request = grafana_client(base_url, token, {'X-Disable-Provenance': 'true'})
    contact_points = request('GET', '/api/v1/provisioning/contact-points')
    if not any(point.get('name') == receiver for point in contact_points):
        raise ValueError('The configured Grafana contact point does not exist.')
    source = request('GET', f'/api/datasources/uid/{DATASOURCE_UID}')
    if source.get('type') != 'prometheus':
        raise ValueError('Cloud-Sentinel Prometheus data source is not configured.')
    # Check the exact alert queries before changing Grafana rules.
    for definition in RULES:
        result = request('GET', f'/api/datasources/proxy/uid/{DATASOURCE_UID}/api/v1/query?' + urlencode({'query': definition[2]}))
        if result.get('status') != 'success':
            raise RuntimeError(f'Prometheus query failed for {definition[1]}.')
        print(f'{definition[1]}: query verified')

    folder_path = f'/api/folders/{FOLDER_UID}'
    folder = request('GET', folder_path, allow_missing=True)
    if folder and folder.get('title') != FOLDER_TITLE:
        raise RuntimeError('The intended alert folder UID belongs to another integration.')
    existing_rules = request('GET', '/api/v1/provisioning/alert-rules')
    for definition in RULES:
        existing = next((rule for rule in existing_rules if rule.get('uid') == definition[0]), None)
        if existing and (existing.get('folderUID') != FOLDER_UID or existing.get('title') != definition[1]):
            raise RuntimeError('An intended alert UID belongs to another integration.')
    if not folder:
        request('POST', '/api/folders', {'uid': FOLDER_UID, 'title': FOLDER_TITLE})
    existing_uids = {rule['uid'] for rule in existing_rules}
    for definition in RULES:
        rule = alert_rule(definition, receiver, source.get('orgId', 1))
        if rule['uid'] in existing_uids:
            request('PUT', f"/api/v1/provisioning/alert-rules/{rule['uid']}", rule)
        else:
            request('POST', '/api/v1/provisioning/alert-rules', rule)
    print(f'Configured {len(RULES)} Cloud-Sentinel alert rules.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, RuntimeError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
