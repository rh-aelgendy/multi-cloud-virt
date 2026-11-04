#!/usr/bin/env python3
"""Rehearse/reset the ARO-only ACM scenarios without touching VM credentials or disks."""
import argparse,json,subprocess,time
NAMES=['demo-01-project-ownership','demo-02-vm-capacity','demo-03-golden-image-catalog']
p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['status','enforce','reset']);p.add_argument('--policy',action='append',choices=NAMES);a=p.parse_args();names=a.policy or NAMES

def oc(*args):return subprocess.check_output(['oc',*args],text=True)
def read(*args):return json.loads(oc(*args,'-o','json'))
def wait(check,desc):
 end=time.monotonic()+240
 while time.monotonic()<end:
  if check():return
  time.sleep(3)
 raise TimeoutError(desc)
def report():
 for n in names:
  x=read('get','policy',n,'-n','vm-demo-policies');print(n,x['spec']['remediationAction'],x.get('status',{}).get('compliant','Pending'))
if a.action=='status':report();raise SystemExit()
if a.action=='enforce' and NAMES[2] in names:
 ds=read('get','datasource','win11-dev-v1-0-0','-n','image-factory')
 if not any(c['type']=='Ready' and c['status']=='True' for c in ds['status']['conditions']):raise SystemExit('Require a real Ready golden image before catalog enforcement')
mode='enforce' if a.action=='enforce' else 'inform'
for n in names:oc('patch','policy',n,'-n','vm-demo-policies','--type=merge','-p',json.dumps({'spec':{'remediationAction':mode}}))
if a.action=='enforce':wait(lambda:all(read('get','policy',n,'-n','vm-demo-policies').get('status',{}).get('compliant')=='Compliant' for n in names),'Policies did not become compliant')
else:
 wait(lambda:all(read('get','configurationpolicy',n,'-n','acm-hub-aro')['spec']['remediationAction']=='inform' for n in names),'Inform has not propagated; no resources reset')
 if NAMES[0] in names:
  for ns in ['linux-vms-prod','windows-vms-vdi']:
   labels=read('get','namespace',ns)['metadata'].get('labels',{})
   keys=[k+'-' for k in ['demo.openshift.io/owner','demo.openshift.io/cost-center'] if k in labels]
   if keys:oc('label','namespace',ns,*keys)
 if NAMES[1] in names:oc('delete','resourcequota','demo-vm-capacity','-n','vm-governance-lab','--ignore-not-found')
 if NAMES[2] in names:
  raw=oc('get','datasource','win11-dev-v1-0-0','-n','image-factory','--ignore-not-found','-o','json')
  if raw:
   labels=json.loads(raw)['metadata'].get('labels',{});keys=[k+'-' for k in ['demo.openshift.io/catalog-owner','demo.openshift.io/lifecycle'] if k in labels]
   if keys:oc('label','datasource','win11-dev-v1-0-0','-n','image-factory',*keys)
 wait(lambda:all(read('get','policy',n,'-n','vm-demo-policies').get('status',{}).get('compliant')=='NonCompliant' for n in names),'Policies did not reset to NonCompliant')
report()
