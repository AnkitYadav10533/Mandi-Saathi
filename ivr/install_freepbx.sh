#!/usr/bin/env bash
# KrishiSetu Mandi Saathi — FreePBX + Asterisk installer wrapper (Debian 12 VM).
# Run as root INSIDE the Linux VM, not on Windows. Review before running.
#
#   sudo bash install_freepbx.sh
#
# It uses the OFFICIAL FreePBX Debian installer (which pulls a compatible
# Asterisk) and adds the packages the AGI bridge needs. It does NOT install a
# second Asterisk and does NOT expose anything publicly.
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "Run as root (sudo)." >&2; exit 1
fi

echo ">> Updating base system"
apt update && apt -y upgrade

echo ">> Installing prerequisites for the AGI bridge"
apt -y install python3 python3-pip wget ca-certificates
pip3 install --break-system-packages requests || pip3 install requests

echo ">> Fetching the official FreePBX installer (review it!)"
cd /root
wget -O sng_freepbx_debian_install.sh \
  https://github.com/FreePBX/sng_freepbx_debian_install/raw/master/sng_freepbx_debian_install.sh
echo ">> Official installer downloaded to /root/sng_freepbx_debian_install.sh"
echo ">> Read it, then run:  bash /root/sng_freepbx_debian_install.sh"
echo ">> (Not auto-run here — it is a long, system-altering install.)"

echo ">> After FreePBX is installed, deploy the bridge + dialplan:"
cat <<'EOF'
  cp extensions_custom.conf /etc/asterisk/extensions_custom.conf
  cp mandi_bridge.py       /var/lib/asterisk/agi-bin/mandi_bridge.py
  chown asterisk:asterisk  /var/lib/asterisk/agi-bin/mandi_bridge.py
  chmod +x                 /var/lib/asterisk/agi-bin/mandi_bridge.py
  mkdir -p /var/spool/asterisk/tmp && chown asterisk:asterisk /var/spool/asterisk/tmp
  asterisk -rx "dialplan reload"
  fwconsole reload
EOF
