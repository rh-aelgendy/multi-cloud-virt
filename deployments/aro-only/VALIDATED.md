# Integration validation — 4 November 2026

Verified on the prepared ARO cluster using Kubernetes APIs and guest consoles. This records actual results, not a dry-run-only installation.

- **Three complete native Tekton runs succeeded**, including their final cleanup tasks: `server2022-image-c2mb6`, `windows11-base-image-q4qlb`, `windows11-developer-customize-k2bgq`.
- **Ready local golden DataSources:** `team-x-windows-v1-0-0`, `win11-base-v1-0-0`, `win11-dev-v1-0-0`. Installation media and golden disks have no PipelineRun owner reference. Temporary builder VMs were removed.
- **Windows guest evidence:** Server 2022, VirtIO tools, guest agent and IIS HTTP 200; Windows 11 Pro plus tools; developer mode additionally verified VS Code 1.141.1, CLI execution, sample workspace and desktop shortcuts. Native VMI shutdown waits completed before Win11 publication.
- **Fourteen permanent guests passed runtime checks:** six RHEL 9.8, six RHEL 10.2, Server 2022 and Windows 11. Guest agents, readiness, expected vCPU counts, placement and console-credential matches were checked. Linux guest-agent password synchronization passed. Actual Windows console logins were tested with their own existing Secrets, without recording passwords.
- **Density distribution:** two RHEL 9 and two RHEL 10 guests on each of three Boost workers. Each density guest has six assigned vCPUs, a 1.5-core request and 2 GiB fully reserved guest RAM.
- **GitOps:** the three persistent Applications reached Synced/Healthy. Both live Applications also reached Synced/Healthy from a fresh ApplicationSet creation after the golden source was Ready. The live RHEL guest and live Windows guest were validated, including Windows login. Deliberate owner-label drift self-healed without a VM restart.
- **Rehearsal cleanup:** `aro-live-vms`, its two Applications, both live VMs and their owned root/state PVCs were removed. The fourteen permanent VMs, golden sources and live credential Secrets remain, ready for a fresh audience deployment.
- **Governance:** all three scenarios reached Enforce/Compliant, then were reset to Inform/NonCompliant. The isolated quota scenario separately admitted two halted VM definitions and rejected a third by server-side admission; its probes were removed.
- **Observability:** all 17 custom dashboard queries returned real ACM telemetry. Pilot guests met the custom candidate criteria. Native ACM history also contained six assigned vCPUs and approximately 0.10–0.12-core CPU recommendations for the idle pilots; these observations are demo evidence, not production sizing advice.

Windows first boot can include an update check/restart, and the first user login initializes a profile. Allow several minutes during live creation; use the existing presenter VM for the immediate desktop walkthrough. VS Code can offer an optional first-run sign-in; choose **Continue without Signing In**. No GitHub/Copilot account is required.

Run `verify-runtime.py` and `verify-observability.py --require-candidates` for current health. Use [PRESENTER.md](PRESENTER.md) for the console actions and [live-applicationset.json](live-applicationset.json) for the audience deployment.
