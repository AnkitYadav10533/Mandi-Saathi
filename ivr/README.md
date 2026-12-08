# KrishiSetu Mandi Saathi — IVR (Asterisk + FreePBX)

The IVR gives farmers on a **keypad phone** the same advice the website gives,
by sharing **one backend** (`/api/voice/ask` → STT → the same conversation
engine → TTS). The phone call is the only piece that is **not free** and **not
installable on Windows directly** — it needs a Linux PBX, and real mobile calls
need a paid SIP trunk. This guide sets up a working **local** PBX + softphone so
you can demonstrate the full call flow without any telephony spend.

> Asterisk needs **Linux**. It won't run on Windows directly. Pick ONE path:
> **A — one-command Asterisk** (below; fastest, works on any Linux box incl. a
> free cloud VM / GitHub Codespace / WSL2), or **B — full FreePBX** (web GUI, a
> Debian VM; section 1+). Both share the same dialplan + bridge + backend.

---

## A. One-command deploy (recommended)

On **any** Debian/Ubuntu Linux host — a free cloud VM, a GitHub Codespace, or
WSL2 once it's available — copy this `ivr/` folder over and run:

```bash
sudo bash install_asterisk.sh
```

It installs stock Asterisk (no fragile FreePBX GUI), deploys
`extensions_custom.conf` + `mandi_bridge.py`, creates **two local test
extensions (6001, 6002)** with a **generated** SIP password, and wires **ext
100 → the IVR**. Everything binds to `127.0.0.1` only. Point it at a backend on
another host with `MANDI_BACKEND_URL=http://<host>:8010 sudo -E bash
install_asterisk.sh`.

Then register two softphones (MicroSIP/Zoiper/Linphone) to `6001` and `6002`
(password printed by the script) and **dial 100** to reach the IVR. Speaking to
it needs a Sarvam key on the backend; without one the DTMF menu still proves the
shared backend.

Verify: `asterisk -rx "pjsip show endpoints"`, `asterisk -rx "dialplan show
mandi-saathi-ivr"`, `journalctl -u asterisk -f`.

> On this build host (Windows 11 Home, App Control enforced, little free RAM),
> local WSL2/VM install was blocked, so the live PBX wasn't stood up here. The
> package above runs unchanged on any Linux host; the web app + web-voice are
> the live demo today.

---

## B. Full FreePBX on a Debian VM (optional, GUI)

Use this only if you want the FreePBX web GUI. Otherwise path A is simpler.

### 0. Host check (this machine)

Detected on the build host: **16 GB RAM**, **~72 GB free on C:**. That is enough
for a minimal PBX VM. Recommended VM: **2 vCPU · 4 GB RAM · 25 GB disk**.

Before installing, confirm on the host (PowerShell):

```powershell
systeminfo | Select-String "Total Physical Memory","Hyper-V"
```

If "Hyper-V Requirements" shows virtualization enabled, you can use Hyper-V or
VirtualBox. If a corporate policy blocks VMs, use a small cloud VM instead
(same steps; keep the SIP/management ports firewalled to your IP only).

---

## 1. Create the Linux VM

- **OS:** Debian 12 (x86_64) — the current FreePBX 17 reference base.
- **Resources:** 2 vCPU, 4 GB RAM, 25 GB disk.
- **Network:** NAT with host-only port forwards, or Bridged on a trusted LAN.
  Forward only what you need to the host: `5060/udp` (SIP) and the FreePBX UI
  port **only to 127.0.0.1** — never expose the admin UI publicly.

VirtualBox (host PowerShell), for example:

```powershell
# After installing VirtualBox and downloading debian-12-netinst.iso:
VBoxManage createvm --name mandi-pbx --ostype Debian_64 --register
VBoxManage modifyvm mandi-pbx --memory 4096 --cpus 2 --nic1 nat
VBoxManage modifyvm mandi-pbx --natpf1 "sip,udp,127.0.0.1,5060,,5060"
# Attach a 25GB disk + the ISO in the VirtualBox GUI, then boot and install Debian.
```

---

## 2. Install FreePBX + a compatible Asterisk (inside the VM)

Use the **official** installer, not random third-party scripts. Verify the
current version at <https://github.com/FreePBX/sng_freepbx_debian_install>.

```bash
# Inside the Debian 12 VM, as root:
apt update && apt -y upgrade
cd /root
wget https://github.com/FreePBX/sng_freepbx_debian_install/raw/master/sng_freepbx_debian_install.sh
# Read the script before running it.
bash sng_freepbx_debian_install.sh
```

This installs a **compatible Asterisk** and FreePBX together (do not install a
second Asterisk separately). `install_freepbx.sh` in this folder wraps the same
steps with the extra packages the bridge needs.

Verify:

```bash
systemctl status asterisk      # Asterisk service running
asterisk -rx "core show version"
fwconsole chown && fwconsole reload
```

Open the FreePBX web UI at `http://<vm-ip>/` (or the forwarded localhost port)
and set the **admin username + a strong password** on first load.

---

