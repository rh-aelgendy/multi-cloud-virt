"""Lab-only display reconciliation: named login Secrets -> approved live VM fields.
Passwords are intentionally readable to VM readers, per demo approval. Never log them.
"""
import base64,json,re,subprocess,time
NAMESPACES=['linux-vms-density','linux-vms-prod','windows-vms-vdi','windows-vms-prod']
def oc(*args,obj=None):
 p=subprocess.run(['oc',*args],input=json.dumps(obj) if obj is not None else None,capture_output=True,text=True,timeout=30)
 if p.returncode:raise RuntimeError('Kubernetes request failed (details withheld)')
 return p.stdout

def reconcile(vm):
 ns=vm['metadata']['namespace'];name=vm['metadata']['name'];spec=vm['spec']['template']['spec'];volumes=spec['volumes']
 if not re.fullmatch(r'(rhel(?:9|10)-density-0[1-6]|rhel9-gitops-01|win11-dev-01|win11-gitops-01|winserver2022-demo-01)',name):return
 secret=next((v['sysprep']['secret']['name'] for v in volumes if 'sysprep' in v),None);username='demo';key='password'
 if secret is None:
  secret=next((a['userPassword']['source']['secret']['secretName'] for a in spec.get('accessCredentials',[]) if 'userPassword' in a),None);key='demo'
 if secret is None:return
 raw=oc('get','secret',secret,'-n',ns,'--ignore-not-found','-o','json')
 if not raw:return
 data=json.loads(raw)['data'];password=base64.b64decode(data[key]).decode()
 if 'username' in data:username=base64.b64decode(data['username']).decode()
 source=next((v.get('cloudInitNoCloud',v.get('cloudInitConfigDrive')) for v in volumes if 'cloudInitNoCloud' in v or 'cloudInitConfigDrive' in v),None)
 if source is None:
  source={'userData':'#cloud-config\n'};volumes.append({'name':'console-login-display','cloudInitNoCloud':source})
 original=source.get('userData','#cloud-config\n')
 if '\nuser: '+json.dumps(username)+'\npassword: '+json.dumps(password)+'\n' in original:return
 text=re.sub(r'^(user|password):[^\n]*\n?','',original,flags=re.MULTILINE).rstrip()+'\n'
 if not re.search(r'^chpasswd:',text,re.MULTILINE):text+='chpasswd:\n  expire: false\n'
 source['userData']=text+'user: '+json.dumps(username)+'\npassword: '+json.dumps(password)+'\n'
 patch=[{'op':'test','path':'/metadata/resourceVersion','value':vm['metadata']['resourceVersion']},{'op':'replace','path':'/spec/template/spec/volumes','value':volumes}]
 oc('patch','vm',name,'-n',ns,'--type=json','--patch-file=/dev/stdin',obj=patch)
 print('Synchronized console display: '+ns+'/'+name,flush=True)
while True:
 for ns in NAMESPACES:
  try:
   for vm in json.loads(oc('get','vm','-n',ns,'-o','json'))['items']:
    try:reconcile(vm)
    except Exception:print('Credential display reconcile deferred: '+ns+'/'+vm['metadata']['name'],flush=True)
  except Exception:print('Namespace reconcile deferred: '+ns,flush=True)
 time.sleep(15)
