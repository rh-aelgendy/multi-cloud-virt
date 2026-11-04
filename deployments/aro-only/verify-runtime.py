#!/usr/bin/env python3
"""Read-only runtime checks; report credential matches without exposing values."""
import base64
import argparse
import collections
import json
import math
import pathlib
import re
import subprocess

root = pathlib.Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--include-live', action='store_true', help='Also verify the temporary audience pair')
args = parser.parse_args()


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
if args.include_live:
    files += [root / 'vms/linux-live/vm.json', root / 'vms/windows-live/vm.json']
for file in files:
    desired = json.loads(file.read_text())
    name, ns = desired['metadata']['name'], desired['metadata']['namespace']
    vm, vmi = get('vm', name, ns), get('vmi', name, ns)
    checks = {}
    if vm and vmi:
        conditions = {c['type']: c['status'] for c in vmi['status'].get('conditions', [])}
        checks['ready'] = conditions.get('Ready') == 'True'
        checks['agent'] = conditions.get('AgentConnected') == 'True'
        checks['placement'] = vmi['spec'].get('nodeSelector', {}).get('workload') == 'virt'
        wanted = desired['spec']['template']['spec']['domain']
        actual = vmi['spec']['domain']
        cores = lambda domain: math.prod(domain.get('cpu', {}).get(k, 1) for k in ['cores', 'sockets', 'threads'])
        checks['vcpus'] = cores(wanted) == cores(actual)
        volumes = vm['spec']['template']['spec']['volumes']
        user_data = next((v['cloudInitNoCloud']['userData'] for v in volumes
                          if 'cloudInitNoCloud' in v), '')
        if name.startswith('rhel'):
            secret = get('secret', name + '-login', ns)
            username, key = 'demo', 'demo'
            checks['password-applied'] = conditions.get('AccessCredentialsSynchronized') == 'True'
            if ns == 'linux-vms-density':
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
        info = vmi['status'].get('guestOSInfo', {})
        guest = info.get('version', 'unknown') if info.get('id') == 'mswindows' else info.get('prettyName', 'unknown')
        expected_version = '2022' if name.startswith('winserver') else '11' if name.startswith('win11') else '10' if name.startswith('rhel10') else '9'
        checks['guest-version'] = str(info.get('versionId', '')).split('.')[0] == expected_version
        print(ns + '/' + name, guest, ', '.join(k + '=' + str(v) for k, v in checks.items()))
    else:
        checks['exists'] = False
        print(ns + '/' + name, 'not ready for validation')
    failed.extend(name + ':' + key for key, ok in checks.items() if not ok)
print('Density VMs per host:', dict(hosts))
if failed:
    raise SystemExit('Pending/failed checks: ' + ', '.join(failed))
print('All runtime readiness and credential checks passed; no credential values logged.')
