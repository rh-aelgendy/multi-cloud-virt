#!/usr/bin/env python3
import copy,json,pathlib
root=pathlib.Path(__file__).resolve().parent;repo=root.parents[1]
board=json.loads((repo/'observability/dashboard.json').read_text());board['metadata']['name']='aro-vm-right-sizing';config=board['spec']['config'];config['display']['name']='ARO VMs — Right-sizing and host overcommit';config['display']['description']='Actual VM allocation, scheduling requests and utilization on the ARO Boost workers. Candidate flags are a demo heuristic, separate from ACM native recommendations. CPU overcommit is assigned vCPU exceeding worker allocatable CPU; it does not mean CPU saturation. Memory remains fully reserved.'
regex='linux-vms-prod|linux-vms-density|windows-vms-vdi|windows-vms-prod|image-factory'
for p in config['panels'].values():
 for q in p['spec']['queries']:
  s=q['spec']['plugin']['spec'];s['query']=s['query'].replace('linux-vms-prod|windows-vms-vdi|team-x',regex)
# Builder guests are transient and are not steady-state right-sizing candidates.
for q in config['panels']['4']['spec']['queries']:q['spec']['plugin']['spec']['query']=q['spec']['plugin']['spec']['query'].replace(regex,regex.replace('|image-factory',''))
base=copy.deepcopy(config['panels']['0'])
assigned='count by (cluster,node) (max by (cluster,node,namespace,name,id) (kubevirt_vmi_vcpu_seconds_total{namespace=~"'+regex+'"}))'
capacity='max by (cluster,node) (kube_node_status_allocatable{resource="cpu",node=~"vms-worker-.*"})'
reserved='sum by (cluster,node) (max by (cluster,node,namespace,pod,container) (kube_pod_container_resource_requests{namespace=~"'+regex+'",container="compute",resource="cpu"}))'
used='sum by (cluster,node) (max by (cluster,node,namespace,name) (rate(kubevirt_vmi_cpu_usage_seconds_total{namespace=~"'+regex+'"}[5m])))'
entries=[('Per host: assigned vCPU versus allocatable CPU',[(assigned,'Assigned vCPU'),(capacity,'Allocatable CPU')]),('Per host: requested versus consumed CPU (cores)',[(reserved,'Requested CPU'),(used,'Consumed CPU')]),('Per host: assigned vCPU / allocatable CPU',[(f'({assigned}) / ({capacity})','Overcommit ratio')]),('Per host: running VM count', [('count by (cluster,node) (max by (cluster,node,namespace,name) (kubevirt_vmi_info{namespace=~"'+regex+'",phase="running"}))','Running VMs')])]
for i,(title,queries) in enumerate(entries,8):
 p=copy.deepcopy(base);p['spec']['display']['name']=title;template=p['spec']['queries'][0];p['spec']['queries']=[]
 for expr,label in queries:
  q=copy.deepcopy(template);q['spec']['plugin']['spec']['query']=expr;q['spec']['plugin']['spec']['seriesNameFormat']=label+' — {{node}}';p['spec']['queries'].append(q)
 config['panels'][str(i)]=p;config['layouts'][0]['spec']['items'].append({'x':i%2*12,'y':i//2*8,'width':12,'height':8,'content':{'$ref':'#/spec/panels/'+str(i)}})
host='label_replace((sum by (cluster,instance) (max by (cluster,instance,cpu,mode) (rate(node_cpu_seconds_total{mode!~"idle|iowait"}[5m])))) * on (cluster,instance) group_left(nodename) (max by (cluster,instance,nodename) (node_uname_info{nodename=~"vms-worker-.*"})), "node", "$1", "nodename", "(.*)")'
p=copy.deepcopy(base);p['spec']['display']['name']='Per host: busy CPU cores across all node workloads';p['spec']['queries']=p['spec']['queries'][:1];p['spec']['queries'][0]['spec']['plugin']['spec']['query']=host;p['spec']['queries'][0]['spec']['plugin']['spec']['seriesNameFormat']='Busy CPU — {{node}}';config['panels']['12']=p;config['layouts'][0]['spec']['items'].append({'x':0,'y':48,'width':24,'height':8,'content':{'$ref':'#/spec/panels/12'}})
(root/'dashboard.json').write_text(json.dumps(board,indent=2)+'\n')
scrape=json.loads((repo/'observability/scrapeconfig.json').read_text())
scrape['metadata']['name']='aro-vm-metrics';scrape['spec']['jobName']='aro-vm-metrics';scrape['spec']['params']['match[]']=[s.replace('linux-vms-prod|windows-vms-vdi|team-x',regex) for s in scrape['spec']['params']['match[]']]+['{__name__="kube_node_status_allocatable",node=~"vms-worker-.*"}','{__name__="kube_pod_container_resource_requests",container="compute",namespace=~"'+regex+'"}']
scrape['spec']['params']['match[]']+=['{__name__="node_cpu_seconds_total"}','{__name__="node_uname_info",nodename=~"vms-worker-.*"}']
(root/'scrapeconfig.json').write_text(json.dumps(scrape,indent=2)+'\n')
print('Rendered ARO-only VM dashboard and scoped metrics scrape')
