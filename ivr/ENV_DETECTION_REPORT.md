# IVR install — environment detection & verification report

**Generated:** 2026-12-08 · host `ABHI` (Acer Aspire A715-79G)
**Verdict:** ⛔ Cannot stand up a live PBX on THIS host. Local Linux (WSL2/VM)
is blocked: `wsl.exe` is present but its runtime never registers (`wsl --status`
→ error 0x80070002), enabling the WSL + VirtualMachinePlatform features needs an
**elevated** prompt **and a reboot** (I can do neither), App Control for Business
is **enforced** (can block the WSL kernel), and only ~900 MB RAM is free. No
install was attempted — nothing on the system was changed.

**Decision (2026-12-08):** ship what works. The web app + web-voice are the live
demo. The IVR is packaged as a **one-command deploy** (`install_asterisk.sh`)
that runs unchanged on any Linux host (free cloud VM, GitHub Codespace, or WSL2
once enabled) and shares the same backend. The live phone call is deferred to
whichever Linux host runs that script; real PSTN still needs a paid SIP trunk.

## Detected environment (live, in the Terminal panel)

| Item | Value | Implication |
|------|-------|-------------|
| OS | Windows 11 **Home Single Language**, build 26300, x64 | No Hyper‑V Manager (Home); WSL2 is supported |
| CPU | Intel 13th‑gen (Raptor Lake), ~2.2 GHz | Fine for a PBX VM |
| Virtualization | **Enabled** — "a hypervisor has been detected"; VBS running | Can run WSL2 / a VM |
| RAM | 16 GB total, **~900 MB free** (VM 32.9/34 GB in use) | ❌ Too little free for a 2–4 GB PBX now — must free RAM |
| Disk | ~72 GB free on C: | ✅ Enough (VM needs ~25 GB) |
| WSL | `wsl --status` → "cannot find the file specified" | ❌ **Not installed** |
| VirtualBox / Docker / VMware | `Get-Command` → none found | ❌ **None installed** |
| App Control for Business | **Enforced** | May block unsigned installers |

## What's blocking an automated install

FreePBX is **not supported on Windows** natively; it needs Linux. Every route to
Linux here requires an action I cannot perform safely/automatically:

1. **WSL2** — `wsl --install` needs **Administrator** + a **reboot**, and downloads
   a distro. I run as a normal user and cannot reboot your machine.
2. **VirtualBox / Hyper‑V VM** — installing the hypervisor needs **Administrator**;
   the Debian OS install from an ISO is **interactive** (I can't drive it).
3. **RAM** — only ~900 MB is free; a PBX wants 2–4 GB. Apps must be closed first.

Per the project rules and your instructions, I **paused here** instead of
attempting a privileged/destructive step or pretending it completed.

## Paths forward (pick one)

### A. Cloud Debian 12 VM over SSH  — recommended, fully watchable
You create a small Debian 12 VM (any provider; ~2 vCPU / 4 GB / 25 GB) and give
me SSH access. I then run the **entire** install **live in your Terminal panel**:
dependencies → Asterisk → FreePBX → web/DB → dashboard → extensions → dialplan →
bridge → **test calls** → verification report. No Windows limitations, no reboot.
*Cost:* a cloud VM (often a free trial; I'll ask before anything paid).

### B. Local WSL2 (you enable it once, then I take over)
In an **Administrator PowerShell**:
```powershell
wsl --install -d Debian
```
Reboot, create the Linux user when prompted. Then tell me — I'll install
**Asterisk + a working IVR dialplan** inside Debian live in your terminal and we
test it. (FreePBX's GUI in WSL2 is fragile; Asterisk‑only IVR is solid. Free RAM
first; softphone↔WSL needs a port‑proxy I'll set up.)

### C. Local VirtualBox VM (you create the VM + install Debian, then I take over)
Install VirtualBox, create a 2 vCPU / 4 GB / 25 GB VM, install Debian 12 from the
ISO (interactive — your step), enable SSH. Then I SSH in and do the full FreePBX
install + IVR + test calls live. Needs Administrator + ~4 GB free RAM.

## Commands to check services/logs (once Linux is up)
```bash
systemctl status asterisk              # service state
asterisk -rx "core show version"       # Asterisk up
fwconsole reload                        # FreePBX controls Asterisk
asterisk -rvvv                          # live CLI / events
asterisk -rx "pjsip show endpoints"     # SIP extension registration
asterisk -rx "cdr show status"          # call detail records
journalctl -u asterisk -f               # live logs
```

## Status of the IVR code (ready to deploy the moment Linux exists)
- `ivr/extensions_custom.conf` — farmer IVR dialplan (shared backend)
- `ivr/mandi_bridge.py` — AGI bridge → the SAME backend `/api/voice/ask`
- `ivr/install_freepbx.sh` — official-installer wrapper + deploy steps
- `ivr/README.md` — full config + verification checklist
