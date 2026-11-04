#!/usr/bin/env python3
"""Prepare unique Secret-backed demo passwords and console fields only in Kubernetes."""
import argparse,base64,json,pathlib,re,secrets,subprocess
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--pilot',action='store_true',help='Create only RHEL9/10 density-01 pilot VMs');p.add_argument('--inject-existing',action='store_true',help='Refresh console fields on existing density VMs');p.add_argument('--create',action='store_true',help='Create any absent density VMs with their initial console fields');a=p.parse_args()
root=pathlib.Path(__file__).resolve().parent

def oc(*args,obj=None):
 r=subprocess.run(['oc',*args],input=json.dumps(obj) if obj else None,capture_output=True,text=True)
 if r.returncode:raise RuntimeError('Kubernetes request failed (credential-bearing details withheld): '+args[0])
 return r.stdout
for f in sorted((root/'vms'/'density').glob('*.json')):
 vm=json.loads(f.read_text());ns=vm['metadata']['namespace'];name=vm['metadata']['name'];secret=name+'-login'
 raw=oc('get','secret',secret,'-n',ns,'--ignore-not-found','-o','json')
 if raw:password=base64.b64decode(json.loads(raw)['data']['demo']).decode()
 else:
  password=secrets.token_urlsafe(24)+'Aa1!'
  oc('create','-f','-',obj={'apiVersion':'v1','kind':'Secret','metadata':{'name':secret,'namespace':ns,'labels':{'demo':'aro-density'}},'stringData':{'demo':password}})
 if a.pilot and not name.endswith('-01'):continue
 if a.inject_existing:
  raw=oc('get','vm',name,'-n',ns,'--ignore-not-found','-o','json')
  if not raw:continue
  live=json.loads(raw);volumes=live['spec']['template']['spec']['volumes']
 else:volumes=vm['spec']['template']['spec']['volumes']
 source=next(v['cloudInitNoCloud'] for v in volumes if 'cloudInitNoCloud' in v)
 data=re.sub(r'^(user|password):[^\n]*\n?','',source['userData'],flags=re.MULTILINE)
 if '\nchpasswd:' not in data:data+='\nchpasswd:\n  expire: false\n'
 source['userData']=data.rstrip()+'\nuser: demo\npassword: '+json.dumps(password)+'\n'
 if a.inject_existing:
  patch=[{'op':'test','path':'/metadata/resourceVersion','value':live['metadata']['resourceVersion']},{'op':'replace','path':'/spec/template/spec/volumes','value':volumes}]
  r=subprocess.run(['oc','patch','vm',name,'-n',ns,'--type=json','--patch-file=/dev/stdin'],input=json.dumps(patch),capture_output=True,text=True)
  if r.returncode:raise RuntimeError('Console-field update failed; credential-bearing output withheld')
 elif a.pilot or a.create:
  existing=oc('get','vm',name,'-n',ns,'--ignore-not-found','-o','name')
  if not existing.strip():oc('create','-f','-',obj=vm)
 print('Credentials prepared: '+ns+'/'+name+'; values not logged')
