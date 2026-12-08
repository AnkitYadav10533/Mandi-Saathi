#!/usr/bin/env bash
# KrishiSetu Mandi Saathi — one-command Asterisk + IVR deploy for ANY Debian/
# Ubuntu Linux host (bare metal, VM, WSL2, or a free cloud box / Codespace).
#
#   sudo bash install_asterisk.sh
#
# Installs stock Asterisk (NOT FreePBX — no fragile web GUI), drops in the
# Mandi Saathi dialplan + AGI bridge, and creates TWO local test SIP extensions
# (6001, 6002) plus extension 100 -> the IVR. Register two softphones and you
# can place a real call INTO the IVR, which bridges to the SAME backend the
# website uses (/api/voice/ask). Everything binds to localhost only — nothing
# is exposed publicly. The SIP password is GENERATED here, never hardcoded.
#
# Speaking to the IVR (STT+TTS over the phone) needs a Sarvam key on the
# backend; with no key the backend returns stt_unavailable and the dialplan
# uses its DTMF menu — so the shared-backend path is demonstrable either way.
set -euo pipefail

if [[ $EUID -ne 0 ]]; then echo "Run as root:  sudo bash $0" >&2; exit 1; fi
HERE="$(cd "$(dirname "$0")" && pwd)"
BACKEND_URL="${MANDI_BACKEND_URL:-http://127.0.0.1:8010}"

echo ">> [1/6] Installing Asterisk + bridge deps"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq asterisk python3 python3-requests >/dev/null

AST_ETC=/etc/asterisk
AGI=/var/lib/asterisk/agi-bin
SPOOL=/var/spool/asterisk/tmp
SIP_PW="$(head -c 18 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 16)"

echo ">> [2/6] Deploying dialplan + AGI bridge"
install -m 0644 "$HERE/extensions_custom.conf" "$AST_ETC/extensions_custom.conf"
install -m 0755 -o asterisk -g asterisk "$HERE/mandi_bridge.py" "$AGI/mandi_bridge.py"
install -d -o asterisk -g asterisk "$SPOOL"

echo ">> [3/6] Backend URL -> $BACKEND_URL"
cat > "$AST_ETC/globals_custom.conf" <<EOF
[globals]
MANDI_BACKEND_URL=$BACKEND_URL
MANDI_LANG=hi-IN
EOF

echo ">> [4/6] Two local test SIP extensions (6001, 6002) + ext 100 -> IVR"
# pjsip: UDP transport on localhost; two endpoints sharing the generated pw.
cat > "$AST_ETC/pjsip.conf" <<EOF
[transport-udp]
type=transport
protocol=udp
bind=127.0.0.1

[6001]
type=endpoint
context=mandi-local
disallow=all
allow=ulaw,alaw
auth=6001
aors=6001
[6001]
type=auth
auth_type=userpass
username=6001
password=$SIP_PW
[6001]
type=aor
max_contacts=1

[6002]
type=endpoint
context=mandi-local
disallow=all
allow=ulaw,alaw
auth=6002
aors=6002
[6002]
type=auth
auth_type=userpass
username=6002
password=$SIP_PW
[6002]
type=aor
max_contacts=1
EOF

# Routing: call 6001/6002 to ring each other; call 100 to enter the IVR.
# A bundled sound greets first so the flow never hangs on a missing Hindi wav.
cat > "$AST_ETC/extensions.conf" <<'EOF'
[general]
static=yes
writeprotect=no

#include extensions_custom.conf

[mandi-local]
exten => 6001,1,Dial(PJSIP/6001,30)
exten => 6002,1,Dial(PJSIP/6002,30)
exten => 100,1,NoOp(Enter Mandi Saathi IVR)
 same => n,Answer()
 same => n,Playback(demo-congrats)   ; placeholder; record custom/ms-welcome for Hindi
 same => n,Goto(mandi-saathi-ivr,ask,1)
EOF

echo ">> [5/6] Restarting Asterisk"
systemctl enable asterisk >/dev/null 2>&1 || true
systemctl restart asterisk
sleep 3

echo ">> [6/6] Verify"
asterisk -rx "core show version" || true
asterisk -rx "dialplan show mandi-saathi-ivr" | head -5 || true
asterisk -rx "pjsip show endpoints" | grep -E "Endpoint:|6001|6002" || true

cat <<EOF

============================================================
 Mandi Saathi IVR is installed.
 Register two softphones (MicroSIP, Zoiper, Linphone) to:
   server:    127.0.0.1   (tunnel this port if the phone is elsewhere)
   user/pass: 6001 / 6002   password: $SIP_PW
 Then dial 100 to reach the IVR. Backend: $BACKEND_URL
 Speaking to it needs a Sarvam key on the backend (else DTMF menu).

 Status/logs:
   asterisk -rx "pjsip show endpoints"
   asterisk -rx "dialplan reload"
   journalctl -u asterisk -f
============================================================
EOF
