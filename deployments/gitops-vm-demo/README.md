# Two RHEL VMs managed through GitOps

This example uses YAML definitions for RHEL 9 and RHEL 10 on ARO.
Each VM has 2 vCPU, a 500m CPU request, 2 GiB RAM and an independent 50 GiB
disk. Both run on workload=virt nodes. Storage details are below.

## Setup

Apply operator.yaml to install OpenShift GitOps first. Wait for the default
openshift-gitops Argo CD instance and application controller to become ready.
These examples assume that default instance and service account names.

Publish this directory to the gitops-vms-demo branch of rh-aelgendy/multi-cloud-virt
before creating its Application. The Application source must exist in Git.

From the repository root:

```sh
oc apply -f deployments/gitops-vm-demo/prerequisites.yaml
python3 deployments/gitops-vm-demo/prepare-logins.py
oc apply -f deployments/gitops-vm-demo/application.yaml
oc get vm -n gitops-vms-demo
```

The credential helper creates the VMs first so their unique passwords are
available under Guest login credentials at first boot. Argo CD then adopts
and manages those same VMs. The helper preserves existing VMs and Secrets.
Username is demo. Passwords are generated independently per VM, remain in
cluster resources, and never enter Git or local credential files.

The Application ignores cloud-init userData to preserve console credentials.
VM readers can see those credentials. Changes to cloud-init in Git require an
explicit procedure, and cloud-init generally runs on first boot.
Self-healing still applies to the other VM fields.
Automatic pruning is disabled to reduce accidental disk deletion during rehearsal.

## Live demonstration

1. Show both VMs and the Application in Argo CD.
2. In vms/rhel9-gitops-demo.yaml change only the top-level
   metadata.labels.owner from platform-team to payments-team.
3. Commit and push that YAML change. Refresh the Application with Hard Refresh
   to avoid waiting for repository polling.
4. Watch the Application sync and inspect the VM Details labels. This top-level
   metadata edit needs no VM restart.
5. Demonstrate drift correction:

```sh
oc label vm rhel9-gitops-demo -n gitops-vms-demo owner=manual-change --overwrite
oc get vm rhel9-gitops-demo -n gitops-vms-demo -w -L owner
```

Argo CD restores the value stored in Git. Finish with a Git commit reverting
owner to platform-team and show the label changing back.

For a separate planned reboot demonstration, change guest CPU or memory in Git,
sync, and inspect the VM's restart requirement. Avoid changing those fields
during the metadata-only demonstration.

## Rehearsal and cleanup

Deleting the Application does not delete the VMs because it has no cascading
deletion finalizer. Deleting a VM while its Application remains automated causes
self-healing to recreate it. To remove the rehearsal VMs, first delete the
Application, then explicitly delete these two VMs and their associated disks
only after reviewing disk ownership. Preserve the login Secrets if you want to
reuse the same credentials for the next rehearsal.

## Storage and validation

RHEL 10 clones a local image onto a 50 GiB ANF disk with shared-storage live
migration. RHEL 9 imports the same pinned vendor image used by the local image
catalog onto a 50 GiB managed-csi disk, avoiding extra ANF throughput allocation.
Its single-writer disk does not support shared-storage live migration.

Both definitions passed server dry-run validation. GitOps synchronization and
restoration of the owner label after a manual drift test have been verified.
Initial guest login synchronization can wait for cloud-init to create demo.
