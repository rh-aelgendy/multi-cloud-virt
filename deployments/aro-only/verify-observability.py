#!/usr/bin/env python3
"""Query the actual ACM backend; require populated host panels and pilot history."""
import argparse
import json
import pathlib
import subprocess

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--require-candidates', action='store_true')
a = p.parse_args()
board = json.loads((pathlib.Path(__file__).parent / 'dashboard.json').read_text())
results = {}
for index, panel in board['spec']['config']['panels'].items():
    for n, query in enumerate(panel['spec']['queries']):
        expr = query['spec']['plugin']['spec']['query']
        response = subprocess.run([
            'oc', 'exec', '-n', 'open-cluster-management-observability',
            'deployment/observability-thanos-query', '--', 'curl', '-fsSG',
            'http://localhost:9090/api/v1/query', '--data-urlencode', 'query=' + expr],
            capture_output=True, text=True, check=True)
        value = json.loads(response.stdout)
        if value['status'] != 'success':
            raise SystemExit('PromQL failed: ' + panel['spec']['display']['name'])
        results[index, n] = value['data']['result']
        print(panel['spec']['display']['name'], 'query', n, 'series', len(results[index, n]))
missing = [(i, n) for (i, n), rows in results.items() if not rows]
if missing:
    raise SystemExit('Telemetry still missing: ' + str(missing))
for name in ['rhel9-density-01', 'rhel10-density-01']:
    rows = [x for x in results['4', 0] if x['metric'].get('name') == name]
    candidate = len(rows) == 1 and float(rows[0]['value'][1]) == 1
    print(name, 'right-sizing candidate:', candidate)
    if a.require_candidates and not candidate:
        raise SystemExit('Wait for actual idle CPU/memory history before presenting candidates')
for metric in ['cpu_request', 'cpu_recommendation', 'memory_recommendation']:
    expr = 'max_over_time(acm_rs_vm:namespace:' + metric + '{namespace="linux-vms-density"}[1d])'
    response = subprocess.run([
        'oc', 'exec', '-n', 'open-cluster-management-observability',
        'deployment/observability-thanos-query', '--', 'curl', '-fsSG',
        'http://localhost:9090/api/v1/query', '--data-urlencode', 'query=' + expr],
        capture_output=True, text=True, check=True)
    rows = json.loads(response.stdout)['data']['result']
    values = {row['metric'].get('name'): row['value'][1] for row in rows}
    pilots = ['rhel9-density-01', 'rhel10-density-01']
    print('Native ACM', metric, {name: values.get(name) for name in pilots})
    if a.require_candidates and not all(name in values for name in pilots):
        raise SystemExit('Native recommendation history has not arrived for both pilots')
print('All ARO dashboard queries returned actual telemetry.')
