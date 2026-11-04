#!/usr/bin/env python3
"""Create a presenter from a Ready golden source; credentials remain only in live Kubernetes objects."""
import argparse,base64,json,pathlib,subprocess
p=argparse.ArgumentParser(description=__doc__);p.add_argument('kind',choices=['server','win11']);a=p.parse_args();root=pathlib.Path(__file__).resolve().parent
vm=json.loads((root/'vms'/('windows-server' if a.kind=='server' else 'windows-vdi')/'vm.json').read_text());ns=vm['metadata']['namespace'];name=vm['metadata']['name']
def oc(*args,obj=None):
 r=subprocess.run(['oc',*args],input=json.dumps(obj) if obj else None,capture_output=True,text=True)
 if r.returncode:raise RuntimeError('Kubernetes request failed (credential-bearing details withheld)')
 return r.stdout
if oc('get','vm',name,'-n',ns,'--ignore-not-found','-o','name').strip():print('Preserved existing VM: '+ns+'/'+name);raise SystemExit()
source=vm['spec']['dataVolumeTemplates'][0]['spec']['sourceRef'];ds=json.loads(oc('get','datasource',source['name'],'-n',source['namespace'],'-o','json'))
if not any(x['type']=='Ready' and x['status']=='True' for x in ds.get('status',{}).get('conditions',[])):raise SystemExit('Require a real Ready golden source')
secret=next(v['sysprep']['secret']['name'] for v in vm['spec']['template']['spec']['volumes'] if 'sysprep' in v);data=json.loads(oc('get','secret',secret,'-n',ns,'-o','json'))['data'];username=base64.b64decode(data['username']).decode();password=base64.b64decode(data['password']).decode()
vm['spec']['template']['spec']['volumes'].append({'name':'console-login-display','cloudInitNoCloud':{'userData':'#cloud-config\nuser: '+json.dumps(username)+'\npassword: '+json.dumps(password)+'\nchpasswd:\n  expire: false\n'}})
oc('create','-f','-',obj=vm)
network=root/'vms'/'windows-server'/'network.json'
if a.kind=='server':oc('apply','-f',str(network))
print('Created presenter '+ns+'/'+name+' with matching console credentials (values withheld)')