## 3. Configure FreePBX

In the FreePBX UI:

1. **Applications → Extensions →** add two **PJSIP** extensions: `1001`, `1002`.
   Set strong secrets. These are for local test calls.
2. **Admin → Asterisk CLI** or SSH: drop `extensions_custom.conf` from this
   folder into `/etc/asterisk/`, then `asterisk -rx "dialplan reload"`.
3. **Connectivity → Inbound Routes →** set the destination (for a trunk or for
   a test DID) to **Custom → `mandi-saathi-ivr,s,1`**. For a purely local demo
   you can instead dial the IVR directly from an extension by adding a
   `from-internal-custom` entry routing a feature code (e.g. `*77`) to
   `Goto(mandi-saathi-ivr,s,1)`.
4. **Record Hindi prompts** `custom/ms-welcome`, `ms-ask-crop`, `ms-again`,
   `ms-error`, `ms-dtmf-crop` (upload WAVs to `/var/lib/asterisk/sounds/custom/`
   or record via `*77`-style record feature). Placeholder text for each is in
   `extensions_custom.conf` comments.

Secrets come from the FreePBX UI / env, **never** committed to this repo.

---

## 4. Install the AGI bridge

```bash
cp ivr/mandi_bridge.py /var/lib/asterisk/agi-bin/mandi_bridge.py
chown asterisk:asterisk /var/lib/asterisk/agi-bin/mandi_bridge.py
chmod +x /var/lib/asterisk/agi-bin/mandi_bridge.py
pip3 install requests     # in the asterisk python environment
mkdir -p /var/spool/asterisk/tmp && chown asterisk:asterisk /var/spool/asterisk/tmp
```

Point the bridge at your backend. If the backend runs on the **host** and the VM
is NAT'd, use the host's VM-facing IP (e.g. `10.0.2.2` for VirtualBox NAT):

```bash
# /etc/asterisk/globals_custom.conf
MANDI_BACKEND_URL=http://10.0.2.2:8010
MANDI_LANG=hi-IN
```

> **Speech over the phone needs a Sarvam key on the backend** (`SARVAM_API_KEY`
> in `backend/.env`). Without it the bridge reports `stt_off` and the dialplan
> falls back to a **DTMF menu** (press 1 = आलू, 2 = गेहूँ, 3 = धान …), which
> still exercises the shared recommendation engine. Browser Web Speech cannot
> handle a PSTN call — that is why phone speech routes through Sarvam.

---

## 5. Softphone (test without a real phone)

Install **MicroSIP** (Windows, <https://www.microsip.org/>) or **Linphone**
(cross-platform). Register against a FreePBX extension:

| Field          | Value                                  |
|----------------|----------------------------------------|
| SIP Server     | `<vm-ip>` (or `127.0.0.1` if forwarded)|
| Username       | `1001`                                 |
| Domain         | `<vm-ip>`                              |
| Password       | the extension secret from FreePBX      |
| Transport      | UDP (5060)                             |

Register a second softphone as `1002` to test extension-to-extension calls, then
dial the IVR feature code / route.

---

## 6. Verification checklist (installation is "done" only when all pass)

- [ ] FreePBX web UI opens and admin can log in.
- [ ] `systemctl status asterisk` shows **active (running)**.
- [ ] `fwconsole reload` succeeds (FreePBX controls Asterisk).
- [ ] Extensions `1001`/`1002` show **Registered** in Reports → Asterisk Info.
- [ ] A call from `1001` to `1002` connects with two-way audio.
- [ ] Dialing the IVR answers and plays the Hindi welcome prompt.
- [ ] After the welcome, a spoken question is recorded (check
      `/var/spool/asterisk/tmp/mandi-*.wav`).
- [ ] The AGI reaches the backend (`asterisk -rvvv` shows the VERBOSE lines from
      `mandi_bridge`; backend logs show `POST /api/voice/ask`).
- [ ] With a Sarvam key: the recommendation is spoken back. Without one: the
      DTMF fallback menu plays and still returns an advisory.
- [ ] CDR / `asterisk -rx "cdr show ..."` logs the expected call flow.

If any step fails, capture `asterisk -rvvv` output and the backend log and fix
before moving on.

---

## 7. Real mobile (PSTN) calling — not free, not assumed working

Local SIP testing above is separate from real phone-network calls. For farmers
to dial a real number you need a **SIP trunk / DID** from a licensed Indian
provider (e.g. an Exotel/Plivo/Twilio-style trunk, subject to TRAI/KYC rules).
Costs and compliance apply. Do **not** claim real PSTN calling works until a
trunk is configured and an external call has actually completed.

---

## 8. Security

- Keep the FreePBX **admin UI bound to localhost / your IP only** — never public.
- Strong, unique extension secrets and admin password; store outside Git.
- Firewall: allow SIP only from trusted peers; avoid broad port-forwarding.
- Keep `SARVAM_API_KEY` and any trunk credentials in env/`.env`, never committed.
- `fail2ban` for SIP, and disable anonymous SIP, before any internet exposure.
