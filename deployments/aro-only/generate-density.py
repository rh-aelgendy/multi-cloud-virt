#!/usr/bin/env python3
"""Render credential-free RHEL density manifests; passwords are injected into live objects only."""
import json,pathlib
ROOT=pathlib.Path(__file__).resolve().parent
out=ROOT/'vms'/'density';out.mkdir(parents=True,exist_ok=True)
files=[]
for major in (9,10):
 for index in range(1,7):
  name=f'rhel{major}-density-{index:02}'
  cloud='''#cloud-config
users:
- name: demo
  groups: wheel
  sudo: ALL=(ALL) NOPASSWD:ALL
  shell: /bin/bash
  lock_passwd: false
write_files:
- path: /opt/aro-demo/app.py
  permissions: '0644'
  content: |
    import http.server,json,socket
    class Handler(http.server.BaseHTTPRequestHandler):
      def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Type','application/json')
        self.end_headers()
        self.wfile.write(json.dumps({'hostname':socket.gethostname(),'os':open('/etc/os-release').read(),'demo':'ARO CPU overcommit','vcpus':6,'cpuRequest':1.5}).encode())
    http.server.HTTPServer(('0.0.0.0',8080),Handler).serve_forever()
- path: /etc/systemd/system/aro-demo.service
  content: |
    [Unit]
    Description=ARO VM demo readiness
    After=network-online.target
    [Service]
    ExecStart=/usr/bin/python3 /opt/aro-demo/app.py
    Restart=always
    [Install]
    WantedBy=multi-user.target
runcmd:
- [systemctl, daemon-reload]
- [systemctl, enable, --now, qemu-guest-agent]
- [systemctl, enable, --now, aro-demo.service]
'''
  vm={'apiVersion':'kubevirt.io/v1','kind':'VirtualMachine','metadata':{'name':name,'namespace':'linux-vms-density','labels':{'demo':'aro-density','os-version':f'rhel{major}','owner':'team-x'},'annotations':{'demo.openshift.io/login-user':'demo'}},'spec':{'runStrategy':'RerunOnFailure','dataVolumeTemplates':[{'metadata':{'name':name+'-root'},'spec':{'sourceRef':{'kind':'DataSource','name':f'rhel{major}','namespace':'openshift-virtualization-os-images'},'storage':{'storageClassName':'anf','accessModes':['ReadWriteMany'],'volumeMode':'Filesystem','resources':{'requests':{'storage':'50Gi'}}}}}],'template':{'metadata':{'labels':{'app':name,'demo':'aro-density','os-version':f'rhel{major}'}},'spec':{'hostname':name,'nodeSelector':{'workload':'virt'},'topologySpreadConstraints':[{'maxSkew':1,'topologyKey':'kubernetes.io/hostname','whenUnsatisfiable':'DoNotSchedule','labelSelector':{'matchLabels':{'demo':'aro-density','os-version':f'rhel{major}'}}}],'domain':{'cpu':{'cores':6},'memory':{'guest':'2Gi'},'resources':{'requests':{'cpu':'1500m','memory':'2Gi'}},'devices':{'disks':[{'name':'root','disk':{'bus':'virtio'}},{'name':'cloudinit','disk':{'bus':'virtio'}}],'interfaces':[{'name':'default','masquerade':{},'model':'virtio'}]}},'networks':[{'name':'default','pod':{}}],'volumes':[{'name':'root','dataVolume':{'name':name+'-root'}},{'name':'cloudinit','cloudInitNoCloud':{'userData':cloud}}],'accessCredentials':[{'userPassword':{'source':{'secret':{'secretName':name+'-login'}},'propagationMethod':{'qemuGuestAgent':{}}}}],'readinessProbe':{'httpGet':{'path':'/ready.json','port':8080},'initialDelaySeconds':30,'periodSeconds':10}}}}}
  file=name+'.json';(out/file).write_text(json.dumps(vm,indent=2)+'\n');files.append(file)
(out/'kustomization.yaml').write_text('apiVersion: kustomize.config.k8s.io/v1beta1\nkind: Kustomization\nresources:\n'+''.join('- '+f+'\n' for f in files))
print('Rendered 6 RHEL 9 and 6 RHEL 10 VMs, with no passwords in source')
