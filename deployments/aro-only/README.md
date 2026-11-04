# Single ARO cluster: build, deploy, govern and observe VMs

This deployment path runs entirely on one ARO cluster. It reuses the installed Pipelines, GitOps, Virtualization and ANF storage; ACM manages the local cluster for governance and observability. There is no ROSA destination, remote image transfer or remote GitOps registration. Historical multi-cloud resources elsewhere in this repository are separate.

Use [PRESENTER.md](PRESENTER.md) for the timed console walkthrough and the exact live ApplicationSet action, and [VALIDATED.md](VALIDATED.md) for the integration results. `verify-runtime.py` checks real guest readiness and console-credential matches without printing passwords; `verify-observability.py --require-candidates` queries the actual ACM backend and verifies pilot history.

## Workloads

- `linux-vms-density`: six `rhel9-density-01`…`06` and six `rhel10-density-01`…`06`, from their corresponding local bootable DataSources. Each guest has 6 vCPU, a 1.5-CPU scheduling request and 2 GiB fully reserved guest RAM. Per-distribution topology spreading targets two of each OS per Boost worker.
- `windows-vms-prod`: `winserver2022-demo-01`, built locally with Tekton, IIS and guest validation.
- `windows-vms-vdi`: `win11-dev-01`, cloned from the developer golden image with VS Code, workspace, hello.ps1 and desktop welcome page.
- `linux-vms-prod` / `windows-vms-vdi`: independent live examples `rhel9-gitops-01` and `win11-gitops-01`, managed by `live-applicationset.json`. Rehearse and remove only these examples before presenting.
- `image-factory`: persistent installation media and golden disks, Tekton definitions, temporary build VMs and the console-login reconciler.
- `vm-governance-lab`: isolated quota admission scenario, separate from the running VM projects.

All VMs and build/task workloads explicitly select `workload=virt`. `hco-placement.patch.json` uses the supported HCO v1 grouped deployment field. The cluster CPU allocation default is separate from each VM's explicit requests. No memory overcommit, swap, KSM or manual host modifications are part of this demo.

## Source and installation order

Do not apply this whole directory recursively. Some files are example PipelineRuns, live audience examples, scripts or alternative lifecycle actions.

1. Create the demo namespaces. Apply `acm-operator.json`, wait for its operator, then `multiclusterhub.json` and the local cluster to become Available.
2. Reuse the existing ANF integration. Before creating VMs, server-dry-run and apply the HCO placement patch; verify effective KubeVirt workload placement. Do not apply this patch over existing unrelated VM placement without reviewing it.
3. Import the user-supplied Windows media as persistent `image-factory/win11-pro-install-media` and `server2022-install-media` DataVolumes. Never put signed ISO URLs in Git. Keep the Win11 media's `demo=windows11-developer` label.
4. Apply `toolbox-build.json`, build in ARO and resolve its new digest. The checked toolbox digest is specific to the prepared demo cluster. Update task/run image references after rebuilding on another cluster.
5. Apply `image-builder-rbac.json`, the reviewed restricted UID/GID 107 ISO SCC from `pipelines/iso-scc.yaml`, and `modify-windows-iso-file.json`. The latter pins verified vendor images, uses writable HOME/extraction paths and fail-fast commands, and avoids hashing an expanded backing volume without a reference checksum.
6. Install the `factory-scripts` ConfigMap from `server-factory.py`, and `windows-build-source` from `windows/autounattend.xml` and `windows/post-install.ps1`. Apply `server-task.json`, `server-pipeline.json` and `windows11-pipelines.json`. All builder CPU requests are explicit, and upstream VM wait/cleanup tasks retain sealed disks independently of PipelineRuns.
7. Run Win11 base → developer customization, and the separate Server pipeline. Explicitly accept the applicable license before setting `accept-eula=true`. Repeat runs need fresh build/output names. Once media has been prepared, use `iso-already-prepared=true`; the Windows Server pipeline supports this too. Require complete green runs and guest evidence before using the outputs.
8. Apply clone RBAC and `gitops-prerequisites.json`. Prepare unique runtime login Secrets; preserve existing values. `prepare-vm-credentials.py` prepares the density Secrets and can create the two pilots with `--pilot`. After Windows validation, `--create` can create remaining density VMs with their initial display fields, while `--inject-existing` refreshes existing density fields.
9. Apply `console-logins.json`: it keeps approved VM console fields populated from only named login Secrets in the four demo namespaces. Apply `applicationset.json` after the referenced source images and repository revision exist. This manages the persistent demo VMs. `live-applicationset.json` is the separate live audience action.
10. Apply `governance.json`, initially Inform. Apply the MCO definition only after a working object-store Secret and registry pull Secret exist. `setup-observability-storage.py --demo-id YOUR_STABLE_ID` prepares a private backend; it copies credentials directly into cluster Secrets, never files. Retain those resources between rehearsals. Then run `configure-observability.py` to attach the custom scrape without replacing ACM defaults, and install the dashboard.

