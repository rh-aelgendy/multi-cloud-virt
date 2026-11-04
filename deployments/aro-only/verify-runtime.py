#!/usr/bin/env python3
"""Read-only runtime checks; report credential matches without exposing values."""
import base64
import collections
import json
import pathlib
import re
import subprocess

root = pathlib.Path(__file__).resolve().parent


def get(kind, name, namespace):
    result = subprocess.run(['oc', 'get', kind, name, '-n', namespace, '-o', 'json'],
                            capture_output=True, text=True)
    if result.returncode:
        return None
    return json.loads(result.stdout)


failed = []
hosts = collections.Counter()
files = sorted((root / 'vms/density').glob('*.json')) + [
    root / 'vms/windows-server/vm.json', root / 'vms/windows-vdi/vm.json']
for file in files:
    desired = json.loads(file.read_text())
    name, ns = desired['metadata']['name'], desired['metadata']['namespace']
    vm, vmi = get('vm', name, ns), get('vmi', name, ns)
    checks = {}
    if vm and vmi:
        conditions = {c['type']: c['status'] for c in vmi['status'].get('conditions', [])}
        checks['ready'] = conditions.get('Ready') == 'True'
        checks['agent'] = conditions.get('AgentConnected') == 'True'
        volumes = vm['spec']['template']['spec']['volumes']
        user_data = next((v['cloudInitNoCloud']['userData'] for v in volumes
                          if 'cloudInitNoCloud' in v), '')
        if name.startswith('rhel'):
            secret = get('secret', name + '-login', ns)
            username, key = 'demo', 'demo'
            checks['password-applied'] = conditions.get('AccessCredentialsSynchronized') == 'True'
            hosts[vmi['status'].get('nodeName', 'unscheduled')] += 1
        else:
            secret = get('secret', name + '-answer', ns)
            username = base64.b64decode(secret['data']['username']).decode() if secret else ''
            key = 'password'
        password = base64.b64decode(secret['data'][key]).decode() if secret else ''

        def value(key):
            match = re.search(r'^' + key + r':\s*(.+)$', user_data, re.MULTILINE)
            if not match:
                return ''
            try:
                return json.loads(match[1])
            except json.JSONDecodeError:
                return match[1].strip()

        checks['console-credentials'] = bool(password) and value('user') == username and value('password') == password
        guest = vmi['status'].get('guestOSInfo', {}).get('prettyName', 'unknown')
        print(ns + '/' + name, guest, ', '.join(k + '=' + str(v) for k, v in checks.items()))
    else:
        checks['exists'] = False
        print(ns + '/' + name, 'not ready for validation')
    failed.extend(name + ':' + key for key, ok in checks.items() if not ok)
print('Density VMs per host:', dict(hosts))
if failed:
    raise SystemExit('Pending/failed checks: ' + ', '.join(failed))
print('All runtime readiness and credential checks passed; no credential values logged.')
