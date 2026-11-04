# ARO demo: 15-minute console walkthrough

Use the OpenShift/ACM console. Setup is already declarative; the live step is creating a new pair of VMs from existing bootable sources.

| Time | Screen | Point to show |
| --- | --- | --- |
| 0–3 min | Pipelines → project `image-factory` | Windows install → customization → guest validation → observed Sysprep shutdown → local golden source → cleanup. Open successful runs and their task logs/results. |
| 3–5 min | Virtualization → `windows-vms-vdi` → `win11-dev-01` | Copy Guest login credentials, log in, open **Team X - VS Code**, inspect `hello.ps1` and the **Team X Developer Desktop/Welcome.html** page. |
| 5–8 min | GitOps / Import YAML | Deploy the live ApplicationSet below. Watch two Applications and independent RHEL 9/Windows 11 VMs appear. |
| 8–11 min | ACM Governance → `vm-demo-policies` | Change a policy from Inform to Enforce. Watch its actual resource change and status become Compliant. |
| 11–15 min | Observe → Dashboards | Show idle oversized guests, assigned versus requested CPU, and guest vCPU exceeding host allocatable CPU without host saturation. |

## Deploy VMs live

1. In the OpenShift console select **Administrator → + → Import YAML** (or **Search → ApplicationSet → Create**).
2. Paste the contents of [`live-applicationset.json`](live-applicationset.json). Its namespace is `openshift-gitops`; click **Create**.
3. In GitOps, open `aro-live-rhel9` and `aro-live-win11`. Both target this ARO cluster. Wait for **Synced / Healthy**.
4. Open `linux-vms-prod/rhel9-gitops-01` and `windows-vms-vdi/win11-gitops-01`. Each VM has its own cloned disk and existing login Secret. The lab reconciler populates **Console → Guest login credentials** automatically.
5. Optional self-heal: edit the RHEL VM's metadata label `owner` from `team-x` to `demo-drift`. GitOps restores `team-x` without restarting the VM.

Allow several minutes for Windows first boot, its first-run update check and the initial user profile. Create the live pair early, continue the governance/dashboard segment, then return to the new Windows console. The existing `win11-dev-01` desktop is prepared for the immediate customization walkthrough.

To remove only this live pair after the talk, delete ApplicationSet `aro-live-vms` with dependent resources. Application resource finalizers remove its VMs and owned disks. Keep `aro-virt-demo`, the runtime credential Secrets and the `image-factory` golden sources.

## Governance choices

Open a policy and select **Enforce** from its remediation action, then save. If editing YAML, change the top-level `spec.remediationAction` to `enforce`.

| Policy | Initial state | Enforced outcome |
| --- | --- | --- |
| `demo-01-project-ownership` | Inform / NonCompliant | Adds owner and cost-center labels to the Linux production and Windows VDI projects. |
| `demo-02-vm-capacity` | Inform / NonCompliant | Creates a two-VM object quota only in `vm-governance-lab`; a third VM definition is rejected by admission. |
| `demo-03-golden-image-catalog` | Inform / NonCompliant | Adds catalog owner/lifecycle labels to the actual validated `image-factory/win11-dev-v1-0-0` DataSource. |

Policy metadata compliance demonstrates governance enforcement; it is not evidence of Windows vulnerability or patch compliance. Switching back to Inform does not undo a resource change. For the next rehearsal, the setup helper `compliance.py reset` restores only these scenario fixtures.

## Dashboard interpretation

Select project `open-cluster-management-observability`, dashboard **ARO VMs — Right-sizing and host overcommit**. The twelve density VMs comprise six RHEL 9 and six RHEL 10 guests, each with six assigned vCPUs, a 1.5-core scheduling request and 2 GiB fully reserved guest RAM. Four density VMs per Boost host represent 24 assigned vCPUs; Windows guests add to the applicable host totals.

Compare assigned vCPU with allocatable host CPU, compute-container requests and actual VM/whole-host consumption. Assigned vCPU exceeding allocatable CPU demonstrates CPU overcommit; actual consumption shows whether the host is saturated. The candidate flag requires real idle history (CPU peak below 20%, guest RAM peak below 40%, at least 20 samples over 15 minutes). Native ACM analytics are separate in project `observability-analytics` and use their own aggregation/history.

## Build another version from the UI

In project `image-factory`, Import YAML offers the ARO Windows base, developer and Server samples. Use fresh build/output names and explicitly accept the applicable license in the run parameters. Prepared media remains on-cluster; a fresh ISO URL is unnecessary for those retained media DataVolumes. Keep the full OS build running in the background during the talk.

The customization source is [`../../pipelines/windows11/customize.ps1`](../../pipelines/windows11/customize.ps1): system-wide VS Code installation and validation, guest tools, `C:\TeamX\workspace\hello.ps1`, public desktop shortcuts and welcome HTML.
