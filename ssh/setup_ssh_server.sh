#!/usr/bin/env bash
set -euo pipefail

if [ "${EUID}" -ne 0 ]; then
   echo "This script should be run as root."
   exit 1
fi

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"

if command -v apt &> /dev/null; then
  echo "Installing openssh-server."
  apt update
  apt install openssh-server
fi

# echo "Disabling password login."
# sed -i "s@#PasswordAuthentication yes@PasswordAuthentication no@g" "/etc/ssh/sshd_config"

echo "Copying configuration files."
cp "${SCRIPT_DIR}/sshd_config.d/*" "/etc/ssh/sshd_config.d/"

echo "Restarting sshd service."
if command -v systemctl &> /dev/null; then
  systemctl restart sshd
else
  # For distributions without systemd, e.g. OpenWRT
  /etc/init.d/sshd restart
fi

if command -v ufw &> /dev/null; then
  echo "Creating UFW firewall rule and enabling UFW."
  ufw allow ssh comment "SSH"
  ufw enable
else
  echo "UFW was not found."
fi
