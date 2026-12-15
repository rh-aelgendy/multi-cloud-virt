#!/usr/bin/env python3
"""Bootstrap demo VMs with unique credentials before GitOps adopts them."""
import base64
import json
from pathlib import Path
import secrets
import subprocess

def oc(*args, obj=None):
    return subprocess.check_output(
        ['oc', *args], input=json.dumps(obj).encode() if obj is not None else None,
        stderr=subprocess.PIPE)

for path in sorted((Path(__file__).parent / 'vms').glob('*.yaml')):
    vm = json.loads(oc('create', '--dry-run=client', '-f', str(path), '-o', 'json'))
    name, ns = vm['metadata']['name'], vm['metadata']['namespace']
    current = json.loads(oc('get', 'vm', name, '-n', ns, '--ignore-not-found', '-o', 'json') or b'null')
    secret_name = name + '-login'
    secret = json.loads(oc('get', 'secret', secret_name, '-n', ns, '--ignore-not-found', '-o', 'json') or b'null')
    if secret:
        password = base64.b64decode(secret['data']['demo']).decode()
    else:
        if current:
            raise SystemExit('Existing VM has no login Secret. Refusing to replace its credentials.')
        password = secrets.token_urlsafe(24)
        oc('create', '-f', '-', obj={
            'apiVersion': 'v1', 'kind': 'Secret',
            'metadata': {'name': secret_name, 'namespace': ns},
            'stringData': {'demo': password}})
    if current:
        print(name + ': preserved existing VM and login Secret')
        continue
    for volume in vm['spec']['template']['spec']['volumes']:
        if volume['name'] == 'cloudinit':
            volume['cloudInitNoCloud']['userData'] += (
                'password: ' + password + '\n'
                'chpasswd:\n  expire: false\n'
                'ssh_pwauth: true\n')
    oc('create', '-f', '-', obj=vm)
    print(name + ': created with unique login and console credential display')