The lab's initial Windows image names are `team-x-windows-v1-0-0` and `win11-dev-v1-0-0` in `image-factory`. Promote a new image by changing sourceRef/version in Git after a successful new build; do not overwrite a golden disk used by existing VMs.

## Credentials and GitOps

Every runtime VM must show username/password in **Console → Guest login credentials**, ready to reveal and copy. Linux uses `demo`, Windows 11 uses `demo`, Server uses `Administrator`. Each VM has its own Secret, and passwords are not committed. The dedicated reconciler is intentionally lab-only: it copies passwords into approved live VM resources, making them readable to VM readers. Its Secret permissions are limited by resourceName, and it logs no values. It never restarts VMs.

ApplicationSets ignore only the runtime display volume and Linux cloud-init userData string, with RespectIgnoreDifferences enabled, so self-healing does not erase login fields. Since userData is one string, this also excludes bootstrap-script drift for these lab VMs. CPU/memory/labels/disks remain Git-managed. To change bootstrap code, deliberately remove the exception and plan the guest lifecycle, then restore display reconciliation. Do not export live credential-bearing VM YAML to public Git.

## Presenter flow

1. **Pipelines / image-factory:** inspect complete green Windows runs, guest evidence and local golden boot sources. Open the customization PowerShell source to explain VS Code, desktop and workspace creation. Launch a fresh version with the supplied Console sample if desired; a full OS build is a background operation, not a promise of completion within the talk.
2. **Virtualization:** show the RHEL 9/10 names, guest versions and Windows desktop. Reveal/copy credentials directly in each VM's Console tab.
3. **GitOps:** inspect the persistent Applications; demonstrate label self-healing. Import `live-applicationset.json` in `openshift-gitops` to create the RHEL 9/Win11 pair. Their existing Secret values are reflected automatically by the reconciler. After rehearsal, delete only the live ApplicationSet with its finalizers; retain persistent VMs and golden sources.
4. **ACM Governance:** project `vm-demo-policies`, switch one policy from Inform to Enforce. Ownership labels, isolated two-VM quota and golden-image catalog metadata have concrete outcomes. Metadata compliance does not imply Windows patch/vulnerability compliance. Use `compliance.py status/enforce/reset` for off-camera rehearsal; quota admission can be tested with the existing `scripts/verify-vm-quota.py` targeting only `vm-governance-lab`.
5. **Observe → Dashboards (Perses):** project `open-cluster-management-observability`, **ARO VMs — Right-sizing and host overcommit**. Compare assigned vCPU, actual launcher requests, allocatable CPU and consumed CPU per host. A target 24 guest vCPUs per 15.5 allocatable CPUs demonstrates CPU overcommit while only six CPUs are reserved by the four density VMs. Actual saturation is a separate metric. Memory remains fully reserved.

The custom right-sizing flag requires CPU peak <20% and guest used-memory peak <40% over the observed last 15 minutes, with 20 real samples; temporary builder VMs are excluded. Native ACM recommendations are separate in `observability-analytics` and need historical aggregation. Let collection run overnight; missing data is unavailable, not zero or fabricated history.

Keep ample compute and ANF allocation headroom for Windows builders, state volumes, scratch and live clones. Reducing requests does not by itself reduce cloud billing. All presenter steps are through the cluster/ACM Console; setup and verification use Kubernetes APIs and YAML.
